from datetime import datetime, timezone
from pathlib import Path

import pytest

from siger_updater.approval import AclReview, require_acl_ack, require_window, window_record
from siger_updater.contracts import Blocked, PRODUCTION, VALIDATION
from siger_updater.journal import Journal, snapshot

SID = "S-1-5-11"
MASK = 0x1301BF
NOW = datetime(2026, 12, 1, 18, tzinfo=timezone.utc)


def test_production_never_accepts_acl_observations(tmp_path):
    review = AclReview(PRODUCTION)
    assert review.report("MySQL") is None and review.require_known("MySQL", {"entries": []}) is None
    assert review.document()["entries"] == []
    # Sin informe, assert_acl bloquea la primera concesión amplia: es el comportamiento estricto de producción.
    from siger_updater.runtime import OPERATING_SYSTEM, assert_acl
    with pytest.raises(Blocked, match="ACL demasiado amplia"):
        assert_acl(tmp_path, OPERATING_SYSTEM, report=review.report("Instancia SIGER"))


def test_acl_review_requires_an_enabled_profile():
    from dataclasses import replace
    with pytest.raises(Blocked, match="no habilitado"):
        AclReview(replace(PRODUCTION, enabled=False))


def test_acl_fingerprint_binds_scope_mask_and_explicit_location():
    acl = AclReview(VALIDATION)
    report = acl.report("Instancia SIGER")
    report(Path("D:/root"), SID, MASK, 3)
    report(Path("D:/root/common"), SID, MASK, 16)
    before = acl.document()
    report(Path("D:/root/new"), SID, MASK, 16)
    after = acl.document()
    assert before["fingerprint"] == after["fingerprint"]
    assert before["entries"][-1]["count"] != after["entries"][-1]["count"]
    check = acl.require_known("Instancia SIGER", after)
    check(Path("D:/root/another"), SID, MASK, 16)
    with pytest.raises(Blocked):
        check(Path("D:/root/another"), SID, MASK, 0)
    report(Path("D:/root/another"), SID, MASK, 0)
    assert acl.document()["fingerprint"] != before["fingerprint"]


def test_acl_ack_and_window_are_independent_and_audited(tmp_path):
    job = "d" * 32
    ledger = Journal(tmp_path / "record.sqlite3")
    acl = AclReview(VALIDATION)
    acl.report("MySQL")(Path("D:/runtime/bin"), SID, MASK, 16)
    review = acl.document()
    context = {"aclReview": review}
    ledger.create(job, "PENDIENTE", "owner", "test-sid", "boot", context, worker=(25, "stamp", 2))
    ledger.finish(job, "preparar", context)
    with pytest.raises(Blocked, match="acepta"):
        require_acl_ack(context)
    with pytest.raises(Blocked, match="no coincide"):
        ledger.acknowledge_acl(job, "0" * 64)
    ledger.acknowledge_acl(job, review["fingerprint"])
    with pytest.raises(Blocked, match="no coincide"):
        ledger.acknowledge_acl(job, review["fingerprint"])
    current, events = snapshot(ledger.path)
    context = current["context"]
    assert events[-1]["kind"] == "ACL_ACEPTADAS"
    assert "test-sid" in events[-1]["detail"]
    require_acl_ack(context)
    with pytest.raises(Blocked, match="Falta la autorización"):
        require_window(context, now=NOW)
    ledger.begin(job, "verificar", 25, "stamp", 2, authorized=False)
    ledger.finish(job, "verificar", context)
    window = window_record("VAL-1", "2026-12-01T19:00:00Z", now=NOW)
    context["window"] = window
    ledger.begin(job, "detener", 25, "stamp", 2, authorized=True, window=window, context=context)
    current, events = snapshot(ledger.path)
    assert current["reference"] == "VAL-1" and current["context"]["window"] == window
    assert {"ACL_ACEPTADAS", "VENTANA_AUTORIZADA", "AUTORIZADA"} <= {event["kind"] for event in events}
    require_window(context, now=NOW)
    with pytest.raises(Blocked, match="ya no está vigente"):
        require_window(context, now=datetime(2026, 12, 1, 19, tzinfo=timezone.utc))


@pytest.mark.parametrize("end", ["2026-12-01T18:00:00Z", "2026-12-01T19:00:00+00:00", "2026-42-01T19:00:00Z"])
def test_invalid_windows_fail_closed(end):
    with pytest.raises(Blocked):
        window_record("VAL-1", end, now=NOW)
