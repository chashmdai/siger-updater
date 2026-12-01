import sys

import pytest


@pytest.fixture(autouse=True)
def release_qt_widgets():
    """Destruye las ventanas de cada prueba dentro de Qt.

    Sin esto, el gc final de pytest recolecta ventanas y diálogos huérfanos en un orden arbitrario respecto de sus
    objetos C++ y el proceso termina con 0xC0000374 después de aprobar todas las pruebas.
    """
    yield
    if "PySide6.QtWidgets" not in sys.modules:
        return
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    application = QApplication.instance()
    if application is None:
        return
    for widget in application.topLevelWidgets():
        if hasattr(widget, "owner"):
            widget.owner = False  # El cierre de prueba no debe registrar eventos de sesión.
        widget.close()
        widget.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    application.processEvents()
