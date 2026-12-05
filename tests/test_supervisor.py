from dataclasses import replace
import json
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess
import sys

import pytest

from siger_updater import operations
from siger_updater.contracts import A07, PRODUCTION, VALIDATION, ZIP_NAME, Blocked
from siger_updater.journal import snapshot
from siger_updater.runtime import create_private, current_identity


@pytest.fixture(autouse=True)
def builtin_catalog(monkeypatch):
    # Las pruebas no dependen del catálogo protegido que exista en este equipo.
    monkeypatch.setattr(operations, "trusted", lambda: ((A07,), None))


@pytest.mark.parametrize("profile", [None, replace(PRODUCTION, enabled=False)])
def test_unknown_or_disabled_environment_rejected_before_installation_or_paths(monkeypatch, profile):
    monkeypatch.setattr(operations, "facts_for_operator", lambda: (profile, "sid", "account", True))

    def unexpected():
        pytest.fail("Un entorno no habilitado pasó al acceso operativo.")

    monkeypatch.setattr(operations, "installation_root", unexpected)
    with pytest.raises(Blocked, match="Entorno bloqueado"):
        operations.execute("actualizar", job_id="a" * 32, confirmation="a" * 32)


def test_production_owner_check_precedes_path_access(monkeypatch):
    monkeypatch.setattr(operations, "facts_for_operator", lambda: (PRODUCTION, "sid", r"DDN-SIGER\otro", False))
    monkeypatch.setattr(operations, "installation_root", lambda: pytest.fail("Se accedió a la instalación."))
    with pytest.raises(Blocked, match="cuenta propietaria"):
        operations.execute("detener", job_id="a" * 32, confirmation="a" * 32)


def test_wrong_owner_rejected_before_path_access(monkeypatch):
    monkeypatch.setattr(operations, "facts_for_operator", lambda: (VALIDATION, "sid", "otro", False))
    with pytest.raises(Blocked, match="cuenta propietaria"):
        operations.execute("detener", job_id="a" * 32, confirmation="a" * 32)


def test_detached_supervisor_survives_parent_exit(tmp_path):
    signal = tmp_path / "resultado.json"
    parent = tmp_path / "parent.py"
    child = tmp_path / "child.py"
    child.write_text("import pathlib,sys,time; time.sleep(0.7); pathlib.Path(sys.argv[1]).write_text('{\"conforme\":true}')",
                     encoding="ascii")
    parent.write_text(
        "import subprocess,sys\n"
        "subprocess.Popen([sys.executable,sys.argv[1],sys.argv[2]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, "
        "stderr=subprocess.DEVNULL, creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP)\n",
        encoding="ascii")
    subprocess.run([sys.executable, parent, child, signal], check=True, timeout=6)
    from time import monotonic, sleep
    deadline = monotonic() + 5
    while not signal.exists() and monotonic() < deadline:
        sleep(0.05)
    assert json.loads(signal.read_text(encoding="ascii")) == {"conforme": True}


def test_supervisor_separates_inspection_acl_and_authorization(tmp_path, monkeypatch):
    sid, _, _ = current_identity()
    custody = tmp_path / "custodia"
    create_private(custody, sid)
    monkeypatch.setattr(operations, "WORK_ROOT", custody)
    monkeypatch.setattr(operations, "root_access", lambda _sid: custody)
    monkeypatch.setattr(operations, "facts_for_operator", lambda: (VALIDATION, sid, "owner", True))
    monkeypatch.setattr(operations, "account_sid", lambda _: sid)
    monkeypatch.setattr(operations, "assert_loaded_profile", lambda _: None)
    monkeypatch.setattr(operations, "validation_address", lambda: {VALIDATION.address})
    monkeypatch.setattr(operations, "instance_lock", lambda _: nullcontext(False))
    monkeypatch.setattr(operations, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(operations, "verify_installation", lambda _: "distribution")
    calls = []
    fingerprint = "a" * 64

    class SimulatedOperations:
        def __init__(self, profile, sid, actor, installation, ledger, job, stage):
            self.stage = stage

        def run(self, context, source):
            calls.append(self.stage)
            if self.stage == "preparar":
                context["aclReview"] = {"fingerprint": fingerprint, "entries": [{"scope": "MySQL"}]}

    monkeypatch.setattr(operations, "Operation", SimulatedOperations)
    operations.execute("preparar", source=tmp_path / ZIP_NAME)
    job, _ = snapshot(custody / operations.DATABASE)
    assert job["status"] == "INSPECCIONADA" and "window" not in job["context"]
    with pytest.raises(Blocked, match="acepta"):
        operations.execute("verificar", job_id=job["id"])
    operations.execute("aceptar-acl", job_id=job["id"], confirmation=job["id"], acl_confirmation=fingerprint)
    operations.execute("verificar", job_id=job["id"])
    job, events = snapshot(custody / operations.DATABASE)
    assert job["status"] == "PREPARADA" and not any(event["kind"] == "VENTANA_AUTORIZADA" for event in events)
    assert calls == ["preparar", "verificar"]
    with pytest.raises(Blocked, match="Falta la confirmación"):
        operations.execute("detener", job_id=job["id"])
    deadline = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    operations.execute("detener", job_id=job["id"], confirmation=job["id"], reference="VAL-1", window_end=deadline)
    job, events = snapshot(custody / operations.DATABASE)
    assert job["status"] == "DETENIDA" and calls[-1] == "detener"
    assert any(event["kind"] == "VENTANA_AUTORIZADA" for event in events)


def test_identity_does_not_acquire_mutex_or_create_operational_journal(monkeypatch, tmp_path):
    sid, actor, _ = current_identity()
    base = tmp_path / "private"
    create_private(base, sid)
    monkeypatch.setattr(operations, "require_owner_session", lambda: (VALIDATION, sid, actor))
    monkeypatch.setattr(operations, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(operations, "verify_installation", lambda _: "distribution")
    monkeypatch.setattr(operations, "root_access", lambda _: base)
    monkeypatch.setattr(operations, "instance_lock", lambda _: pytest.fail("DPAPI usó el mutex operativo."))
    monkeypatch.setattr(operations, "identity_reference", lambda root, actual, profile, releases: "f" * 64)
    monkeypatch.setattr(operations, "probe_identity", lambda adapter, actual, name, expected: 1)
    notices = []
    operations.execute("identidad", notifier=notices.append)
    operations.execute("identidad", notifier=notices.append)
    assert len(notices) == 2 and all("DPAPI acreditada" in message for message in notices)
    assert len(list(base.glob("identidad-*"))) == 2
    assert not (base / operations.DATABASE).exists()


def test_inspection_restarts_after_block_before_stop(tmp_path, monkeypatch):
    sid, _, _ = current_identity()
    custody = tmp_path / "custodia"
    create_private(custody, sid)
    for name, value in (("WORK_ROOT", custody), ("root_access", lambda _sid: custody),
                        ("facts_for_operator", lambda: (VALIDATION, sid, "owner", True)),
                        ("account_sid", lambda _: sid), ("assert_loaded_profile", lambda _: None),
                        ("validation_address", lambda: {VALIDATION.address}),
                        ("instance_lock", lambda _: nullcontext(False)), ("installation_root", lambda: tmp_path),
                        ("verify_installation", lambda _: "distribution")):
        monkeypatch.setattr(operations, name, value)

    class ProbeFails:
        def __init__(self, profile, sid, actor, installation, ledger, job, stage):
            self.stage = stage

        def run(self, context, source):
            context["aclReview"] = context.get("aclReview", {"fingerprint": "f" * 64, "entries": []})
            if self.stage == "verificar":
                raise Blocked("Probe.ps1 terminó con código 1 · Common.ps1:72 · CantActivateDocumentInPipeline")

    monkeypatch.setattr(operations, "Operation", ProbeFails)
    operations.execute("preparar", source=tmp_path / ZIP_NAME)
    first, _ = snapshot(custody / operations.DATABASE)
    with pytest.raises(Blocked, match="CantActivateDocumentInPipeline"):
        operations.execute("verificar", job_id=first["id"])
    blocked, _ = snapshot(custody / operations.DATABASE)
    assert blocked["status"] == "BLOQUEADA_PREVIA" and blocked["stage"] == "verificar"
    with pytest.raises(Blocked):
        operations.execute("detener", job_id=first["id"], confirmation=first["id"])
    operations.execute("preparar", source=tmp_path / ZIP_NAME)
    second, events = snapshot(custody / operations.DATABASE)
    assert second["id"] != first["id"] and second["status"] == "INSPECCIONADA"
    assert f"Releva la ejecución {first['id']}" in events[0]["detail"]
    assert (custody / first["id"]).is_dir() and (custody / second["id"]).is_dir()


def test_new_update_after_complete_creates_a_new_run(tmp_path, monkeypatch):
    sid, _, _ = current_identity()
    custody = tmp_path / "custodia"
    create_private(custody, sid)
    for name, value in (("WORK_ROOT", custody), ("root_access", lambda _sid: custody),
                        ("facts_for_operator", lambda: (VALIDATION, sid, "owner", True)),
                        ("account_sid", lambda _: sid), ("assert_loaded_profile", lambda _: None),
                        ("validation_address", lambda: {VALIDATION.address}),
                        ("instance_lock", lambda _: nullcontext(False)), ("installation_root", lambda: tmp_path),
                        ("verify_installation", lambda _: "distribution")):
        monkeypatch.setattr(operations, name, value)

    class Done:
        def __init__(self, *args):
            pass

        def run(self, context, source):
            context["aclReview"] = {"fingerprint": "f" * 64, "entries": []}

    monkeypatch.setattr(operations, "Operation", Done)
    operations.execute("preparar", source=tmp_path / ZIP_NAME)
    first, _ = snapshot(custody / operations.DATABASE)
    from siger_updater.journal import Journal
    ledger = Journal(custody / operations.DATABASE)
    with __import__("sqlite3").connect(ledger.path) as db:
        db.execute("UPDATE jobs SET status='COMPLETA' WHERE id=?", (first["id"],))
    _, kept = snapshot(custody / operations.DATABASE)
    operations.execute("preparar", source=tmp_path / ZIP_NAME)
    second, _ = snapshot(custody / operations.DATABASE)
    assert second["id"] != first["id"] and second["status"] == "INSPECCIONADA"
    with __import__("sqlite3").connect(ledger.path) as db:
        old_status = db.execute("SELECT status FROM jobs WHERE id=?", (first["id"],)).fetchone()[0]
        old_events = db.execute("SELECT COUNT(*) FROM events WHERE job=?", (first["id"],)).fetchone()[0]
    assert old_status == "COMPLETA" and old_events == len(kept) and (custody / first["id"]).is_dir()
