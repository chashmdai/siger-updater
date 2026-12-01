"""Diario transaccional del supervisor y clasificación de interrupciones."""

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from .contracts import require

FLOW = {
    "preparar": ("NUEVA", "INSPECCIONADA", 0),
    "verificar": ("INSPECCIONADA", "PREPARADA", 0),
    "detener": ("PREPARADA", "DETENIDA", 1),
    "respaldar": ("DETENIDA", "RESPALDADA", 2),
    "ensayar": ("RESPALDADA", "ENSAYADA", 3),
    "actualizar": ("ENSAYADA", "ACTUALIZADA", 4),
    "arrancar": ("ACTUALIZADA", "COMPLETA", 5),
}


BEFORE_STOP = {"preparar", "verificar"}


def restartable(job):
    """Bloqueo anterior a la parada: SIGER no se detuvo y una ejecución nueva puede relevarla."""
    return bool(job) and job["status"] in {"BLOQUEADA_PREVIA", "INTERRUMPIDA_PREVIA"} and job["stage"] in BEFORE_STOP


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def interruption(entry, *, boot, process_time, current_session_state, logoff_observed=False):
    if entry.get("boot") != boot:
        return "El equipo se reinició durante la etapa."
    if process_time == entry.get("worker_time") and process_time is not None:
        if current_session_state == "desconectada":
            return "La sesión RDP está desconectada. El supervisor continúa observable."
        return "El supervisor continúa observable en Windows."
    if logoff_observed:
        return "Windows notificó el cierre de sesión y el supervisor ya no está activo."
    if current_session_state == "no observable":
        return "La sesión de Windows ya no es observable. Es posible que se haya cerrado."
    return "Windows sigue en el mismo arranque y el supervisor ya no está activo."


class Journal:
    def __init__(self, path):
        self.path = Path(path)
        with closing(self.connect()) as db, db:
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, status TEXT NOT NULL, stage TEXT, reference TEXT NOT NULL,
                actor TEXT NOT NULL, sid TEXT NOT NULL, created TEXT NOT NULL, boot TEXT NOT NULL,
                worker_pid INTEGER, worker_time TEXT, session INTEGER, context TEXT NOT NULL,
                migration_boundary INTEGER NOT NULL DEFAULT 0
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY, job TEXT NOT NULL, timestamp TEXT NOT NULL,
                stage TEXT, kind TEXT NOT NULL, detail TEXT NOT NULL,
                FOREIGN KEY (job) REFERENCES jobs(id)
            )""")

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=FULL")
        return connection

    @staticmethod
    def _audit(db, job, stage, kind, detail):
        db.execute("INSERT INTO events(job,timestamp,stage,kind,detail) VALUES(?,?,?,?,?)",
                   (job, utc(), stage, kind, detail))

    def create(self, job, reference, actor, sid, boot, context, *, worker=None):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            active = db.execute("SELECT id,status,stage FROM jobs ORDER BY rowid DESC LIMIT 1").fetchone()
            relieved = restartable(active)
            require(not active or active["status"] == "COMPLETA" or relieved,
                    "Hay una ejecución anterior que requiere atención.")
            db.execute("""INSERT INTO jobs(id,status,reference,actor,sid,created,boot,context)
                       VALUES(?,'NUEVA',?,?,?,?,?,?)""",
                       (job, reference, actor, sid, utc(), boot, json.dumps(context, ensure_ascii=False)))
            self._audit(db, job, None, "CREADA", "Identidad, distribución y paquete vinculados." + (
                f" Releva la ejecución {active['id']}, bloqueada antes de la parada." if relieved else ""))
            if relieved:
                self._audit(db, active["id"], active["stage"], "RELEVADA",
                            f"Nueva ejecución {job}. Este registro y sus evidencias se conservan.")
            if worker:
                db.execute("UPDATE jobs SET status='EN_CURSO',stage='preparar',worker_pid=?,worker_time=?,session=? WHERE id=?",
                           (*worker, job))
                self._audit(db, job, "preparar", "INICIO", "Preparación vinculada a la ejecución.")

    def begin(self, job, stage, worker_pid, worker_time, session, *, authorized, window=None, context=None):
        expected = FLOW[stage][0]
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute("""UPDATE jobs SET status='EN_CURSO',stage=?,worker_pid=?,worker_time=?,session=?
                                   WHERE id=? AND status=?""",
                                (stage, worker_pid, worker_time, session, job, expected))
            require(result.rowcount == 1, "La etapa solicitada no coincide con el estado persistente.")
            if window is not None:
                db.execute("UPDATE jobs SET reference=?,context=? WHERE id=?",
                           (window["reference"], json.dumps(context, ensure_ascii=False), job))
                self._audit(db, job, stage, "VENTANA_AUTORIZADA",
                            f"{window['reference']} · {window['start']} a {window['end']}.")
            self._audit(db, job, stage, "AUTORIZADA" if authorized else "INICIO",
                        "Solicitud vinculada al SID, instancia y paquete de la ejecución.")

    def acknowledge_acl(self, job, fingerprint):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status,context,sid,actor FROM jobs WHERE id=?", (job,)).fetchone()
            require(row and row["status"] == "INSPECCIONADA", "La ejecución no admite la aceptación de ACL.")
            context = json.loads(row["context"])
            review = context["aclReview"]
            require(review["entries"] and review["fingerprint"] == fingerprint and not context.get("aclAccepted"),
                    "La aceptación no coincide con las observaciones pendientes.")
            context["aclAccepted"] = fingerprint
            db.execute("UPDATE jobs SET context=? WHERE id=?", (json.dumps(context, ensure_ascii=False), job))
            self._audit(db, job, "preparar", "ACL_ACEPTADAS",
                        f"Validación · {row['actor']} ({row['sid']}) · {len(review['entries'])} concesiones · {fingerprint}.")

    def boundary(self, job):
        """Persistir antes del lanzamiento de Update.ps1."""
        with closing(self.connect()) as db, db:
            result = db.execute(
                "UPDATE jobs SET migration_boundary=1 WHERE id=? AND status='EN_CURSO' AND stage='actualizar'", (job,))
            require(result.rowcount == 1, "No se pudo registrar el límite de migración.")
            self._audit(db, job, "actualizar", "LIMITE_MIGRACION", "Intento de invocar Update.ps1 registrado.")

    def record(self, job, stage, kind, detail):
        with closing(self.connect()) as db, db:
            self._audit(db, job, stage, kind, detail)

    def finish(self, job, stage, context):
        status = FLOW[stage][1]
        with closing(self.connect()) as db, db:
            result = db.execute("""UPDATE jobs SET status=?,context=? WHERE id=? AND status='EN_CURSO' AND stage=?""",
                                (status, json.dumps(context, ensure_ascii=False), job, stage))
            require(result.rowcount == 1, "No se pudo confirmar la etapa en el diario.")
            self._audit(db, job, stage, "CONFORME", "Postcondiciones verificadas.")

    def block(self, job, detail, *, interrupted=False):
        with closing(self.connect()) as db, db:
            row = db.execute("SELECT stage,status,migration_boundary FROM jobs WHERE id=?", (job,)).fetchone()
            require(row and row["status"] in {"EN_CURSO", "NUEVA", *[v[1] for v in FLOW.values() if v[1] != "COMPLETA"]},
                    "La ejecución no admite un cambio a bloqueo.")
            status = ("INTERRUMPIDA" if interrupted else "BLOQUEADA") + (
                "_TRAS_LIMITE" if row["migration_boundary"] else "_PREVIA")
            db.execute("UPDATE jobs SET status=? WHERE id=?", (status, job))
            self._audit(db, job, row["stage"], status, detail)


def snapshot(path):
    if not path.is_file():
        return None, []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM jobs ORDER BY rowid DESC LIMIT 1").fetchone()
        if not row:
            return None, []
        job = dict(row)
        job["context"] = json.loads(job["context"])
        records = db.execute("SELECT * FROM events WHERE job=? ORDER BY sequence", (job["id"],)).fetchall()
    return job, [dict(event) for event in records]
