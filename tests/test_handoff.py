from types import SimpleNamespace

from siger_updater import handoff
from siger_updater.runtime import current_identity


def test_native_event_waits_for_owner_acknowledgment(monkeypatch):
    sid, _, _ = current_identity()
    monkeypatch.setattr(handoff, "account_sid", lambda _: sid)
    cmd = []
    monkeypatch.setattr(handoff.subprocess, "Popen",
                        lambda argv, **kwargs: cmd.extend(argv) or SimpleNamespace(poll=lambda: 0))
    request = handoff.Handoff("target", sid)
    try:
        assert request.poll() == "loading"
        nonce = cmd[-1].rsplit(" ", 1)[-1]
        handoff.signal_ready(nonce)
        assert request.poll() == "ready"
    finally:
        request.close()
