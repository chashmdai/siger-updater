import pytest

from siger_updater.contracts import Blocked
from siger_updater.journal import FLOW, Journal, interruption, snapshot

JOB = "a" * 32


@pytest.fixture
def journal(tmp_path):
    ledger = Journal(tmp_path / "operaciones.sqlite3")
    ledger.create(JOB, "ventana-auditada", "propietario", "SID", "boot-1", {"zip": "A07"})
    return ledger


def start(ledger, step):
    ledger.begin(JOB, step, 42, "pid-stamp", 2, authorized=step in {"actualizar", "detener", "arrancar"})


def finish_before(ledger, target):
    for stage in FLOW:
        if target == stage:
            break
        start(ledger, stage)
        if stage == "actualizar":
            ledger.boundary(JOB)
        ledger.finish(JOB, stage, {"zip": "A07"})


def test_no_skip_or_duplicate(journal):
    with pytest.raises(Blocked):
        start(journal, "arrancar")
    start(journal, "preparar")
    with pytest.raises(Blocked):
        start(journal, "preparar")
    with pytest.raises(Blocked):
        journal.create("b" * 32, "segunda", "propietario", "SID", "boot-1", {})


def test_entire_flow_persists(journal):
    finish_before(journal, None)
    job, events = snapshot(journal.path)
    assert job["status"] == "COMPLETA"
    assert job["migration_boundary"] == 1
    assert sum(e["kind"] == "AUTORIZADA" for e in events) == 3
    assert sum(e["kind"] == "CONFORME" for e in events) == len(FLOW)


@pytest.mark.parametrize("stage", list(FLOW))
@pytest.mark.parametrize("cut", ["antes_de_lanzar", "lanzamiento_incierto", "postcondicion_perdida"])
def test_crash_each_phase(journal, stage, cut):
    finish_before(journal, stage)
    start(journal, stage)
    if stage == "actualizar" and cut != "antes_de_lanzar":
        journal.boundary(JOB)
    if cut == "postcondicion_perdida":
        journal.record(JOB, stage, "SALIDA", "Código 0.")
    loaded = Journal(journal.path)
    loaded.block(JOB, "Supervisor interrumpido.", interrupted=True)
    record, events = snapshot(journal.path)
    assert record["status"] == ("INTERRUMPIDA_TRAS_LIMITE" if record["migration_boundary"] else "INTERRUMPIDA_PREVIA")
    assert events[-1]["kind"] == record["status"]
    with pytest.raises(Blocked):
        start(loaded, stage)


def test_explicit_pre_vs_post_boundary(journal):
    finish_before(journal, "actualizar")
    start(journal, "actualizar")
    journal.block(JOB, "Precondición discordante.")
    job, _ = snapshot(journal.path)
    assert job["status"] == "BLOQUEADA_PREVIA"


def test_interruption_classification():
    job = {"boot": "one", "worker_time": "a"}
    assert "reinició" in interruption(job, boot="two", process_time=None, current_session_state="no observable")
    assert "RDP" in interruption(job, boot="one", process_time="a", current_session_state="desconectada")
    assert "posible" in interruption(job, boot="one", process_time=None, current_session_state="no observable")
    assert "notificó" in interruption(job, boot="one", process_time=None, current_session_state="no observable",
                                      logoff_observed=True)
    assert "ya no está activo" in interruption(job, boot="one", process_time="reused", current_session_state="activa")
