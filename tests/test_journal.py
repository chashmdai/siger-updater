from contextlib import closing
import sqlite3

import pytest

from siger_updater.contracts import Blocked
from siger_updater.journal import FLOW, Journal, interruption, restartable, snapshot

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


@pytest.mark.parametrize("stage, interrupted", [("preparar", False), ("verificar", False), ("verificar", True)])
def test_block_before_stop_can_be_relieved_and_is_preserved(journal, stage, interrupted):
    finish_before(journal, stage)
    start(journal, stage)
    journal.block(JOB, "Probe.ps1 terminó con código 1.", interrupted=interrupted)
    blocked, before = snapshot(journal.path)
    assert restartable(blocked)
    journal.create("b" * 32, "PENDIENTE", "propietario", "SID", "boot-1", {}, worker=(7, "t", 2))
    current, events = snapshot(journal.path)
    assert current["id"] == "b" * 32 and current["status"] == "EN_CURSO"
    assert f"Releva la ejecución {JOB}" in events[0]["detail"]
    with closing(sqlite3.connect(journal.path)) as db:
        old = db.execute("SELECT status, stage FROM jobs WHERE id=?", (JOB,)).fetchone()
        kinds = [row[0] for row in db.execute("SELECT kind FROM events WHERE job=? ORDER BY sequence", (JOB,))]
    assert old == (blocked["status"], stage)
    assert kinds == [event["kind"] for event in before] + ["RELEVADA"]


@pytest.mark.parametrize("stage", ["detener", "respaldar", "ensayar", "actualizar"])
def test_block_after_stop_still_requires_manual_review(journal, stage):
    finish_before(journal, stage)
    start(journal, stage)
    journal.block(JOB, "Precondición discordante.")
    job, _ = snapshot(journal.path)
    assert job["status"] == "BLOQUEADA_PREVIA" and not restartable(job)
    with pytest.raises(Blocked, match="requiere atención"):
        journal.create("b" * 32, "PENDIENTE", "propietario", "SID", "boot-1", {})


def test_block_after_boundary_is_not_restartable(journal):
    finish_before(journal, "actualizar")
    start(journal, "actualizar")
    journal.boundary(JOB)
    journal.block(JOB, "Fallo la migracion.")
    job, _ = snapshot(journal.path)
    assert job["status"] == "BLOQUEADA_TRAS_LIMITE" and not restartable(job)


def test_new_run_after_complete_preserves_previous_run(journal):
    finish_before(journal, None)
    before = [dict(event) for event in snapshot(journal.path)[1]]
    journal.create("b" * 32, "PENDIENTE", "propietario", "SID", "boot-1", {}, worker=(7, "t", 2))
    current, _ = snapshot(journal.path)
    assert current["id"] == "b" * 32
    with closing(sqlite3.connect(journal.path)) as db:
        db.row_factory = sqlite3.Row
        old = db.execute("SELECT status FROM jobs WHERE id=?", (JOB,)).fetchone()["status"]
        events = [dict(row) for row in db.execute("SELECT * FROM events WHERE job=? ORDER BY sequence", (JOB,))]
    assert old == "COMPLETA" and events == before
