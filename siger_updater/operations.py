"""Orquestación local. Las mutaciones están a cargo de los scripts de SIGER."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import uuid

from .contracts import (
    Blocked, JAR_HASH, SOURCE_JAR_HASH, SOURCE_SCHEMA, SOURCE_VERSION, TARGET_SCHEMA, TARGET_VERSION,
    VALIDATION, ZIP_HASH, ZIP_SIZE, check_backup, check_journal, check_originals, check_restore, check_status,
    identity_result, require, same_path,
)
from .files import digest, local_path, read_json, stage_zip, verify_release, within
from .journal import FLOW, Journal, interruption, snapshot
from .powershell import Adapter, DATA
from .runtime import (
    OPERATING_SYSTEM, WORK_ROOT, account_sid, assert_acl, assert_loaded_profile, assert_tree, boot_marker, create_private,
    current_identity, host_profile, installation_root, instance_lock, policy, process_stamp,
    session_id, session_state, validation_address, verify_installation,
)

CRITICAL = {"detener", "actualizar", "arrancar"}
DATABASE = "operaciones.sqlite3"
WORKSPACE = WORK_ROOT
JOB = re.compile(r"[0-9a-f]{32}")
OLD = {None, "COMPLETE"}
GIB = 1024 ** 3


def facts_for_operator():
    profile = host_profile()
    sid, account, admin = current_identity()
    owner = bool(profile and profile.enabled and not admin and account.casefold() == profile.account.casefold())
    return profile, sid, account, owner


def root_access(sid):
    assert_acl(WORK_ROOT, OPERATING_SYSTEM | {sid}, private=True, ancestors=True)
    return WORK_ROOT


def load_snapshot(sid):
    root = root_access(sid)
    path = root / DATABASE
    if path.exists():
        assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
    return snapshot(path)


def shell51():
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.WinDLL("kernel32").GetSystemDirectoryW(buffer, len(buffer))
    require(0 < length < len(buffer), "No se encontró el directorio protegido de Windows.")
    return Path(buffer.value) / "WindowsPowerShell/v1.0/powershell.exe"


def latest_notice(job, events=()):
    if job["status"] != "EN_CURSO":
        return ""
    current_boot = boot_marker()
    same_boot = job["boot"] == current_boot
    return interruption(job, boot=current_boot,
                        process_time=process_stamp(job["worker_pid"]) if same_boot else None,
                        current_session_state=session_state(job["session"]) if same_boot else "no observable",
                        logoff_observed=any(item["kind"] == "CIERRE_SESION_OBSERVADO" for item in events))


def observed_worker(job):
    return (job["status"] == "EN_CURSO" and job["boot"] == boot_marker()
            and job["worker_time"] is not None and process_stamp(job["worker_pid"]) == job["worker_time"])


def _verified_context(facts):
    return {key: facts.get(key) for key in (
        "mode", "activeJar", "database", "health", "manifestVersion", "manifestSchema", "mysqlVersion",
        "serviceNames", "formulario", "correo", "dbSchema", "journal",
    ) if key in facts}


def _instance_descriptor(root, sid, released):
    writer = OPERATING_SYSTEM | {sid}
    assert_acl(root, writer, ancestors=True)
    for folder in ("config", "data", "data/documents", "logs", "tmp", "run", "mysql", "mysql/data", "releases"):
        assert_acl(root / folder, writer, private=folder in {"tmp", "config", "data/documents", "logs", "mysql/data"})
    assert_tree(root / "config", writer, private=True)
    for path in (root / "mysql/my.ini", root / "config/initialized.marker", root / "config/secrets.clixml"):
        assert_acl(path, writer, private=True)
    require(not (root / "config/piloto-cerrado.json").exists(), "La validación está cerrada.")
    require(not (root / "config/update-state.json.new").exists()
            and not (root / "config/instance.json.new").exists(), "Hay una escritura oficial interrumpida.")
    require(not any((root / "tmp").glob("client-*.cnf")), "Hay temporales privados de MySQL pendientes de revisión.")
    config = root / "config/instance.json"
    descriptor = read_json(config)
    require(descriptor.get("namespace") == "SIGER-A-2026" and same_path(descriptor.get("root"), str(root))
            and descriptor.get("ownerSid") == sid and descriptor.get("purpose") == VALIDATION.purpose
            and descriptor.get("mode") == "INSTITUCIONAL", "El descriptor no corresponde a la validación autorizada.")
    require(re.fullmatch(r"siger_a_[a-z0-9_]{1,40}", str(descriptor.get("database", ""))), "Esquema ajeno a SIGER.")
    ports = [descriptor.get(key) for key in ("webPort", "mysqlPort")]
    require(len(set(ports)) == 2 and all(type(port) is int and 1024 <= port <= 65535 for port in ports),
            "Puertos locales no válidos.")
    release_root = root / "releases"
    active = within(Path(descriptor["activeJar"]), release_root)
    require(active.parent.name.casefold() == "app" and active.name.casefold() == "siger-a.jar",
            "La ubicación del JAR activo no corresponde a un release de SIGER.")
    assert_acl(active, writer, ancestors=True)
    assert_acl(active.parent.parent / "manifest.json", writer, ancestors=True)
    require(descriptor.get("jarSha256", "").lower() in {SOURCE_JAR_HASH, JAR_HASH}
            and digest(active) == descriptor["jarSha256"].lower(), "El SHA-256 del JAR activo no está acreditado.")
    for key, binaries in {"javaHome": ("java.exe",), "mysqlHome": ("mysqld.exe", "mysql.exe", "mysqldump.exe")}.items():
        top = local_path(Path(descriptor[key]))
        assert_acl(top, writer, ancestors=True)
        for name in binaries:
            assert_acl(top / "bin" / name, writer, ancestors=True)
        # El proveedor y la firma Authenticode se verifican antes de invocar Java o MySQL.
        assert_tree(top / "bin", writer)
        for component in ("lib", "conf"):
            if (top / component).exists():
                assert_tree(top / component, writer)
    official = assert_acl(root / "scripts", writer, ancestors=True)
    actual_scripts = set()
    for path in official.rglob("*"):
        assert_acl(path, writer)
        if path.is_file():
            key = path.relative_to(root).as_posix()
            require(key in released and digest(path) == released[key], "Un script instalado difiere de A07.")
            actual_scripts.add(key)
    require(actual_scripts == {key for key in released if key.startswith("scripts/")},
            "El conjunto de scripts instalados difiere del release verificado.")
    if (root / "config/service.json").exists():
        assert_acl(root / "service/SigerService.exe", writer, ancestors=True)
    return descriptor, official


def disk_check(root, *, initial):
    size = 0
    for current, folders, files in os.walk(root, onerror=lambda error: _disk_error(error)):
        for name in folders + files:
            path = Path(current) / name
            info = path.lstat()
            require(not info.st_file_attributes & 0x400, "La instancia contiene un enlace o punto de reanálisis.")
            if path.is_file():
                size += info.st_size
    required = max(20 * GIB, size * (3 if initial else 2))
    free = shutil.disk_usage(root).free
    require(free >= required, f"Espacio libre insuficiente en D:. Se requieren al menos {required / GIB:.1f} GiB.")
    return free // GIB


def _disk_error(error):
    raise Blocked("No se pudo verificar todo el espacio ocupado por la instancia.") from error


def _status(adapter, official, root, sid, restore_schema=None):
    status = adapter.status(official, restore_schema)
    require(status.get("ownerSid") == sid and same_path(status.get("root"), str(root))
            and status.get("purpose") == VALIDATION.purpose and status.get("namespace") == "SIGER-A-2026",
            "La sonda oficial respondió por otra instancia.")
    require(re.fullmatch(r"8\.4\.[0-9]+(?:[-+][A-Za-z0-9.]+)?", str(status.get("mysqlVersion", ""))),
            "El MySQL propio no corresponde a la rama 8.4 de validación.")
    return status


def _same_topology(status, context):
    base = context["original"]
    require(status["mode"] == base["mode"] and status["database"] == base["database"]
            and status.get("serviceNames") == base.get("serviceNames"), "Cambió la topología durante la ejecución.")


def _old_status(status, *, running):
    check_status(status, running=running, version=SOURCE_VERSION, schema=SOURCE_SCHEMA,
                 active_hash=SOURCE_JAR_HASH, phase=OLD)


def _target_status(status, *, running, phase):
    check_status(status, running=running, version=TARGET_VERSION, schema=TARGET_SCHEMA,
                 active_hash=JAR_HASH, phase={phase})


def _prior_facts(adapter, official, root, job_dir, writer, context, *, needs_restore):
    backup = within(job_dir / "respaldo", job_dir)
    assert_tree(backup, writer, private=True)
    result = adapter.backup_facts(official, backup)
    check_backup(result, str(root), context["original"]["database"], SOURCE_JAR_HASH)
    backup_hash = digest(backup / "backup.json")
    if "backupManifest" in context:
        require(backup_hash == context["backupManifest"], "La constancia del respaldo cambió.")
    if needs_restore:
        restore = within(job_dir / "restauracion", job_dir)
        assert_tree(restore, writer, private=True)
        result_path = restore / "restore-result.json"
        check_restore(read_json(result_path), str(backup), SOURCE_JAR_HASH)
        require(digest(result_path) == context["restoreManifest"], "La constancia del ensayo cambió.")
    return backup_hash


def _check_promotion(root, directory, context, status, phase):
    path = root / "config/update-state.json"
    writers = OPERATING_SYSTEM | {current_identity()[0]}
    assert_acl(path, writers, private=True)
    journal = read_json(path)
    check_journal(journal, phase=phase, backup=str(directory / "respaldo"), previous_hash=SOURCE_JAR_HASH,
                  previous_jar=context["original"]["activeJar"], candidate_jar=status["activeJar"])
    candidate = within(Path(status["activeJar"]), root / "releases")
    tag = candidate.parent.parent.name
    require(re.fullmatch(r"update-[0-9]{8}-[0-9]{6}", tag), "La candidata no quedó en el directorio oficial de promoción.")
    previous = root / "config" / f"instance-{tag}.previous.json"
    assert_acl(previous, writers, private=True)
    require(digest(previous) == context["descriptorHash"], "El descriptor anterior difiere de la línea base.")
    return digest(path)


class Operation:
    def __init__(self, profile, sid, actor, installation, ref, journal, job, stage):
        self.profile, self.sid, self.actor = profile, sid, actor
        self.installation, self.reference = installation, ref
        self.journal, self.job, self.stage = journal, job, stage
        self.root = Path(profile.root)
        self.folder = WORK_ROOT / job
        self.writers = OPERATING_SYSTEM | {sid}
        self.adapter = Adapter(shell51(), installation / "PowerShell7/pwsh.exe", self.root, self.folder, self.log)

    def log(self, kind, detail):
        self.journal.record(self.job, self.stage, kind, detail)

    def prepare(self, source, context):
        stage_zip(source, self.folder)
        self.log("PAQUETE", f"Registro A07. SHA-256 {ZIP_HASH}. {ZIP_SIZE:,} bytes.")
        return context

    def run(self, context, source=None):
        if self.stage == "preparar":
            self.prepare(source, context)
        release, expected = verify_release(self.folder)
        descriptor, official = _instance_descriptor(self.root, self.sid, expected)
        root = self.root
        self.adapter.invoke(DATA / "Verify-Targets.ps1", "-JavaHome", descriptor["javaHome"],
                            "-MySqlHome", descriptor["mysqlHome"])
        if self.stage == "preparar":
            result = self.adapter.invoke(official / "Test-ServiceIdentity.ps1", result="identity")
            total = identity_result(result, self.sid, self.actor)
            self.log("IDENTIDAD", f"{total} de {total} archivos CLIXML verificados por la sonda oficial.")
        status = _status(self.adapter, official, root, self.sid, context.get("restoreSchema"))
        if self.stage == "preparar":
            _old_status(status, running=True)
            free = disk_check(root, initial=True)
            context.update(original=_verified_context(status), descriptorHash=digest(root / "config/instance.json"),
                           freeGiB=free, profile=self.profile.label)
            self.log("INSTANCIA", f"SIGER {SOURCE_VERSION} · esquema {SOURCE_SCHEMA} · {status['mode']} · "
                                  f"MySQL {status['mysqlVersion']} · {free} GiB disponibles.")
            return context

        _same_topology(status, context)
        if self.stage != "arrancar":
            require(context["descriptorHash"] == digest(root / "config/instance.json"),
                    "Cambió el descriptor activo entre las etapas.")
            _old_status(status, running=self.stage == "detener")
        else:
            _target_status(status, running=False, phase="PENDING_START")
            require(context.get("officialJournal") == _check_promotion(root, self.folder, context, status, "PENDING_START"),
                    "Cambió el diario oficial tras la promoción.")
        if self.stage in {"actualizar", "arrancar"}:
            check_originals(status, running=False)
        self._change(context, release, official)
        return context

    def _reauthorize(self, context):
        require(policy(self.installation, self.profile, context["distributionHash"]) == self.reference
                and digest(self.installation / "validacion-autorizada.json") == context["policyHash"],
                "Cambió la autorización local durante la operación.")

    def _change(self, context, release, official):
        root, folder, stage = self.root, self.folder, self.stage
        backup, restore = folder / "respaldo", folder / "restauracion"
        invoke = self.adapter.invoke
        if stage in {"respaldar", "ensayar", "actualizar"}:
            disk_check(root, initial=False)
        if stage in {"ensayar", "actualizar", "arrancar"}:
            _prior_facts(self.adapter, official, root, folder, self.writers, context,
                         needs_restore=stage in {"actualizar", "arrancar"})
        self._reauthorize(context)

        if stage == "detener":
            invoke(official / "Stop.ps1")
        elif stage == "respaldar":
            local_path(backup, exists=False)
            require(not backup.exists(), "La carpeta de respaldo debe ser nueva.")
            invoke(official / "Backup.ps1", "-Destination", backup)
            context["backupManifest"] = _prior_facts(self.adapter, official, root, folder, self.writers, context,
                                                      needs_restore=False)
            self.log("RESPALDO", f"Respaldo verificado. SHA-256 de backup.json {context['backupManifest']}.")
        elif stage == "ensayar":
            local_path(restore, exists=False)
            require(not restore.exists(), "La carpeta del ensayo debe ser nueva.")
            invoke(release / "scripts/Restore-Check.ps1", "-BackupDirectory", backup, "-Destination", restore,
                   engine=self.adapter.ps7)
            assert_tree(restore, self.writers, private=True)
            result = read_json(restore / "restore-result.json")
            check_restore(result, str(backup), SOURCE_JAR_HASH)
            context.update(restoreManifest=digest(restore / "restore-result.json"), restoreSchema=result["schema"],
                           documentsVerified=result["documentsVerified"])
            self.log("RESTAURACION", f"Esquema {result['schema']}. Documentos verificados {result['documentsVerified']}.")
        elif stage == "actualizar":
            invoke(official / "Update.ps1", "-Release", release, "-BackupDirectory", backup,
                   before_spawn=lambda: self.journal.boundary(self.job))
        elif stage == "arrancar":
            invoke(official / "Start.ps1")
        else:
            raise Blocked("Etapa fuera del catálogo.")

        after = _status(self.adapter, official, root, self.sid, context.get("restoreSchema"))
        _same_topology(after, context)
        if context.get("restoreSchema"):
            context["originals"] = check_originals(after, running=stage == "arrancar")
        if stage == "actualizar":
            _target_status(after, running=False, phase="PENDING_START")
            context["officialJournal"] = _check_promotion(root, folder, context, after, "PENDING_START")
            context["promoted"] = _verified_context(after)
            self.log("MIGRACION", "Esquema 26 acreditado. Candidata seleccionada, pendiente de arranque.")
        elif stage == "arrancar":
            _target_status(after, running=True, phase="COMPLETE")
            context["officialJournal"] = _check_promotion(root, folder, context, after, "COMPLETE")
            context["final"] = _verified_context(after)
            self.log("HTTPS", "Salud UP, SIGER 0.9.1, esquema 26. Diario oficial COMPLETE.")
        else:
            _old_status(after, running=False)
        require(not any((root / "tmp").glob("client-*.cnf")), "Quedó un temporal de MySQL pendiente de revisión.")


def execute(stage, *, source=None, job_id=None, confirmation=None, notifier=lambda _: None):
    profile, sid, actor, owner = facts_for_operator()
    require(profile is VALIDATION and profile.enabled, "Entorno bloqueado. Solo se admite validación local.")
    require(owner and sid == account_sid(profile.account), "Abre el actualizador con la cuenta propietaria.")
    assert_loaded_profile(sid)
    require(profile.address in validation_address(), "La dirección local de validación no coincide.")
    require(stage in {*FLOW, "reconciliar"}, "Etapa no reconocida.")
    installation = installation_root()
    distr = verify_installation(installation)
    reference = policy(installation, profile, distr, enforce_window=stage != "reconciliar")
    base = root_access(sid)
    with instance_lock(sid) as abandoned:
        previous, events = load_snapshot(sid)
        path = base / DATABASE
        if path.exists():
            assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
        journal = Journal(path)
        assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
        if previous and previous["status"] == "EN_CURSO":
            require(not observed_worker(previous), "El supervisor anterior sigue activo.")
            journal.block(previous["id"], latest_notice(previous, events), interrupted=True)
            notifier("Ejecución interrumpida. Se preservaron las evidencias.")
            return
        if stage == "reconciliar":
            if previous and previous["status"] in {v[1] for v in FLOW.values() if v[1] != "COMPLETA"}:
                if previous["boot"] != boot_marker() or previous["session"] != session_id() or abandoned:
                    journal.block(previous["id"], "Interrupción entre etapas. Revisión manual requerida.", interrupted=True)
            return
        require((stage not in CRITICAL) or confirmation == job_id,
                "Falta la confirmación de la operación crítica.")
        if stage == "preparar":
            require(source is not None and (not previous or previous["status"] == "COMPLETA"),
                    "Hay una ejecución anterior pendiente o falta un paquete.")
            job_id = uuid.uuid4().hex
            folder = base / job_id
            create_private(folder, sid)
            create_private(folder / "temp", sid)
            context = {"distributionHash": distr, "zipHash": ZIP_HASH,
                       "policyHash": digest(installation / "validacion-autorizada.json")}
            journal.create(job_id, reference, actor, sid, boot_marker(), context,
                           worker=(os.getpid(), process_stamp(), session_id()))
        else:
            require(isinstance(job_id, str) and JOB.fullmatch(job_id) and previous and previous["id"] == job_id,
                    "Identificador de ejecución inválido.")
            if previous["boot"] != boot_marker() or previous["session"] != session_id() or abandoned:
                journal.block(job_id, "Interrupción entre etapas. Revisión manual requerida.", interrupted=True)
                return
            require(previous["sid"] == sid and previous["reference"] == reference,
                    "Cambió la identidad o la autorización de la ejecución.")
            context = previous["context"]
            require(context["distributionHash"] == distr, "La distribución cambió durante la ejecución.")
            require(context["policyHash"] == digest(installation / "validacion-autorizada.json"),
                    "La autorización cambió durante la ejecución.")
            assert_acl(base / job_id, OPERATING_SYSTEM | {sid}, private=True)
            assert_acl(base / job_id / "temp", OPERATING_SYSTEM | {sid}, private=True)
            journal.begin(job_id, stage, os.getpid(), process_stamp(), session_id(), authorized=stage in CRITICAL)
        operation = Operation(profile, sid, actor, installation, reference, journal, job_id, stage)
        try:
            operation.run(context, source)
            journal.finish(job_id, stage, context)
        except Exception as error:
            detail = str(error) if isinstance(error, Blocked) else f"Error interno controlado ({type(error).__name__})."
            journal.block(job_id, detail)
            raise Blocked(detail) from error


def export_evidence(job, events, path):
    path = local_path(path, exists=False)
    require(job and JOB.fullmatch(job["id"]) and path.parent == WORK_ROOT / job["id"]
            and re.fullmatch(r"Bitacora-[a-f0-9]{8}\.json", path.name), "Destino de bitácora inválido.")
    sid = current_identity()[0]
    assert_acl(path.parent, OPERATING_SYSTEM | {sid}, private=True)
    envelope = {"format": "SIGER-UPDATER-1", "job": job, "events": events}
    payload = json.dumps(envelope, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    envelope["contenidoSha256"] = hashlib.sha256(payload).hexdigest()
    with path.open("x", encoding="utf-8") as stream:
        json.dump(envelope, stream, ensure_ascii=False, indent=2, sort_keys=True)
    assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
