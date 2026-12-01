"""Consola institucional de actualización."""

from ctypes.wintypes import MSG
from pathlib import Path
import subprocess
import sys
import uuid

from PySide6.QtCore import QDateTime, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QIcon, QPixmap, QPainter, QColor, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDateTimeEdit, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMainWindow, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)
import win32ts

from . import VERSION
from .contracts import Blocked, SOURCE_SCHEMA, SOURCE_VERSION, TARGET_SCHEMA, TARGET_VERSION, ZIP_HASH, ZIP_NAME
from .files import read_json, trusted_zip
from .handoff import Handoff, signal_ready
from .journal import FLOW, Journal
from .operations import (
    CRITICAL, DATABASE, WORKSPACE, export_evidence, facts_for_operator,
    latest_notice, load_snapshot, observed_worker, require_owner_session, root_access,
)
from .runtime import installation_root, verify_installation

STAGES = [
    ("preparar", "Paquete y precondiciones"),
    ("detener", "Detener SIGER"),
    ("respaldar", "Generar respaldo"),
    ("ensayar", "Ensayar restauración"),
    ("actualizar", "Migrar y promover"),
    ("arrancar", "Arrancar y verificar"),
]
ACTIONS = {
    "preparar": ("Inspeccionar paquete e instancia", "Se verifican el paquete, las rutas, el descriptor y las ACL de la instancia."),
    "verificar": ("Verificar precondiciones", "Se acreditarán la versión activa, el esquema, la salud, el motor propio y el espacio disponible."),
    "detener": ("Autorizar parada", "SIGER dejará de atender sesiones. El motor MySQL propio seguirá disponible."),
    "respaldar": ("Generar respaldo", "Se creará una copia privada de SQL, originales y configuración."),
    "ensayar": ("Ensayar restauración", "El respaldo se restaurará en un esquema nuevo del MySQL propio."),
    "actualizar": ("Autorizar actualización", "Se aplicarán V25 y V26 con el JAR de 0.9.1. El arranque requiere otra autorización."),
    "arrancar": ("Autorizar arranque", "El script oficial acreditará salud HTTPS, versión 0.9.1 y esquema 26."),
}
STYLE = """
QMainWindow, QWidget#canvas, QDialog { background: #f4f8fa; color: #142c3a; }
QWidget { color: #142c3a; font-family: "Segoe UI"; font-size: 13px; }
QFrame#masthead { background: #142c3a; }
QFrame#masthead QLabel { color: #ffffff; }
QLabel#product { font-size: 23px; font-weight: 660; }
QFrame#masthead QLabel#subtle { color: #b7d3dd; font-size: 12px; }
QLabel#context { font-size: 14px; font-weight: 650; }
QFrame#sidenav { background: #e9f1f5; border: 1px solid #d8e6eb; border-radius: 10px; }
QFrame#sheet, QFrame#work { background: #ffffff; border: 1px solid #d8e6eb; border-radius: 10px; }
QFrame#divider { background: #d7e5eb; min-height: 1px; max-height: 1px; }
QLabel#h1 { font-size: 28px; font-weight: 680; }
QLabel#h2 { font-size: 16px; font-weight: 650; }
QLabel#muted { color: #496371; }
QLabel#meta { color: #45616f; font-weight: 630; }
QLabel#version { font-size: 31px; font-weight: 700; color: #142c3a; }
QLabel#candidate { font-size: 31px; font-weight: 700; color: #146a8b; }
QLabel#health { color: #1c6551; font-weight: 600; }
QLabel#alert { color: #8f3d24; font-weight: 600; }
QFrame#step { border-radius: 7px; }
QFrame#step[active="true"] { background: #d4e8ef; }
QLabel#stepText[active="true"] { color: #134e67; font-weight: 650; }
QLabel#stepIndex { background: #f8fbfc; color: #47626f; border: 1px solid #c4d6de;
                   border-radius: 12px; font-weight: 640; }
QLabel#stepIndex[active="true"] { background: #146a8b; color: white; border-color: #146a8b; }
QLabel#stepIndex[done="true"] { background: #dceee6; color: #1c6551; border-color: #aed7c5; }
QFrame#drop { background: #f4fafc; border: 1px dashed #6e9db0; border-radius: 8px; }
QFrame#drop[hovering="true"] { background: #e0f2fa; border: 2px solid #146a8b; }
QPushButton { border: 1px solid #b8ccd5; background: #ffffff; border-radius: 6px;
              padding: 7px 13px; font-weight: 620; min-height: 19px; }
QPushButton:hover { background: #ecf6fa; border-color: #5d96ae; }
QPushButton:pressed { background: #d9edf3; }
QPushButton:disabled { background: #edf2f4; color: #5d7180; border-color: #d1dde3; }
QPushButton#primary { background: #146a8b; color: #ffffff; border-color: #146a8b; }
QPushButton#primary:hover { background: #105a77; }
QPushButton#primary:pressed { background: #0c455c; }
QPushButton#primary:disabled { background: #dce8ee; color: #42606f; border-color: #dce8ee; }
QPushButton:focus, QCheckBox:focus { border: 2px solid #0e5674; }
QLineEdit, QDateTimeEdit { background: white; border: 1px solid #b8ccd5; border-radius: 5px; padding: 5px; }
QLineEdit:focus, QDateTimeEdit:focus { border: 2px solid #0e5674; }
QPlainTextEdit#terminal { background: #162e3c; color: #e0eff4; border: 0; border-radius: 7px;
                         padding: 10px; selection-background-color: #387592; }
QPlainTextEdit#terminal:focus { border: 2px solid #408faf; }
QProgressBar { background: #d7e5eb; border: 0; border-radius: 3px; min-height: 6px; max-height: 6px; }
QProgressBar::chunk { background: #146a8b; border-radius: 3px; }
"""


def label(text="", role="", *, wrap=False, parent=None):
    widget = QLabel(text, parent)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    return widget


def button(text, action, role=""):
    widget = QPushButton(text)
    widget.setObjectName(role)
    widget.clicked.connect(action)
    return widget


def flat(name):
    widget = QFrame()
    widget.setObjectName(name)
    return widget


def icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    artist = QPainter(pixmap)
    artist.setRenderHint(QPainter.RenderHint.Antialiasing)
    artist.setPen(Qt.PenStyle.NoPen)
    artist.setBrush(QColor("#146a8b"))
    artist.drawRoundedRect(2, 2, 60, 60, 12, 12)
    artist.setBrush(Qt.BrushStyle.NoBrush)
    stroke = QPen(QColor("#ffffff"), 4)
    stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
    stroke.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    artist.setPen(stroke)
    artist.drawLine(32, 15, 32, 39)
    artist.drawLine(22, 29, 32, 39)
    artist.drawLine(42, 29, 32, 39)
    artist.drawLine(18, 47, 46, 47)
    artist.end()
    return QIcon(pixmap)


class DropArea(QFrame):
    files = Signal(object)

    def __init__(self):
        super().__init__()
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.setAccessibleName("Seleccionar paquete ZIP")
        box = QHBoxLayout(self)
        box.setContentsMargins(16, 11, 16, 11)
        text = QVBoxLayout()
        text.setSpacing(3)
        self.title = label("Arrastra el ZIP oficial o selecciónalo", "meta", wrap=True)
        self.detail = label(ZIP_NAME, "muted", wrap=True)
        text.addWidget(self.title)
        text.addWidget(self.detail)
        box.addLayout(text, 1)
        self.pick = button("Seleccionar ZIP…", self.choose)
        box.addWidget(self.pick)

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Seleccionar paquete de SIGER", "D:\\", "Paquetes ZIP (*.zip)")
        if path:
            self.files.emit(Path(path))

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if self.pick.isEnabled() and len(urls) == 1 and urls[0].isLocalFile() and urls[0].fileName().lower().endswith(".zip"):
            self._hover(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self._hover(False)
        event.accept()

    def dropEvent(self, event):
        self._hover(False)
        urls = event.mimeData().urls()
        if self.pick.isEnabled() and len(urls) == 1 and urls[0].isLocalFile():
            self.files.emit(Path(urls[0].toLocalFile()))
            event.acceptProposedAction()

    def _hover(self, value):
        self.setProperty("hovering", value)
        self.style().unpolish(self)
        self.style().polish(self)


class Confirm(QDialog):
    def __init__(self, parent, stage, reference, restore):
        super().__init__(parent)
        self.setWindowTitle(ACTIONS[stage][0])
        self.setFixedWidth(510)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(13)
        box.addWidget(label(ACTIONS[stage][0], "h2"))
        box.addWidget(label(ACTIONS[stage][1], wrap=True))
        box.addWidget(label("Validación · DDN-TEST-SIGER\nSIGER 0.8.1 a 0.9.1", "muted", wrap=True))
        if stage == "detener":
            self.reference = QLineEdit(QDateTime.currentDateTime().toString("'VAL-'yyyyMMdd-HHmmss"))
            self.reference.setAccessibleName("Referencia de la ventana")
            self.deadline = QDateTimeEdit(QDateTime.currentDateTime().addSecs(7200))
            self.deadline.setDisplayFormat("dd/MM/yyyy HH:mm:ss")
            self.deadline.setCalendarPopup(True)
            self.deadline.setAccessibleName("Término de ventana en hora local")
            fields = QGridLayout()
            fields.addWidget(label("Referencia de la ventana"), 0, 0)
            fields.addWidget(self.reference, 0, 1)
            fields.addWidget(label("Término · hora local"), 1, 0)
            fields.addWidget(self.deadline, 1, 1)
            box.addLayout(fields)
        else:
            box.addWidget(label(f"Ventana {reference}", "muted"))
        if stage == "actualizar":
            box.addWidget(label(f"Ensayo acreditado en {restore}", "health", wrap=True))
        confirmations = {
            "detener": "Confirmo que la ventana está vigente y SIGER está sin usuarios.",
            "actualizar": "Confirmo la candidata y el respaldo ensayado de esta ejecución.",
            "arrancar": "Confirmo el arranque de la candidata ya migrada.",
        }
        check = QCheckBox(confirmations[stage])
        box.addWidget(check)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        cancel = button("Volver", self.reject)
        approve = button(ACTIONS[stage][0], self.accept, "primary")
        approve.setEnabled(False)
        approve.setAutoDefault(False)
        cancel.setDefault(True)
        check.toggled.connect(approve.setEnabled)
        bottom.addWidget(cancel)
        bottom.addWidget(approve)
        box.addLayout(bottom)

    def window_args(self):
        return ["--reference=" + self.reference.text().strip(), "--window-end",
                self.deadline.dateTime().toUTC().toString("yyyy-MM-dd'T'HH:mm:ss'Z'")]


class AclDialog(QDialog):
    def __init__(self, parent, review, *, can_accept):
        super().__init__(parent)
        self.resize(735, 520)
        self.setWindowTitle("Observaciones de ACL · Validación")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 17, 20, 17)
        layout.addWidget(label("Observaciones de permisos", "h2"))
        layout.addWidget(label(
            "Estas concesiones permiten que otras identidades intervengan archivos de la instancia o del motor. "
            "La aceptación queda vinculada a esta ejecución de validación.", "muted", wrap=True))
        contents = QPlainTextEdit()
        contents.setReadOnly(True)
        contents.setAccessibleName("Concesiones agrupadas de lectura o escritura")
        contents.setPlainText("\n\n".join(
            f"{row['scope']} · {row['identity']}\n{row['sid']} · {row['mask']} · "
            f"{'Heredado' if row['inherited'] else 'Directo'} · {row['count']} rutas comprobadas\n{row['firstPath']}"
            for row in review["entries"]))
        layout.addWidget(contents, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        cancel = button("Volver", self.reject)
        cancel.setDefault(True)
        bottom.addWidget(cancel)
        if can_accept:
            check = QCheckBox("Acepto estas observaciones para esta ejecución de validación.")
            layout.addWidget(check)
            approve = button("Aceptar observaciones", self.accept, "primary")
            approve.setAutoDefault(False)
            approve.setEnabled(False)
            check.toggled.connect(approve.setEnabled)
            bottom.addWidget(approve)
        layout.addLayout(bottom)


class AuthWindow(QMainWindow):
    def __init__(self, profile, sid):
        super().__init__()
        self.profile = profile
        self.sid = sid
        self.attempt = None
        self.setWindowTitle("SIGER Updater · Identificación")
        self.setWindowIcon(icon())
        self.setFixedWidth(450)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(12)
        layout.addWidget(label("SIGER Updater", "h1"))
        layout.addWidget(label(f"{profile.label} · {profile.host}" if profile else "Equipo no reconocido", "meta"))
        self.message = label("Windows abrirá la sesión de la cuenta propietaria.", "muted", wrap=True)
        layout.addWidget(self.message)
        self.primary = button("Abrir como cuenta propietaria", self.start_auth, "primary")
        layout.addWidget(self.primary)
        self.setCentralWidget(panel)
        self.timer = QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self.poll_auth)
        try:
            if not profile or not profile.enabled:
                raise Blocked("El entorno detectado está bloqueado.")
            verify_installation(installation_root())
        except Exception as error:
            self.primary.setEnabled(False)
            self.message.setText(str(error) if isinstance(error, Blocked) else "Revisa la instalación protegida.")

    def start_auth(self):
        if self.attempt is not None or not self.primary.isEnabled():
            return
        try:
            self.attempt = Handoff(self.profile.account, self.sid)
            self.primary.setEnabled(False)
            self.message.setText("Completa el inicio de sesión en la consola de Windows.")
            self.timer.start()
        except Exception:
            self.message.setText("Windows no pudo abrir el inicio de sesión. Puedes volver a intentarlo.")

    def poll_auth(self):
        if not self.attempt:
            return
        state = self.attempt.poll()
        if state == "loading":
            self.message.setText("Abriendo SIGER Updater con la cuenta propietaria…")
        elif state == "ready":
            self.close()
        elif state == "failed":
            self._close_attempt()
            self.primary.setEnabled(True)
            self.message.setText("El inicio de sesión se canceló o no se completó. Puedes volver a intentarlo.")

    def _close_attempt(self):
        self.timer.stop()
        if self.attempt is not None:
            self.attempt.close()
            self.attempt = None

    def closeEvent(self, event):
        self._close_attempt()
        super().closeEvent(event)


class Window(QMainWindow):
    def __init__(self, *, preview=False):
        super().__init__()
        self.preview = preview
        self.job, self.events, self.source, self.request, self.child = None, [], None, None, None
        self.ready, self.distr = False, ""
        self.identity_ok, self.identity_notice, self.request_stage = False, "", None
        self.auth_notice = ""
        self.observation = ""
        self.reconciled = set()
        self.profile, self.sid, self.account, self.owner = facts_for_operator()
        self.setWindowTitle("SIGER Updater")
        self.setWindowIcon(icon())
        self.setObjectName("window")
        self.setMinimumSize(850, 640)
        self.resize(1080, 795)
        self._layout()
        self._refresh_gate()
        if not preview:
            try:
                win32ts.WTSRegisterSessionNotification(int(self.winId()), win32ts.NOTIFY_FOR_THIS_SESSION)
            except Exception:
                pass
            self.timer = QTimer(self)
            self.timer.setInterval(1200)
            self.timer.timeout.connect(self.poll)
            self.timer.start()
            QTimer.singleShot(0, self.poll)

    def start_identity(self):
        if self.ready and self.owner and not self.request and not self.identity_ok:
            try:
                self.spawn_worker("identidad")
            except (OSError, Blocked):
                self.observation = "Windows no inició la comprobación DPAPI. Puedes volver a intentarlo."
                self.render()

    def _layout(self):
        base = QWidget()
        base.setObjectName("canvas")
        self.setCentralWidget(base)
        page = QVBoxLayout(base)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        masthead = flat("masthead")
        masthead.setFixedHeight(78)
        mast = QHBoxLayout(masthead)
        mast.setContentsMargins(24, 12, 24, 12)
        brand = label()
        brand.setPixmap(icon().pixmap(38, 38))
        brand.setAccessibleName("SIGER")
        mast.addWidget(brand)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("SIGER Updater", "product"))
        names.addWidget(label("Defensoría de la Niñez", "subtle"))
        mast.addLayout(names)
        mast.addStretch(1)
        context = QVBoxLayout()
        context.setSpacing(2)
        env = self.profile.label if self.profile else "Equipo no reconocido"
        host = self.profile.host if self.profile else "Modo consulta"
        self.context = label(f"{env}  /  {host}", "context")
        self.context.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.user = label(self.account, "subtle")
        self.user.setAlignment(Qt.AlignmentFlag.AlignRight)
        context.addWidget(self.context)
        context.addWidget(self.user)
        mast.addLayout(context)
        page.addWidget(masthead)

        workspace = QWidget()
        columns = QHBoxLayout(workspace)
        columns.setContentsMargins(24, 21, 24, 15)
        columns.setSpacing(17)
        self.sidebar = flat("sidenav")
        self.sidebar.setFixedWidth(242)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(13, 15, 13, 14)
        side.setSpacing(5)
        side.addWidget(label("Secuencia de actualización", "h2"))
        self.progress = QProgressBar()
        self.progress.setRange(0, len(STAGES))
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Etapas completadas")
        side.addWidget(self.progress)
        side.addSpacing(10)
        self.steps = []
        for index, (_, title) in enumerate(STAGES):
            row = flat("step")
            row.setFixedHeight(39)
            area = QHBoxLayout(row)
            area.setContentsMargins(8, 3, 3, 3)
            area.setSpacing(8)
            marker = label(str(index + 1), "stepIndex")
            marker.setFixedSize(24, 24)
            marker.setAlignment(Qt.AlignmentFlag.AlignCenter)
            title_widget = label(title, "stepText")
            area.addWidget(marker)
            area.addWidget(title_widget, 1)
            side.addWidget(row)
            self.steps.append((row, marker, title_widget))
        side.addStretch(1)
        side.addWidget(label("Producción bloqueada", "alert", wrap=True))
        columns.addWidget(self.sidebar)

        sheet = flat("sheet")
        main = QVBoxLayout(sheet)
        main.setContentsMargins(23, 16, 23, 16)
        main.setSpacing(10)
        self.heading = label("Preparar actualización", "h1")
        main.addWidget(self.heading)
        self.subheading = label("Comprueba el paquete oficial y acredita la instancia de validación.", "muted", wrap=True)
        main.addWidget(self.subheading)
        main.addWidget(flat("divider"))
        versions = QGridLayout()
        versions.setSpacing(4)
        versions.setColumnStretch(0, 1)
        versions.setColumnStretch(1, 1)
        self.v_inst, self.s_inst = label("Por verificar", "version"), label("Instancia activa", "muted")
        self.v_next, self.s_next = label("0.9.1", "candidate"), label("Esquema 26 · Entrega A07", "muted")
        for column, items in enumerate(((label("Instalada", "meta"), self.v_inst, self.s_inst),
                                        (label("Candidata", "meta"), self.v_next, self.s_next))):
            for row, widget in enumerate(items):
                versions.addWidget(widget, row, column)
        main.addLayout(versions)
        main.addWidget(flat("divider"))
        self.drop = DropArea()
        self.drop.files.connect(self.select)
        main.addWidget(self.drop)

        self.checkline = label("", "muted", wrap=True)
        main.addWidget(self.checkline)
        self.operational_facts = label("", "meta", wrap=True)
        self.operational_facts.hide()
        main.addWidget(self.operational_facts)
        main.addStretch(1)
        actions = QHBoxLayout()
        actions.setSpacing(7)
        self.evidence = button("Generar bitácora", self.save_evidence)
        self.primary = button("Inspeccionar paquete e instancia", self.advance, "primary")
        self.acl = button("Revisar ACL", self.review_acl)
        self.acl.hide()
        actions.addWidget(self.evidence)
        actions.addWidget(self.acl)
        actions.addStretch(1)
        actions.addWidget(self.primary)
        main.addLayout(actions)
        columns.addWidget(sheet, 1)
        page.addWidget(workspace, 2)

        console_wrap = QWidget()
        console = QVBoxLayout(console_wrap)
        console.setContentsMargins(24, 0, 24, 10)
        console.setSpacing(4)
        console_head = QHBoxLayout()
        console_head.addWidget(label("Consola de ejecución", "h2"), 1)
        self.expand = button("Ocultar consola", self.toggle)
        console_head.addWidget(self.expand)
        console.addLayout(console_head)
        self.terminal = QPlainTextEdit()
        self.terminal.setReadOnly(True)
        self.terminal.setObjectName("terminal")
        self.terminal.setAccessibleName("Mensajes y resultados de las etapas")
        self.terminal.setFont(QFont("Consolas", 10))
        self.terminal.setMinimumHeight(94)
        self.terminal.setMaximumHeight(160)
        self.terminal.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        console.addWidget(self.terminal)
        page.addWidget(console_wrap, 0)
        footer = QHBoxLayout()
        footer.setContentsMargins(24, 0, 24, 10)
        self.footer = label("Modo consulta", "muted")
        footer.addWidget(self.footer, 1)
        footer.addWidget(label(f"Versión del actualizador {VERSION}", "muted"))
        page.addLayout(footer)

    def _refresh_gate(self):
        try:
            if not self.profile or not self.profile.enabled:
                raise Blocked("El entorno detectado está bloqueado.")
            root = installation_root()
            if not self.distr:
                self.distr = verify_installation(root)
            self.ready = True
            self.auth_notice = ""
        except Exception as error:
            self.ready = False
            self.auth_notice = str(error) if isinstance(error, Blocked) else "La distribución o su autorización requieren revisión."
        self.render()

    def select(self, path):
        try:
            self.source = trusted_zip(path)
            self.drop.title.setText("Paquete oficial verificado")
            self.drop.detail.setText(f"{ZIP_NAME} · Huella A07 conforme")
            self.drop.setToolTip(f"SHA-256 {ZIP_HASH}")
            self.observation = "La huella del archivo seleccionado coincide con el registro A07."
        except Exception as error:
            self.source = None
            self.drop.title.setText("Selecciona el paquete oficial")
            self.drop.detail.setText(ZIP_NAME)
            self.observation = str(error) if isinstance(error, Blocked) else "Windows no permitió abrir el ZIP seleccionado."
        self.render()

    def current_stage(self):
        status = self.job["status"] if self.job else "NUEVA"
        if status == "COMPLETA":
            return None
        return next((stage for stage, values in FLOW.items() if values[0] == status), None)

    def render(self):
        stage = self.current_stage()
        status = self.job["status"] if self.job else "NUEVA"
        current = FLOW[stage][2] if stage else -1
        if self.job and self.job["stage"] and (status == "EN_CURSO" or status.startswith(("BLOQUEADA", "INTERRUMPIDA"))):
            current = FLOW[self.job["stage"]][2]
        complete = status == "COMPLETA"
        self.progress.setValue(len(STAGES) if complete else max(0, current))
        for index, widgets in enumerate(self.steps):
            for widget in widgets:
                widget.setProperty("active", current == index)
                widget.setProperty("done", complete or 0 <= index < current)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
        self.heading.setText("Actualización verificada" if complete else
                             "Ejecución bloqueada" if status.startswith(("BLOQUEADA", "INTERRUMPIDA")) else
                             "Revisar precondiciones" if stage == "verificar" else
                             STAGES[current][1] if current > 0 else "Preparar actualización")
        self.subheading.setText(
            "HTTPS local acreditado · SIGER 0.9.1 · Esquema 26 · Diario oficial COMPLETE" if complete else
            "La evidencia de esta ejecución se conserva para diagnóstico." if status.startswith(("BLOQUEADA", "INTERRUMPIDA")) else
            ACTIONS["verificar"][1] if stage == "verificar" else
            ACTIONS[STAGES[current][0]][1] if current > 0 else
            "Comprueba el paquete oficial y acredita la instancia de validación."
        )
        context = self.job["context"] if self.job else {}
        review = context.get("aclReview", {})
        observations = bool(review.get("entries"))
        acl_pending = observations and context.get("aclAccepted") != review["fingerprint"]
        self.acl.setVisible(observations)
        self.acl.setEnabled(not self.request)
        self.acl.setText("Revisar ACL" if acl_pending else "Ver ACL aceptadas")
        original = context.get("original")
        promoted = context.get("promoted")
        if original:
            self.v_inst.setText(TARGET_VERSION if promoted else SOURCE_VERSION)
            self.s_inst.setText(f"Esquema {TARGET_SCHEMA if promoted else SOURCE_SCHEMA} · {original['mode']}")
        if original and original.get("mysqlVersion"):
            pieces = [f"MySQL propio {original['mysqlVersion']}"]
            if promoted:
                pieces.append(f"Diario SIGER {context.get('final', promoted)['journal']}")
            elif context.get("restoreSchema"):
                pieces.append(f"Ensayo {context['restoreSchema']}")
            self.operational_facts.setText("   ·   ".join(pieces))
            self.operational_facts.show()
        if self.job:
            self.drop.title.setText("Paquete vinculado a la ejecución")
            details = f"{ZIP_NAME} · SHA-256 verificado"
            if context.get("restoreSchema"):
                details = f"Ensayo conforme · {context['documentsVerified']} documentos verificados"
            self.drop.detail.setText(details)
        self.drop.pick.setEnabled(not self.job and self.request is None)
        self.evidence.setEnabled(bool(self.job) and self.owner and not self.preview)
        message = self.observation
        if not self.ready:
            message = " ".join(part for part in (self.auth_notice, message) if part)
        if self.ready and not self.owner and not message:
            message = "Windows debe abrir el actualizador con la cuenta propietaria."
        if status.endswith("TRAS_LIMITE"):
            message = "Update.ps1 pudo intervenir el esquema. Conserva el diario oficial y consulta el manual."
        elif status.endswith("PREVIA"):
            message = "El actualizador no alcanzó el límite de Update.ps1. Verifica el estado antes de cualquier acción manual."
        elif self.ready and self.owner and not message:
            message = self.identity_notice or "La sesión del propietario requiere comprobar DPAPI."
        if acl_pending and stage == "verificar" and not self.request:
            message = "Revisa y acepta las observaciones de ACL para continuar en validación."
        self.checkline.setText(message)
        if self.ready and not self.identity_ok:
            self.primary.setText("Comprobar DPAPI")
        elif acl_pending and stage == "verificar":
            self.primary.setText("Revisar observaciones de ACL")
        else:
            self.primary.setText(ACTIONS[stage][0] if stage else "Ejecución finalizada" if complete else "Continuación bloqueada")
        self.primary.setEnabled(
            self.ready and self.owner and not self.request and (
                not self.identity_ok or bool(stage and (stage != "preparar" or self.source)))
        )
        window = context.get("window")
        self.footer.setText(f"Ventana {window['reference']}" if window else
                            "Validación · Sin autorización de parada" if self.ready else
                            "Modo consulta · Ejecución deshabilitada")
        if self.job:
            output = [
                f"{line['timestamp'][11:19]} UTC   {line['kind']}   {line['detail']}" for line in self.events
            ]
            if status == "EN_CURSO" and self.observation:
                output.append(self.observation)
        else:
            output = ["La consola mostrará los resultados verificados de cada etapa."]
            if self.identity_notice:
                output.append(self.identity_notice)
        text = "\n".join(output)
        if text != self.terminal.toPlainText():
            bar = self.terminal.verticalScrollBar()
            follow = bar.value() == bar.maximum()
            self.terminal.setPlainText(text)
            if follow:
                bar.setValue(bar.maximum())

    def advance(self):
        self._refresh_gate()
        if not self.ready or not self.owner or self.request:
            return
        if not self.identity_ok:
            self.start_identity()
            return
        stage = self.current_stage()
        if not stage:
            return
        context = self.job["context"] if self.job else {}
        review = context.get("aclReview", {})
        if stage == "verificar" and review.get("entries") and context.get("aclAccepted") != review["fingerprint"]:
            self.review_acl()
            return
        extra = []
        if stage in CRITICAL:
            confirm = Confirm(self, stage, self.job["reference"], context.get("restoreSchema", ""))
            if not confirm.exec():
                return
            if stage == "detener":
                extra = confirm.window_args()
        try:
            self.spawn_worker(stage, extra)
        except Exception:
            self.observation = "Windows no inició el supervisor. Revisa la instalación protegida."
            self.render()

    def review_acl(self):
        context = self.job["context"]
        review = context["aclReview"]
        allowed = self.job["status"] == "INSPECCIONADA" and not context.get("aclAccepted") and self.identity_ok
        dialog = AclDialog(self, review, can_accept=allowed)
        if dialog.exec() and allowed:
            self.spawn_worker("aceptar-acl", ["--acl-confirm", review["fingerprint"]])

    def spawn_worker(self, stage, extra=()):
        if self.request is not None:
            return
        request = uuid.uuid4().hex
        command = [sys.executable, "--worker", stage, "--request", request]
        if stage == "preparar":
            command += ["--source", str(self.source)]
        elif self.job:
            command += ["--job", self.job["id"]]
            if stage in CRITICAL or stage == "aceptar-acl":
                command += ["--confirm", self.job["id"]]
        command.extend(extra)
        self.child = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=installation_root(), creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        self.request = request
        self.request_stage = stage
        self.observation = "Supervisor iniciado. Validando la solicitud."
        self.render()

    def poll(self):
        if not self.owner or not self.distr:
            return
        try:
            self.job, self.events = load_snapshot(self.sid)
            if self.request and self.child and self.child.poll() is not None:
                receipt = WORKSPACE / f"respuesta-{self.request}.json"
                self.request = None
                if receipt.exists():
                    result = read_json(receipt, limit=8192)
                    self.observation = result["aviso"]
                    if self.request_stage == "identidad":
                        self.identity_ok = result["codigo"] == 0 and result["aviso"].startswith("DPAPI acreditada")
                        self.identity_notice = self.observation
                else:
                    self.observation = "El supervisor terminó antes de dejar constancia. Se verificará el diario."
                self.request_stage = None
            if self.job and self.job["status"] == "EN_CURSO":
                self.observation = latest_notice(self.job, self.events)
                when = (self.job["id"], self.job["worker_time"])
                if self.identity_ok and not self.request and when not in self.reconciled and not observed_worker(self.job):
                    self.reconciled.add(when)
                    self.spawn_worker("reconciliar")
            self.render()
        except (OSError, Blocked):
            if self.request:
                self.observation = "El diario temporalmente no está disponible."
                self.render()
        except Exception:
            self.observation = "La lectura del diario requiere revisión."
            self.render()

    def save_evidence(self):
        try:
            name = f"Bitacora-{uuid.uuid4().hex[:8]}.json"
            path = WORKSPACE / self.job["id"] / name
            export_evidence(self.job, self.events, path)
            self.observation = f"Bitácora guardada en {path}"
        except Exception:
            self.observation = "El destino protegido de la bitácora requiere revisión."
        self.render()

    def toggle(self):
        visible = not self.terminal.isVisible()
        self.terminal.setVisible(visible)
        self.expand.setText("Ocultar consola" if visible else "Mostrar consola")

    def _observe_session(self, kind, detail):
        if self.owner and self.job and self.job["status"] != "COMPLETA":
            try:
                root = root_access(self.sid)
                Journal(root / DATABASE).record(
                    self.job["id"], self.job["stage"], kind, detail)
            except Exception:
                pass

    def nativeEvent(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = MSG.from_address(int(message))
            events = {
                3: ("RDP_CONECTADA", "Windows notificó la conexión RDP."),
                4: ("RDP_DESCONECTADA", "Windows notificó la desconexión RDP."),
                6: ("CIERRE_SESION_OBSERVADO", "Windows notificó el cierre de sesión."),
            }
            if msg.message == 0x02B1 and msg.wParam in events:
                self._observe_session(*events[msg.wParam])
            if msg.message == 0x0016 and msg.wParam:
                if msg.lParam & 0x80000000:
                    self._observe_session(*events[6])
                else:
                    self._observe_session("FIN_SESION_WINDOWS", "Windows notificó un fin de sesión del sistema.")
        return super().nativeEvent(event_type, message)

    def closeEvent(self, event):
        self._observe_session("VENTANA_CERRADA",
                              "La ventana se cerró. El supervisor y los scripts no recibieron una orden de cierre.")
        super().closeEvent(event)


def launch(*, smoke=False, handoff=None):
    app = QApplication(sys.argv[:1])
    app.setApplicationName("SIGER Updater")
    app.setOrganizationName("Defensoría de la Niñez")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    profile, sid, _, owner = facts_for_operator()
    if handoff is not None:
        if smoke:
            return 2
        try:
            require_owner_session()
            window = Window()
            if not window.ready:
                return 2
            window.show()
            signal_ready(handoff)
        except Exception:
            return 2
    else:
        window = Window(preview=smoke) if owner else AuthWindow(profile, sid)
        if smoke:
            return 0 if not window.grab().isNull() else 3
        window.show()
    if owner:
        QTimer.singleShot(0, window.start_identity)
    return app.exec()
