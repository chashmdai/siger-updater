"""Consola institucional de actualización."""

from ctypes.wintypes import MSG
from pathlib import Path
import subprocess
import sys
import uuid

from PySide6.QtCore import QDateTime, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QDateTimeEdit, QDialog, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QPlainTextEdit, QProgressBar,
    QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)
import win32ts

from . import VERSION
from .catalog import find, register, resolve, trusted
from .contracts import RELEASE_NAME, Blocked, require
from .files import inspect_release, read_json, trusted_zip
from .handoff import Handoff, signal_ready
from .journal import FLOW, Journal, restartable
from .operations import (
    CRITICAL, DATABASE, WORKSPACE, export_evidence, facts_for_operator,
    latest_notice, load_snapshot, observed_worker, require_owner_session, root_access,
)
from .runtime import host_profile, installation_root, launch_elevated, process_result, verify_installation
from .theme import DANGER, MUTED, OK, PRIMARY, THREAD, WARN, app_icon, configure, emblem, glyph, icon_for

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
    "actualizar": ("Autorizar actualización", "Se aplicarán las migraciones hasta el esquema {schema} con el JAR de {version}. El arranque requiere otra autorización."),
    "arrancar": ("Autorizar arranque", "El script oficial acreditará salud HTTPS, versión {version} y esquema {schema}."),
}
STEP_ICONS = ("FileArchive", "Square", "Database", "FolderCheck", "ArrowDownToLine", "Activity")
DROP_HINT = "Entrega oficial registrada en el catálogo protegido"
REFERENCE_PREFIX = {"VALIDACION": "VAL", "PRODUCCION": "PRD"}


def action_text(stage, release):
    return ACTIONS[stage][1].format(version=release.version if release else "—",
                                    schema=release.schema if release else "—")


def label(text="", role="", *, wrap=False, parent=None):
    widget = QLabel(text, parent)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    return widget


def button(text, action, role="", *, symbol=None):
    widget = QPushButton(text)
    widget.setObjectName(role)
    widget.clicked.connect(action)
    if symbol:
        widget.setIcon(icon_for(symbol, 17, "#ffffff" if role in {"primary", "critical"} else PRIMARY))
        widget.setIconSize(QSize(17, 17))
    return widget


def flat(name):
    widget = QFrame()
    widget.setObjectName(name)
    return widget


def icon():
    return app_icon()


def icon_label(name, size=20, color=PRIMARY):
    widget = label()
    widget.setPixmap(glyph(name, size, color))
    widget.setFixedSize(size, size)
    widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return widget


def tile(name, size=21):
    box = flat("glyphTile")
    box.setFixedSize(size + 16, size + 16)
    center = QHBoxLayout(box)
    center.setContentsMargins(0, 0, 0, 0)
    center.setAlignment(Qt.AlignmentFlag.AlignCenter)
    center.addWidget(icon_label(name, size))
    return box


def style_property(widget, key, value):
    if widget.property(key) != value:
        widget.setProperty(key, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def pill(text, tone=""):
    widget = label(text, "pill")
    style_property(widget, "tone", tone)
    return widget


def brand():
    block = QWidget()
    header = QHBoxLayout(block)
    header.setContentsMargins(0, 0, 0, 0)
    header.setSpacing(9)
    mark = label()
    mark.setPixmap(emblem(38))
    mark.setAccessibleName("Emblema de la Defensoría de la Niñez")
    header.addWidget(mark)
    titles = QVBoxLayout()
    titles.setSpacing(1)
    titles.addWidget(label("SIGER Updater", "product"))
    titles.addWidget(label("Defensoría de la Niñez", "small"))
    header.addLayout(titles, 1)
    return block


def brand_thread():
    thread = QWidget()
    row = QHBoxLayout(thread)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(3)
    for color in THREAD:
        line = QFrame()
        line.setFixedHeight(3)
        line.setStyleSheet(f"background: {color}; border-radius: 1px;")
        row.addWidget(line, 1)
    return thread


def environment(profile):
    banner = flat("environment")
    line = QHBoxLayout(banner)
    line.setContentsMargins(10, 7, 10, 7)
    line.setSpacing(6)
    line.setAlignment(Qt.AlignmentFlag.AlignCenter)
    line.addWidget(icon_label("ShieldCheck", 15, WARN))
    text = f"{profile.label} · {profile.host}" if profile else "Equipo no reconocido"
    line.addWidget(label(text, "environmentLabel"))
    return banner


class DropArea(QFrame):
    files = Signal(object)

    def __init__(self):
        super().__init__()
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.setAccessibleName("Seleccionar paquete ZIP")
        box = QHBoxLayout(self)
        box.setContentsMargins(13, 10, 13, 10)
        box.setSpacing(11)
        box.addWidget(tile("FileArchive", 21))
        text = QVBoxLayout()
        text.setSpacing(3)
        self.title = label("Arrastra el ZIP oficial o selecciónalo", "railTitle", wrap=True)
        self.detail = label(DROP_HINT, "small", wrap=True)
        text.addWidget(self.title)
        text.addWidget(self.detail)
        box.addLayout(text, 1)
        self.enroll = button("Registrar entrega…", lambda: None, symbol="ShieldCheck")
        self.enroll.setToolTip("Requiere autorización administrativa de Windows.")
        self.enroll.setVisible(False)
        box.addWidget(self.enroll)
        self.pick = button("Seleccionar ZIP…", self.choose, symbol="Upload")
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
        style_property(self, "hovering", value)


class Confirm(QDialog):
    def __init__(self, parent, stage, reference, restore, *, release=None, source=None, profile=None):
        super().__init__(parent)
        profile = profile or host_profile()
        self.setWindowTitle(ACTIONS[stage][0])
        self.setFixedWidth(524)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        heading = QHBoxLayout()
        heading.setSpacing(10)
        heading.addWidget(tile("TriangleExclamationPoint" if stage != "arrancar" else "Activity"))
        heading.addWidget(label(ACTIONS[stage][0], "h2"), 1)
        box.addLayout(heading)
        box.addWidget(label(action_text(stage, release), wrap=True))
        summary = flat("versionStrip")
        facts = QHBoxLayout(summary)
        facts.setContentsMargins(12, 9, 12, 9)
        facts.addWidget(label(f"{profile.label} · {profile.host}" if profile else "Equipo no reconocido", "meta"), 1)
        facts.addWidget(label(f"{source or '—'} → {release.version if release else '—'}", "meta"))
        box.addWidget(summary)
        if stage == "detener":
            prefix = REFERENCE_PREFIX.get(profile.purpose if profile else "", "VAL")
            self.reference = QLineEdit(QDateTime.currentDateTime().toString(f"'{prefix}-'yyyyMMdd-HHmmss"))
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
        role = "critical" if stage in {"detener", "actualizar"} else "primary"
        approve = button(ACTIONS[stage][0], self.accept, role,
                         symbol="Square" if stage == "detener" else "ArrowRight")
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
        self.resize(747, min(528, 377 + 34 * len(review["entries"])))
        self.setWindowTitle("Observaciones de ACL · Validación")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 17, 20, 17)
        heading = QHBoxLayout()
        heading.addWidget(tile("ShieldCheck"))
        heading.addWidget(label("Observaciones de permisos", "h2"), 1)
        layout.addLayout(heading)
        layout.addWidget(label(
            "Estas concesiones permiten que otras identidades intervengan archivos de la instancia o del motor. "
            "La aceptación queda vinculada a esta ejecución de validación.", "muted", wrap=True))
        entries = review["entries"]
        table = QTableWidget(len(entries), 4)
        table.setHorizontalHeaderLabels(("Ámbito", "Identidad", "Herencia", "Rutas"))
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setAccessibleName("Concesiones agrupadas de lectura o escritura")
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(34)
        head = table.horizontalHeader()
        head.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        head.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for index, row in enumerate(entries):
            for column, value in enumerate((row["scope"], row["identity"],
                                           "Heredada" if row["inherited"] else "Directa", str(row["count"]))):
                table.setItem(index, column, QTableWidgetItem(value))
        layout.addWidget(table, 1)
        contents = QPlainTextEdit()
        contents.setReadOnly(True)
        contents.setAccessibleName("SID, máscara y ruta de la concesión seleccionada")
        contents.setFixedHeight(92)
        contents.setObjectName("aclDetails")
        layout.addWidget(contents)

        def show_detail(index, *_):
            if index >= 0:
                row = entries[index]
                contents.setPlainText(f"SID     {row['sid']}\nMáscara {row['mask']}\nRuta    {row['firstPath']}")

        table.currentCellChanged.connect(show_detail)
        if entries:
            table.setCurrentCell(0, 0)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        cancel = button("Volver", self.reject)
        cancel.setDefault(True)
        bottom.addWidget(cancel)
        if can_accept:
            check = QCheckBox("Acepto estas observaciones para esta ejecución de validación.")
            layout.addWidget(check)
            approve = button("Aceptar observaciones", self.accept, "primary", symbol="ShieldCheck")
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
        self.setFixedWidth(472)
        self.resize(472, 332)
        page = QWidget()
        page.setObjectName("authPage")
        surface = QVBoxLayout(page)
        surface.setContentsMargins(0, 0, 0, 0)
        surface.setSpacing(0)
        surface.addWidget(environment(profile))
        panel = flat("authPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(25, 20, 25, 22)
        layout.setSpacing(9)
        layout.addWidget(brand())
        layout.addWidget(brand_thread())
        layout.addSpacing(4)
        layout.addWidget(label("Iniciar sesión", "h1"))
        layout.addWidget(label(profile.account if profile and profile.enabled else "Acceso restringido", "meta"))
        self.auth_callout = flat("callout")
        row = QHBoxLayout(self.auth_callout)
        row.setContentsMargins(10, 8, 10, 8)
        self.auth_glyph = icon_label("Lock", 17)
        row.addWidget(self.auth_glyph, 0, Qt.AlignmentFlag.AlignTop)
        self.message = label("Ingresa la contraseña en la consola de Windows.", "muted", wrap=True)
        row.addWidget(self.message, 1)
        layout.addWidget(self.auth_callout)
        self.primary = button("Abrir como cuenta propietaria", self.start_auth, "primary", symbol="LogIn")
        layout.addWidget(self.primary)
        surface.addWidget(panel, 1)
        self.setCentralWidget(page)
        self.timer = QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self.poll_auth)
        try:
            if not profile or not profile.enabled:
                raise Blocked("El entorno detectado está bloqueado.")
            verify_installation(installation_root())
        except Exception as error:
            self.primary.setEnabled(False)
            self.auth_status(str(error) if isinstance(error, Blocked) else "Revisa la instalación protegida.", error=True)

    def auth_status(self, text, *, error=False):
        self.message.setText(text)
        style_property(self.auth_callout, "tone", "warn" if error else "info")
        self.auth_glyph.setPixmap(glyph("TriangleExclamationPoint" if error else "Lock", 17, WARN if error else PRIMARY))

    def start_auth(self):
        if self.attempt is not None or not self.primary.isEnabled():
            return
        try:
            self.attempt = Handoff(self.profile.account, self.sid)
            self.primary.setEnabled(False)
            self.auth_status("Completa el inicio de sesión en la consola de Windows.")
            self.timer.start()
        except Exception:
            self.auth_status("Windows no pudo abrir el inicio de sesión. Puedes volver a intentarlo.", error=True)

    def poll_auth(self):
        if not self.attempt:
            return
        state = self.attempt.poll()
        if state == "loading":
            self.auth_status("Abriendo SIGER Updater con la cuenta propietaria…")
        elif state == "ready":
            self.close()
        elif state == "failed":
            self._close_attempt()
            self.primary.setEnabled(True)
            self.auth_status("El inicio de sesión se canceló o no se completó. Puedes volver a intentarlo.", error=True)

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
        self.release = None
        self.enrollment = None
        self.enroll_path = None
        self.renewed = None
        self.profile, self.sid, self.account, self.owner = facts_for_operator()
        self.setWindowTitle("SIGER Updater")
        self.setWindowIcon(icon())
        self.setObjectName("window")
        self.setMinimumSize(900, 640)
        self.resize(1120, 720)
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
        frame = QVBoxLayout(base)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.setSpacing(0)
        frame.addWidget(environment(self.profile))

        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(0)
        frame.addLayout(columns, 1)
        rail = flat("rail")
        rail.setFixedWidth(238)
        side = QVBoxLayout(rail)
        side.setContentsMargins(17, 20, 17, 16)
        side.setSpacing(8)
        side.addWidget(brand())
        side.addWidget(brand_thread())
        side.addSpacing(20)
        progress_head = QHBoxLayout()
        progress_head.addWidget(label("Etapas", "railTitle"))
        progress_head.addStretch()
        self.progress_text = label("0 de 6", "small")
        progress_head.addWidget(self.progress_text)
        side.addLayout(progress_head)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setRange(0, len(STAGES))
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Etapas completadas")
        side.addWidget(self.progress)
        side.addSpacing(7)
        self.steps = []
        for index, (_, text) in enumerate(STAGES):
            row = flat("step")
            row.setFixedHeight(43)
            area = QHBoxLayout(row)
            area.setContentsMargins(10, 0, 9, 0)
            area.setSpacing(9)
            marker = icon_label(STEP_ICONS[index], 19, MUTED)
            title = label(text, "stepText")
            area.addWidget(marker)
            area.addWidget(title, 1)
            side.addWidget(row)
            self.steps.append((row, marker, title))
        side.addStretch(1)
        side.addWidget(flat("divider"))
        session = QHBoxLayout()
        session.setSpacing(8)
        session.addWidget(icon_label("User", 17, MUTED))
        self.user = label(self.account.split("\\")[-1], "meta")
        self.user.setToolTip(self.account)
        session.addWidget(self.user, 1)
        side.addLayout(session)
        self.identity_badge = pill("DPAPI pendiente")
        side.addWidget(self.identity_badge, 0, Qt.AlignmentFlag.AlignLeft)
        side.addWidget(label(f"SIGER Updater {VERSION}", "small"))
        columns.addWidget(rail)

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        workspace = QWidget()
        workspace.setObjectName("workspace")
        area.setWidget(workspace)
        columns.addWidget(area, 1)
        main = QVBoxLayout(workspace)
        main.setContentsMargins(27, 23, 27, 17)
        main.setSpacing(15)

        heading = QHBoxLayout()
        words = QVBoxLayout()
        words.setContentsMargins(0, 0, 0, 0)
        words.setSpacing(4)
        self.heading = label("Preparar actualización", "h1", wrap=True)
        self.subheading = label("", "muted", wrap=True)
        words.addWidget(self.heading)
        words.addWidget(self.subheading)
        heading.addLayout(words, 1)
        self.stage_badge = pill("En preparación", "info")
        heading.addWidget(self.stage_badge, 0, Qt.AlignmentFlag.AlignTop)
        main.addLayout(heading)

        sheet = flat("sheet")
        operation = QVBoxLayout(sheet)
        operation.setContentsMargins(17, 17, 17, 16)
        operation.setSpacing(12)
        versions = flat("versionStrip")
        comparison = QHBoxLayout(versions)
        comparison.setContentsMargins(18, 12, 18, 12)
        comparison.setSpacing(17)
        self.inst_label = label("Instalada", "meta")
        self.next_label = label("Candidata", "meta")
        self.v_inst, self.s_inst = label("Por verificar", "version"), label("Instancia activa", "small")
        self.v_next = label("—", "candidate")
        self.s_next = label("Entrega por seleccionar", "small")
        for index, fields in enumerate(((self.inst_label, self.v_inst, self.s_inst),
                                        (self.next_label, self.v_next, self.s_next))):
            items = QVBoxLayout()
            items.setSpacing(0)
            for item in fields:
                items.addWidget(item)
            comparison.addLayout(items, 1)
            if index == 0:
                comparison.addWidget(tile("ArrowRight", 20), 0, Qt.AlignmentFlag.AlignVCenter)
        operation.addWidget(versions)

        self.drop = DropArea()
        self.drop.files.connect(self.select)
        self.drop.enroll.clicked.connect(self.request_enrollment)
        operation.addWidget(self.drop)
        self.notice_frame = flat("callout")
        notice = QHBoxLayout(self.notice_frame)
        notice.setContentsMargins(11, 9, 11, 9)
        notice.setSpacing(8)
        self.notice_icon = icon_label("Info", 17)
        notice.addWidget(self.notice_icon, 0, Qt.AlignmentFlag.AlignTop)
        self.checkline = label("", "muted", wrap=True)
        notice.addWidget(self.checkline, 1)
        operation.addWidget(self.notice_frame)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.acl = button("Revisar ACL", self.review_acl, "quiet", symbol="ShieldCheck")
        self.acl.hide()
        self.primary = button("Inspeccionar paquete e instancia", self.advance, "primary", symbol="ArrowRight")
        actions.addWidget(self.acl)
        actions.addStretch(1)
        actions.addWidget(self.primary)
        operation.addLayout(actions)
        main.addWidget(sheet)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        self.tabs.setIconSize(QSize(16, 16))
        evidence_page = QWidget()
        evidence_layout = QVBoxLayout(evidence_page)
        evidence_layout.setContentsMargins(13, 8, 13, 9)
        evidence_layout.setSpacing(0)
        self.facts = {}
        for key, symbol, title in (
            ("paquete", "FileArchive", "Paquete"),
            ("instancia", "Server", "Instancia y motor"),
            ("acl", "ShieldCheck", "Permisos de la instancia"),
            ("respaldo", "Database", "Respaldo"),
            ("restauracion", "FolderCheck", "Ensayo de restauración"),
            ("resultado", "CircleCheck", "Resultado"),
        ):
            item = flat("factRow")
            line = QHBoxLayout(item)
            line.setContentsMargins(5, 7, 5, 7)
            line.setSpacing(8)
            line.addWidget(icon_label(symbol, 17, MUTED))
            caption = label(title, "meta")
            caption.setMinimumWidth(145)
            line.addWidget(caption)
            detail = label("", "factDetail", wrap=True)
            line.addWidget(detail, 1)
            item.hide()
            self.facts[key] = (item, detail)
            evidence_layout.addWidget(item)
        evidence_layout.addStretch(1)
        self.tabs.addTab(evidence_page, icon_for("FileText", 16, MUTED), "Evidencias")
        console_page = QWidget()
        log_layout = QVBoxLayout(console_page)
        log_layout.setContentsMargins(10, 10, 10, 10)
        self.terminal = QPlainTextEdit()
        self.terminal.setReadOnly(True)
        self.terminal.setObjectName("terminal")
        self.terminal.setAccessibleName("Mensajes y resultados de las etapas")
        self.terminal.setMinimumHeight(143)
        self.terminal.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        log_layout.addWidget(self.terminal)
        self.tabs.addTab(console_page, icon_for("Terminal", 16, MUTED), "Consola")
        self.evidence = button("Generar bitácora", self.save_evidence, "quiet", symbol="Download")
        self.tabs.setCornerWidget(self.evidence, Qt.Corner.TopRightCorner)
        self.tabs.currentChanged.connect(self.fit_evidence)
        main.addWidget(self.tabs)
        foot = QHBoxLayout()
        self.footer = label("", "small")
        foot.addWidget(self.footer, 1)
        # Desde 1.0.5 el binario opera ambos perfiles: la etiqueta nombra el entorno, no un bloqueo.
        foot.addWidget(label(f"Instancia de {self.profile.label.lower()}" if self.profile else "Equipo no reconocido",
                             "alert"))
        main.addStretch(1)
        main.addLayout(foot)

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
        self.enroll_path = None
        try:
            release = find(Path(path).name, trusted()[0])
            if release is None:
                require(RELEASE_NAME.fullmatch(Path(path).name), "El archivo no corresponde a una entrega oficial de SIGER.")
                self.enroll_path = Path(path)
                raise Blocked("La entrega no está en el catálogo protegido. Un administrador puede registrarla "
                              "cotejando su SHA-256 con el registro oficial de entrega.")
            self.source = trusted_zip(path, release)
            self.release = release
            self.drop.title.setText("Paquete oficial verificado")
            self.drop.detail.setText(f"{release.zip_name} · Huella {release.record} conforme")
            self.drop.setToolTip(f"SHA-256 {release.zip_hash}")
            self.observation = f"La huella del archivo seleccionado coincide con el registro {release.record}."
        except Exception as error:
            self.source = self.release = None
            self.drop.title.setText("Selecciona el paquete oficial")
            self.drop.detail.setText(Path(path).name if self.enroll_path else DROP_HINT)
            self.observation = str(error) if isinstance(error, Blocked) else "Windows no permitió abrir el ZIP seleccionado."
        self.render()

    def request_enrollment(self):
        if self.enroll_path is None or self.enrollment is not None:
            return
        try:
            self.enrollment = launch_elevated(["--registrar-entrega", str(self.enroll_path)], Path(sys.executable).parent)
            self.observation = "Registro en curso con autorización administrativa de Windows."
        except Exception as error:
            self.observation = str(error) if isinstance(error, Blocked) else "Windows no inició el registro de la entrega."
        self.render()

    def poll_enrollment(self):
        if self.enrollment is None:
            return
        code = process_result(self.enrollment)
        if code is None:
            return
        self.enrollment, path = None, self.enroll_path
        if code == 0:
            self.select(path)
        else:
            self.observation = "El registro de la entrega no se completó." if code == 1 else \
                "El registro de la entrega se detuvo. Revisa la huella y la referencia del registro oficial."
            self.render()

    def displayed_release(self):
        if not self.job or restartable(self.job) or self.renewing():
            return self.release
        try:
            releases = trusted()[0]
            context = self.job["context"]
            if "release" not in context:  # Ejecuciones de 1.0.4, siempre A07.
                return next((item for item in releases if item.zip_hash == context.get("zipHash")), None)
            return resolve(context["release"], releases)
        except Exception:
            return None

    def renewing(self):
        """La última ejecución está COMPLETA y el operador pidió preparar una nueva; el diario no cambia."""
        return bool(self.job) and self.job["status"] == "COMPLETA" and self.job["id"] == self.renewed

    def current_stage(self):
        status = self.job["status"] if self.job else "NUEVA"
        if status == "COMPLETA":
            return "preparar" if self.renewing() else None
        if restartable(self.job):
            return "preparar"
        return next((stage for stage, values in FLOW.items() if values[0] == status), None)

    def render(self):
        stage = self.current_stage()
        release = self.displayed_release()
        fresh = self.renewing()
        status = self.job["status"] if self.job else "NUEVA"
        context = self.job["context"] if self.job and not fresh else {}
        review = context.get("aclReview", {})
        observations = bool(review.get("entries"))
        acl_pending = observations and context.get("aclAccepted") != review["fingerprint"]
        blocked = status.startswith(("BLOQUEADA", "INTERRUMPIDA"))
        complete = status == "COMPLETA" and not fresh
        current = FLOW[stage][2] if stage else -1
        if self.job and self.job["stage"] and (status == "EN_CURSO" or blocked):
            current = FLOW[self.job["stage"]][2]
        count = len(STAGES) if complete else max(0, current)
        self.progress.setValue(count)
        self.progress_text.setText(f"{count} de {len(STAGES)}")
        for index, (row, marker, name) in enumerate(self.steps):
            active = current == index
            done = complete or 0 <= index < current
            style_property(row, "active", active)
            style_property(name, "active", active)
            style_property(name, "done", done)
            marker.setPixmap(glyph("CircleCheck" if done else STEP_ICONS[index], 19,
                                   OK if done else PRIMARY if active else MUTED))

        if complete:
            title, subtitle = "Actualización verificada", "SIGER volvió a estar disponible y respondió por HTTPS."
            badge, tone = "Conforme", "ok"
        elif blocked:
            title, subtitle = "Ejecución bloqueada", "Las evidencias quedan disponibles para el diagnóstico."
            badge, tone = "Revisión requerida", "danger"
        elif stage == "verificar" or self.request_stage == "verificar":
            title, subtitle = "Revisar precondiciones", ACTIONS["verificar"][1]
            badge, tone = ("ACL por revisar", "warn") if acl_pending else ("En preparación", "info")
        elif current > 0:
            title, subtitle = STAGES[current][1], action_text(STAGES[current][0], release)
            badge, tone = ("Precondiciones conformes", "ok") if status == "PREPARADA" else ("En curso", "info")
        else:
            title, subtitle = "Preparar actualización", "Selecciona la entrega oficial para verificar esta instancia."
            badge, tone = "En preparación", "info"
        if status == "EN_CURSO" and not blocked:
            badge, tone = "En ejecución", "info"
        self.heading.setText(title)
        self.subheading.setText(subtitle)
        self.stage_badge.setText(badge)
        style_property(self.stage_badge, "tone", tone)

        self.identity_badge.setText("DPAPI acreditada" if self.identity_ok else
                                    "Comprobando DPAPI" if self.request_stage == "identidad" else "DPAPI pendiente")
        style_property(self.identity_badge, "tone", "ok" if self.identity_ok else "")
        self.identity_badge.setToolTip(self.identity_notice)
        original = context.get("original")
        promoted = context.get("promoted")
        if original:
            use_candidate = bool(promoted and not complete and release)
            self.v_inst.setText(release.version if use_candidate else str(original.get("manifestVersion", "—")))
            self.s_inst.setText(f"Esquema {release.schema if use_candidate else original.get('manifestSchema', '—')} "
                                f"· {original['mode']}")
        else:
            self.v_inst.setText("Por verificar")
            self.s_inst.setText("Instancia activa")
        self.v_next.setText(release.version if release else "—")
        self.s_next.setText(f"Esquema {release.schema} · Entrega {release.record}" if release else "Entrega por seleccionar")
        self.inst_label.setText("Instalada antes del cambio" if complete else "Instalada")
        self.next_label.setText("Versión verificada" if complete else "Candidata")
        restart = restartable(self.job) or fresh
        self.drop.setVisible(not complete)
        if self.job and not restart and release:
            self.drop.title.setText("Paquete vinculado a la ejecución")
            self.drop.detail.setText(f"{release.zip_name} · Huella {release.record} verificada")
            self.drop.setToolTip(f"SHA-256 {release.zip_hash}")
        self.drop.pick.setVisible(not self.job or restart)
        self.drop.pick.setEnabled((not self.job or restart) and self.request is None)
        self.drop.enroll.setVisible(bool(self.enroll_path) and (not self.job or restart))
        self.drop.enroll.setEnabled(self.ready and self.enrollment is None and self.request is None)

        self.acl.setVisible(observations and not acl_pending)
        self.acl.setEnabled(not self.request)
        self.acl.setText("Revisar ACL" if acl_pending else "Ver ACL aceptadas")
        self.evidence.setEnabled(bool(self.job) and not fresh and self.owner and not self.preview)
        message = self.observation
        message_tone = "info"
        if not self.ready:
            message = " ".join(part for part in (self.auth_notice, message) if part)
        elif not message:
            message = self.identity_notice if not self.identity_ok else ""
        if status.endswith("TRAS_LIMITE"):
            message = "Update.ps1 pudo intervenir el esquema. Conserva el diario oficial y consulta el manual."
            message_tone = "danger"
        elif restart and not fresh:
            message = ("Bloqueada antes de la parada; SIGER no se detuvo. Corrige la causa y selecciona el ZIP para "
                       "iniciar una ejecución nueva. Esta queda como evidencia.")
            message_tone = "warn"
        elif status.endswith("PREVIA"):
            message = "La ejecución se detuvo antes de Update.ps1. Comprueba la instancia antes de intervenir."
            message_tone = "danger"
        elif acl_pending and stage == "verificar" and not self.request:
            message = "Revisa y acepta las observaciones de permisos para continuar en validación."
            message_tone = "warn"
        elif complete:
            # Cifras acreditadas al arrancar; nunca un esquema fijo de una versión de SIGER.
            final = context.get("final") or {}
            schema = final.get("dbSchema", release.schema if release else "—")
            message = message or f"HTTPS {final.get('health', 'UP')} · Esquema {schema} · Diario oficial COMPLETE"
            message_tone = "ok"
        self.checkline.setText(message)
        style_property(self.notice_frame, "tone", message_tone)
        notice_mark = {"danger": ("TriangleExclamationPoint", DANGER), "warn": ("TriangleExclamationPoint", WARN),
                       "ok": ("CircleCheck", OK), "info": ("Info", PRIMARY)}
        name, color = notice_mark[message_tone]
        self.notice_icon.setPixmap(glyph(name, 17, color))
        self.notice_frame.setVisible(bool(message))

        if self.ready and not self.identity_ok:
            action = "Comprobar DPAPI"
        elif acl_pending and stage == "verificar":
            action = "Revisar observaciones de ACL"
        else:
            action = ACTIONS[stage][0] if stage else "Nueva actualización" if complete else "Continuación bloqueada"
        self.primary.setText(action)
        self.primary.setEnabled(
            self.ready and self.owner and not self.request and (
                not self.identity_ok or complete or bool(stage and (stage != "preparar" or self.source)))
        )
        window = context.get("window")
        self.footer.setText(f"Ventana {window['reference']}" if window else
                            f"{self.profile.label} · Sin autorización de parada" if self.ready and self.profile else
                            "Modo consulta · Ejecución deshabilitada")

        self.render_evidence(context, original, observations, acl_pending, release)
        output = [f"{item['timestamp'][11:19]} UTC   {item['kind']}   {item['detail']}" for item in self.events]
        if not self.job or fresh:
            output = [self.identity_notice or "La consola mostrará el resultado de cada etapa."]
        elif status == "EN_CURSO" and self.observation:
            output.append(self.observation)
        text = "\n".join(output)
        if text != self.terminal.toPlainText():
            bar = self.terminal.verticalScrollBar()
            previous = bar.value()
            follow = previous == bar.maximum()
            self.terminal.setPlainText(text)
            bar.setValue(bar.maximum() if follow else previous)

    def render_evidence(self, context, original, observations, acl_pending, release=None):
        restore = context.get("restoreSchema")
        final = context.get("final")
        backup = context.get("backupManifest")
        facts = {
            "paquete": (f"SHA-256 conforme con el registro {release.record}." if release and (self.source or self.job)
                        else "Selecciona el ZIP de una entrega registrada."),
            "instancia": (f"SIGER {original.get('manifestVersion', '—')} / esquema {original.get('manifestSchema', '—')} "
                         f"· MySQL {original.get('mysqlVersion', 'acreditado')} · {original['mode']}"
                         if original else "Versión y motor pendientes de comprobar."),
            "acl": ("Observaciones pendientes de aceptación." if acl_pending else
                    "Aceptadas para esta ejecución." if observations else
                    "Sin observaciones." if context.get("aclReview") else ""),
            "respaldo": f"Integridad acreditada · SHA-256 {backup[:16]}…" if backup else "",
            "restauracion": f"{context.get('documentsVerified', 0)} documentos verificados · {restore}" if restore else "",
            "resultado": f"HTTPS {final.get('health')} · esquema {final.get('dbSchema')} · diario {final.get('journal')}" if final else "",
        }
        visible = [key for key, value in facts.items() if value]
        for key, (row, detail) in self.facts.items():
            detail.setText(facts[key])
            detail.setToolTip(backup if key == "respaldo" and backup else facts[key])
            row.setVisible(bool(facts[key]))
            style_property(row, "last", bool(visible and key == visible[-1]))
        self.fit_evidence()

    def fit_evidence(self, *_):
        tab_height = max(self.tabs.tabBar().sizeHint().height(), self.evidence.sizeHint().height())
        if self.tabs.currentIndex() == 0:
            width = max(160, self.tabs.width() - 212)
            rows_height = 17 + sum(14 + max(18, detail.heightForWidth(width))
                                   for row, detail in self.facts.values() if not row.isHidden())
        else:
            rows_height = 188
        self.tabs.setFixedHeight(tab_height + rows_height + 10)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "evidence"):
            self.fit_evidence()

    def advance(self):
        self._refresh_gate()
        if not self.ready or not self.owner or self.request:
            return
        if not self.identity_ok:
            self.start_identity()
            return
        if self.job and self.job["status"] == "COMPLETA" and not self.renewing():
            # Nueva actualización: sólo prepara la selección. La ejecución se crea al inspeccionar.
            self.renewed = self.job["id"]
            self.source = self.release = self.enroll_path = None
            self.drop.title.setText("Arrastra el ZIP oficial o selecciónalo")
            self.drop.detail.setText(DROP_HINT)
            self.drop.setToolTip("")
            self.observation = ("Selecciona la entrega de la nueva actualización. La ejecución anterior, su diario y "
                                "sus evidencias se conservan.")
            self.render()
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
            confirm = Confirm(self, stage, self.job["reference"], context.get("restoreSchema", ""),
                              release=self.displayed_release(), profile=self.profile,
                              source=(context.get("source") or {}).get("version"))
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
        self.poll_enrollment()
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


class EnrollDialog(QDialog):
    """Registro de una entrega oficial. Se abre sólo en el proceso elevado por Windows (UAC)."""

    def __init__(self, path, facts, profile):
        super().__init__()
        self.path = path
        self.setWindowTitle("Registrar entrega oficial")
        self.setWindowIcon(icon())
        self.setFixedWidth(560)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        heading = QHBoxLayout()
        heading.setSpacing(10)
        heading.addWidget(tile("ShieldCheck"))
        heading.addWidget(label("Registrar entrega oficial", "h2"), 1)
        box.addLayout(heading)
        box.addWidget(label("Coteja la huella SHA-256 con el registro oficial de entrega. La entrada se agrega al "
                            "catálogo protegido y no puede reemplazarse desde la interfaz.", "muted", wrap=True))
        summary = flat("versionStrip")
        strip = QHBoxLayout(summary)
        strip.setContentsMargins(12, 9, 12, 9)
        strip.addWidget(label(f"{profile.label} · {profile.host}", "meta"), 1)
        strip.addWidget(label(f"SIGER {facts['version']} · esquema {facts['schema']}", "meta"))
        box.addWidget(summary)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        # Las huellas se muestran completas en dos líneas de 32 caracteres para cotejarlas con el registro oficial.
        rows = (("ZIP", facts["zip_name"]), ("Tamaño", f"{facts['zip_size']:,} bytes".replace(",", ".")),
                ("SHA-256 calculado", f"{facts['zip_hash'][:32]}\n{facts['zip_hash'][32:]}"),
                ("JAR", f"{facts['jar_hash'][:32]}\n{facts['jar_hash'][32:]}"))
        for row, (name, value) in enumerate(rows):
            grid.addWidget(label(name, "muted"), row, 0)
            detail = label(value, "factDetail", wrap=True)
            detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(detail, row, 1)
        self.declared = QLineEdit()
        self.declared.setPlaceholderText("SHA-256 del registro oficial")
        self.declared.setAccessibleName("SHA-256 del registro oficial de entrega")
        self.record = QLineEdit()
        self.record.setPlaceholderText("Por ejemplo, A08")
        self.record.setAccessibleName("Referencia del registro oficial de entrega")
        grid.addWidget(label("Huella oficial"), len(rows), 0)
        grid.addWidget(self.declared, len(rows), 1)
        grid.addWidget(label("Registro"), len(rows) + 1, 0)
        grid.addWidget(self.record, len(rows) + 1, 1)
        box.addLayout(grid)
        self.check = QCheckBox("Cotejé la huella con el registro oficial de entrega.")
        box.addWidget(self.check)
        self.error = label("", "alert", wrap=True)
        self.error.setVisible(False)
        box.addWidget(self.error)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        cancel = button("Volver", self.reject)
        self.approve = button("Registrar entrega", self.submit, "primary", symbol="ShieldCheck")
        self.approve.setAutoDefault(False)
        cancel.setDefault(True)
        bottom.addWidget(cancel)
        bottom.addWidget(self.approve)
        box.addLayout(bottom)
        for signal in (self.check.toggled, self.declared.textChanged, self.record.textChanged):
            signal.connect(self.refresh)
        self.refresh()

    def refresh(self, *_):
        self.approve.setEnabled(self.check.isChecked() and len(self.declared.text().strip()) == 64
                                and bool(self.record.text().strip()))

    def submit(self):
        try:
            register(self.path, self.declared.text(), self.record.text())
            self.accept()
        except Exception as error:
            self.error.setText(str(error) if isinstance(error, Blocked) else "Windows no permitió registrar la entrega.")
            self.error.setVisible(True)


def enroll(path):
    """Proceso elevado: verifica la distribución y registra una entrega con la confirmación del administrador."""
    from .catalog import elevated

    app = QApplication(sys.argv[:1])
    app.setApplicationName("SIGER Updater")
    configure(app)
    profile = host_profile()
    try:
        require(profile is not None and profile.enabled, "El equipo no tiene un perfil habilitado.")
        require(elevated(), "El registro requiere la autorización administrativa de Windows.")
        verify_installation(installation_root())
        facts = inspect_release(path)
    except Exception as error:
        notice = QDialog()
        notice.setWindowTitle("Registrar entrega oficial")
        layout = QVBoxLayout(notice)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.addWidget(label(str(error) if isinstance(error, Blocked) else "No se pudo leer la entrega.", wrap=True))
        layout.addWidget(button("Cerrar", notice.reject))
        notice.exec()
        return 2
    return 0 if EnrollDialog(Path(path), facts, profile).exec() else 1


def launch(*, smoke=False, handoff=None):
    app = QApplication(sys.argv[:1])
    app.setApplicationName("SIGER Updater")
    app.setOrganizationName("Defensoría de la Niñez")
    configure(app)
    profile, sid, _, owner = facts_for_operator()
    if smoke:
        if handoff is not None:
            return 2
        previews = (AuthWindow(profile, sid), Window(preview=True))
        return 0 if all(not preview.grab().isNull() for preview in previews) else 3
    if handoff is not None:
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
        window = Window() if owner else AuthWindow(profile, sid)
        window.show()
    if owner:
        QTimer.singleShot(0, window.start_identity)
    return app.exec()
