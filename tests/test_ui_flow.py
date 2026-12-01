import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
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


def test_block_before_stop_offers_a_new_inspection(monkeypatch, tmp_path):
    application = QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui, "facts_for_operator", lambda: (VALIDATION, "sid", "owner", True))
    monkeypatch.setattr(ui, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "verify_installation", lambda _: "hash")
    window = ui.Window(preview=True)
    window.identity_ok = True
    launched = []
    monkeypatch.setattr(window, "spawn_worker", lambda *args: launched.append(args))
    for status, stage, offered in (("BLOQUEADA_PREVIA", "verificar", True), ("BLOQUEADA_PREVIA", "detener", False),
                                   ("BLOQUEADA_TRAS_LIMITE", "actualizar", False)):
        window.source = None
        window.job = {"id": "1" * 32, "status": status, "stage": stage, "reference": "PENDIENTE", "context": {}}
        window.render()
        assert window.drop.pick.isEnabled() is offered and window.heading.text() == "Ejecución bloqueada"
        assert window.primary.text() == ("Inspeccionar paquete e instancia" if offered else "Continuación bloqueada")
        assert not window.primary.isEnabled()
        window.source = tmp_path / "SIGER-20261201-091441.zip"
        window.render()
        assert window.primary.isEnabled() is offered
    window.job["status"], window.job["stage"] = "BLOQUEADA_PREVIA", "verificar"
    window.render()
    window.advance()
    assert launched == [("preparar", [])]
    monkeypatch.setattr(window, "owner", False)
    window.close()
    assert application is not None


def test_unregistered_release_offers_administrative_registration(monkeypatch, tmp_path):
    from siger_updater.contracts import A07
    from test_catalog import synthetic_release
    application = QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui, "facts_for_operator", lambda: (VALIDATION, "sid", "owner", True))
    monkeypatch.setattr(ui, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "verify_installation", lambda _: "hash")
    monkeypatch.setattr(ui, "trusted", lambda: ((A07,), None))
    window = ui.Window(preview=True)
    window.identity_ok = True
    path, _ = synthetic_release(tmp_path)
    window.select(path)
    assert window.source is None and window.drop.enroll.isVisibleTo(window) and window.drop.enroll.isEnabled()
    assert "catálogo protegido" in window.observation and not window.primary.isEnabled()
    launched = []
    monkeypatch.setattr(ui, "launch_elevated", lambda arguments, directory: launched.append(arguments) or 77)
    window.request_enrollment()
    window.request_enrollment()
    assert launched == [["--registrar-entrega", str(path)]] and window.enrollment == 77
    monkeypatch.setattr(ui, "process_result", lambda handle: 1)
    window.poll_enrollment()
    assert window.enrollment is None and "no se completó" in window.observation
    other = tmp_path / "otro.zip"
    other.write_bytes(b"x")
    window.select(other)
    assert not window.drop.enroll.isVisibleTo(window) and "no corresponde a una entrega" in window.observation
    monkeypatch.setattr(window, "owner", False)
    window.close()
    assert application is not None


def test_stop_confirmation_names_the_environment_and_versions():
    from siger_updater.contracts import A07, PRODUCTION
    application = QApplication.instance() or QApplication([])
    dialog = ui.Confirm(None, "detener", "PENDIENTE", "", release=A07, source="0.8.1", profile=PRODUCTION)
    texts = [item.text() for item in dialog.findChildren(ui.QLabel)]
    assert "Producción · DDN-SIGER" in texts and "0.8.1 → 0.9.1" in texts
    assert dialog.reference.text().startswith("PRD-")
    migrate = ui.Confirm(None, "actualizar", "PRD-1", "esquema", release=A07, source="0.8.1", profile=PRODUCTION)
    assert any("esquema 26 con el JAR de 0.9.1" in text for text in (item.text() for item in migrate.findChildren(ui.QLabel)))
    assert application is not None


@pytest.mark.parametrize("extra", [["--worker", "preparar"], ["--request", "a" * 32], ["--comprobar-interfaz"]])
def test_enrollment_mode_rejects_other_arguments(monkeypatch, extra):
    import launcher
    import sys
    monkeypatch.setattr(sys, "argv", ["SIGER Updater", "--registrar-entrega", r"D:\x\SIGER-20270115-120000.zip", *extra])
    monkeypatch.setattr(ui, "enroll", lambda path: pytest.fail("Se aceptó una combinación prohibida."))
    with pytest.raises(SystemExit) as stop:
        launcher.main()
    assert stop.value.code == 2


def _completed_window(monkeypatch, tmp_path, profile=VALIDATION):
    from siger_updater.contracts import A07
    monkeypatch.setattr(ui, "facts_for_operator", lambda: (profile, "sid", "owner", True))
    monkeypatch.setattr(ui, "installation_root", lambda: tmp_path)
    monkeypatch.setattr(ui, "verify_installation", lambda _: "hash")
    monkeypatch.setattr(ui, "trusted", lambda: ((A07,), None))
    window = ui.Window(preview=True)
    window.identity_ok = True
    window.job = {"id": "c" * 32, "status": "COMPLETA", "stage": "arrancar", "reference": "VAL-1",
                  "context": {"zipHash": A07.zip_hash, "window": {"reference": "VAL-1"},
                              "original": {"mode": "Proceso", "manifestVersion": "0.8.1", "manifestSchema": 24},
                              "final": {"health": "UP", "dbSchema": 26, "journal": "COMPLETE"}}}
    window.events = [{"timestamp": "2026-12-01T20:43:00Z", "kind": "CONFORME", "detail": "Postcondiciones verificadas."}]
    window.render()
    return window


def test_completed_run_offers_a_new_update_without_touching_the_journal(monkeypatch, tmp_path):
    # Regresión 1.0.5: tras una ejecución COMPLETA la interfaz quedaba sin ninguna acción visible.
    from siger_updater.contracts import A07
    application = QApplication.instance() or QApplication([])
    window = _completed_window(monkeypatch, tmp_path)
    launched = []
    monkeypatch.setattr(window, "spawn_worker", lambda *args: launched.append(args))
    assert window.heading.text() == "Actualización verificada" and not window.drop.isVisibleTo(window)
    assert window.primary.isVisibleTo(window) and window.primary.isEnabled()
    assert window.primary.text() == "Nueva actualización"
    previous = dict(window.job)
    window.advance()
    assert launched == [] and window.job == previous and window.renewed == "c" * 32
    assert window.heading.text() == "Preparar actualización" and window.drop.isVisibleTo(window)
    assert window.drop.pick.isEnabled() and window.v_inst.text() == "Por verificar"
    assert window.primary.text() == "Inspeccionar paquete e instancia" and not window.primary.isEnabled()
    assert not window.evidence.isEnabled() and "se conservan" in window.observation
    assert "se conservan" in window.checkline.text() and "Bloqueada" not in window.checkline.text()
    window.source, window.release = tmp_path / A07.zip_name, A07
    window.render()
    assert window.primary.isEnabled() and window.v_next.text() == "0.9.1"
    window.advance()
    assert launched == [("preparar", [])]
    window.job = {"id": "d" * 32, "status": "INSPECCIONADA", "stage": "preparar", "reference": "PENDIENTE",
                  "context": {"release": __import__("dataclasses").asdict(A07), "aclReview": {"entries": []}}}
    window.render()
    assert not window.renewing() and window.primary.text() == "Verificar precondiciones"
    monkeypatch.setattr(window, "owner", False)
    window.close()
    assert application is not None


@pytest.mark.parametrize("profile_name, expected", [("VALIDATION", "Instancia de validación"),
                                                    ("PRODUCTION", "Instancia de producción")])
def test_footer_names_the_environment_instead_of_a_production_block(monkeypatch, tmp_path, profile_name, expected):
    # Regresión 1.0.5: «Producción bloqueada» seguía visible aunque el binario opera ambos perfiles.
    from siger_updater import contracts
    application = QApplication.instance() or QApplication([])
    window = _completed_window(monkeypatch, tmp_path, getattr(contracts, profile_name))
    texts = [item.text() for item in window.findChildren(ui.QLabel)]
    assert expected in texts and "Producción bloqueada" not in texts
    monkeypatch.setattr(window, "owner", False)
    window.close()
    assert application is not None
