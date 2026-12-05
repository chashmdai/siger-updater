from copy import deepcopy

import pytest

from siger_updater.contracts import (
    Blocked, JAR_HASH, SOURCE_JAR_HASH, VALIDATION, PRODUCTION, check_backup, check_journal,
    check_originals, check_restore, check_status, identity_result,
)

USER = "DDN-TEST-SIGER\\svc-siger-validacion"
SID = "S-1-5-21-1-2-3-456"
BACKUP = r"D:\custodia\respaldo"
ROOT = r"D:\sigervalidacion"
OLD = ROOT + r"\releases\initial-20261201-010000\app\siger-a.jar"
NEW = ROOT + r"\releases\update-20261201-010000\app\siger-a.jar"
CANDIDATE = dict(candidate_hash=JAR_HASH, candidate_version="0.9.1")


def test_profiles():
    # Evidencia de producción (2026-12-01): DDN-SIGER 192.168.100.9, MySQL 8.4.13, servicios SIGER y SIGERMySQL.
    assert VALIDATION.enabled and PRODUCTION.enabled
    assert VALIDATION.acl_acceptance and not PRODUCTION.acl_acceptance
    assert PRODUCTION.services == ("SIGER", "SIGERMySQL")
    assert PRODUCTION.mysql == VALIDATION.mysql == "8.4"
    assert PRODUCTION.address == "192.168.100.9" and PRODUCTION.account == r"DDN-SIGER\svc-siger"


@pytest.fixture
def identity():
    return dict(sid=SID, account=USER, administrator=False, instanceOwner=True, dpapi=True,
                clixmlTotal=2, clixmlDecrypted=2, defender="NO_CONFIGURADO")


def test_identity(identity):
    assert identity_result(identity, SID, USER) == 2


@pytest.mark.parametrize(("key", "value"), [
    ("sid", "S-1-5-21-1-2-3-457"), ("account", "TEST\\otro"), ("administrator", True),
    ("administrator", 0), ("instanceOwner", False), ("dpapi", "true"), ("clixmlTotal", 0),
    ("clixmlDecrypted", 1), ("clixmlDecrypted", 2.0), ("defender", "MOTOR_INACTIVO"),
    ("defender", "ESTADO_NO_LEGIBLE"),
])
def test_identity_rejects_bad_field(identity, key, value):
    identity[key] = value
    with pytest.raises(Blocked):
        identity_result(identity, SID, USER)


@pytest.fixture
def status():
    return dict(jarMatches=True, running=True, mysqlOwn=True, jarHash=JAR_HASH, manifestVersion="0.9.1",
                manifestSchema=26, flywayFailed=0, dbSchema=26, journal="COMPLETE", mode="Proceso",
                health="UP", healthVersion="0.9.1", healthSchema=26)


def check(status, running=True):
    check_status(status, running=running, version="0.9.1", schema=26, active_hash=JAR_HASH, phase={"COMPLETE"},
                 since=None)


def test_process_and_services(status):
    check(status)
    status.update(mode="Servicios", appServiceState="Running", mysqlServiceState="Running")
    check(status)
    status.update(running=False, appServiceState="Stopped", health="NOT_CHECKED")
    check(status, False)
    status["mysqlServiceState"] = "Stopped"
    with pytest.raises(Blocked):
        check(status, False)


@pytest.mark.parametrize(("key", "value"), [
    ("running", 1), ("mysqlOwn", False), ("jarMatches", "true"), ("jarHash", SOURCE_JAR_HASH),
    ("dbSchema", 25), ("flywayFailed", 1), ("healthSchema", 24), ("healthVersion", "0.8.1"),
    ("journal", "PENDING_START"), ("health", "UNAVAILABLE"), ("mode", "Automático"),
])
def test_checks_reject_zero_exit_without_evidence(status, key, value):
    status[key] = value
    with pytest.raises(Blocked):
        check(status)


def test_evidence_chain_uses_exact_backup_and_previous_jar():
    backup = dict(namespace="SIGER-A-2026", complete=True, sourceRoot=ROOT, database="siger_a_inst",
                  jarSha256=SOURCE_JAR_HASH, manifestSha256=JAR_HASH)
    restore = dict(namespace="SIGER-A-RESTORE-CHECK", completed=True, sourceBackup=BACKUP,
                   sourceJarSha256=SOURCE_JAR_HASH, schema="siger_a_restore_20261201010000_1a2b3c",
                   documentsVerified=3)
    journal = dict(phase="PENDING_START", backup=BACKUP, previousJar=OLD, candidateJar=NEW,
                   previousSha256=SOURCE_JAR_HASH, candidateSha256=JAR_HASH, candidateVersion="0.9.1")
    check_backup(backup, ROOT, "siger_a_inst", SOURCE_JAR_HASH)
    check_restore(restore, BACKUP, SOURCE_JAR_HASH)
    check_journal(journal, phase="PENDING_START", backup=BACKUP, previous_hash=SOURCE_JAR_HASH,
                  previous_jar=OLD, candidate_jar=NEW, **CANDIDATE)
    for field in journal:
        wrong = deepcopy(journal)
        wrong[field] = "discrepante"
        with pytest.raises(Blocked):
            check_journal(wrong, phase="PENDING_START", backup=BACKUP, previous_hash=SOURCE_JAR_HASH,
                          previous_jar=OLD, candidate_jar=NEW, **CANDIDATE)
    with pytest.raises(Blocked):
        check_restore(restore, BACKUP + "-anterior", SOURCE_JAR_HASH)


def test_originals_require_exact_restore_before_start_and_preserve_all_after():
    assert check_originals({"originals": [2, 2, 0, 0]}, running=False) == [2, 2, 0, 0]
    assert check_originals({"originals": [3, 2, 1, 0]}, running=True) == [3, 2, 1, 0]
    for values, running in [([3, 2, 1, 0], False), ([2, 3, 0, 1], True), ([4, 2, 1, 0], True)]:
        with pytest.raises(Blocked):
            check_originals({"originals": values}, running=running)
