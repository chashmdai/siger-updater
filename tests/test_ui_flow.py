import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QCheckBox, QPushButton

from siger_updater.contracts import VALIDATION
from siger_updater import ui


def click_text(widget, label):
    return next(item for item in widget.findChildren(QPushButton) if item.text() == label)


def test_auth_window_handles_cancel_retry_and_success(monkeypatch, tmp_path):
    application = QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "verify_installation", lambda _: "hash")
    monkeypatch.setattr(ui, "load_snapshot", lambda _: __import__("pytest").fail("La ventana de acceso leyó el diario."))
    attempts = []

    class Trial:
        def __init__(self, account, sid):
            self.result = "prompt"
            self.closed = False
            attempts.append(self)

        def poll(self):
            return self.result

        def close(self):
            self.closed = True

    monkeypatch.setattr(ui, "Handoff", Trial)
    window = ui.AuthWindow(VALIDATION, "sid")
    window.show()
    assert window.primary.isEnabled() and window.primary.text() == "Abrir como cuenta propietaria"
    window.start_auth()
    window.start_auth()
    assert len(attempts) == 1 and not window.primary.isEnabled()
    attempts[0].result = "failed"
    window.poll_auth()
    assert window.primary.isEnabled() and attempts[0].closed and window.isVisible()
    window.start_auth()
    attempts[1].result = "loading"
    window.poll_auth()
    assert window.isVisible()
    attempts[1].result = "ready"
    window.poll_auth()
    assert not window.isVisible() and attempts[1].closed
    assert application is not None


def test_acl_and_stop_each_require_an_explicit_checkbox():
    application = QApplication.instance() or QApplication([])
    findings = {"entries": [{"scope": "MySQL", "identity": "Usuarios", "sid": "S-1-5-11",
                             "mask": "0x1301BF", "inherited": True, "count": 1, "firstPath": "D:\\opt"}]}
    acl = ui.AclDialog(None, findings, can_accept=True)
    authorize = ui.Confirm(None, "detener", "PENDIENTE", "")
    for dialog, text in ((acl, "Aceptar observaciones"), (authorize, "Autorizar parada")):
        button = click_text(dialog, text)
        assert not button.isEnabled()
        dialog.findChild(QCheckBox).setChecked(True)
        assert button.isEnabled()
        click_text(dialog, "Volver").click()
        assert not dialog.result()
    assert authorize.window_args()[-1].endswith("Z")
    assert application is not None


def test_stop_preview_can_be_closed_without_invoking_supervisor(monkeypatch, tmp_path):
    application = QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui, "facts_for_operator", lambda: (VALIDATION, "sid", "owner", True))
    monkeypatch.setattr(ui, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "verify_installation", lambda _: "hash")
    window = ui.Window(preview=True)
    window.identity_ok = True
    window.job = {"id": "1" * 32, "status": "PREPARADA", "stage": "verificar", "reference": "PENDIENTE",
                  "context": {"aclReview": {"entries": []}}}
    monkeypatch.setattr(ui.Confirm, "exec", lambda self: 0)
    launched = []
    monkeypatch.setattr(window, "spawn_worker", lambda *args: launched.append(args))
    window.advance()
    assert window.primary.text() == "Autorizar parada" and launched == []
    monkeypatch.setattr(window, "owner", False)
    window.close()
    assert application is not None


def test_owner_automatic_identity_cannot_start_twice(monkeypatch, tmp_path):
    application = QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui, "facts_for_operator", lambda: (VALIDATION, "sid", "owner", True))
    monkeypatch.setattr(ui, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "verify_installation", lambda _: "hash")
    window = ui.Window(preview=True)
    launched = []
    monkeypatch.setattr(ui.subprocess, "Popen", lambda command, **kwargs: launched.append(command))
    window.start_identity()
    window.start_identity()
    window.advance()
    assert len(launched) == 1 and launched[0][2] == "identidad"
    monkeypatch.setattr(window, "owner", False)
    window.close()
    assert application is not None
