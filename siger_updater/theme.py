"""Tipografía, marca e iconografía compartidas por la interfaz."""

from functools import lru_cache
import json
from pathlib import Path
from xml.sax.saxutils import quoteattr

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).parent / "data/visual"
INK = "#102a35"
MUTED = "#4a626d"
PRIMARY = "#146a8b"
OK = "#1b5a35"
WARN = "#6f4700"
DANGER = "#9c1f2b"
THREAD = ("#34aad7", "#f15a31", "#8ec044", "#f5d70f", "#f7a541", "#e44d7f")

STYLE = """
QWidget { color: #102a35; font-size: 14px; }
QWidget#canvas, QWidget#workspace { background: #f3f6f8; }
QDialog, QWidget#authPage { background: #ffffff; }
QFrame#environment { background: #fff5de; border-bottom: 1px solid #efc46a; }
QFrame#rail { background: #ffffff; border-right: 1px solid #dce5ea; }
QFrame#sheet { background: #ffffff; border: 1px solid #dce5ea; border-radius: 16px; }
QFrame#versionStrip { background: #f8fafb; border: 1px solid #dce5ea; border-radius: 12px; }
QFrame#divider { background: #dce5ea; min-height: 1px; max-height: 1px; }
QFrame#authPanel { background: #ffffff; }
QLabel#environmentLabel { color: #6f4700; font-size: 13px; font-weight: 650; }
QLabel#product { font-size: 18px; font-weight: 700; }
QLabel#h1 { font-size: 34px; font-weight: 700; }
QLabel#h2 { font-size: 21px; font-weight: 700; }
QLabel#railTitle { font-size: 14px; font-weight: 700; }
QLabel#muted { color: #4a626d; }
QLabel#small { color: #4a626d; font-size: 12px; }
QLabel#meta { color: #2f4955; font-size: 13px; font-weight: 650; }
QLabel#version { font-size: 34px; font-weight: 700; }
QLabel#candidate { color: #146a8b; font-size: 34px; font-weight: 700; }
QLabel#health { color: #1b5a35; font-weight: 650; }
QLabel#alert { color: #6f4700; font-weight: 650; }
QLabel#pill { background: #eef3f6; border: 1px solid #dce5ea; color: #4a626d; border-radius: 8px;
              padding: 4px 9px; font-size: 12px; font-weight: 650; }
QLabel#pill[tone="info"] { background: #e6f2f8; border-color: #a9d0e2; color: #0b4a63; }
QLabel#pill[tone="ok"] { background: #e8f5ec; border-color: #9fd0b0; color: #1b5a35; }
QLabel#pill[tone="warn"] { background: #fff5de; border-color: #efc46a; color: #6f4700; }
QLabel#pill[tone="danger"] { background: #fdebed; border-color: #f0a9b0; color: #9c1f2b; }
QFrame#step { border-radius: 9px; }
QFrame#step[active="true"] { background: #e5f1f6; }
QLabel#stepText { color: #2f4955; font-size: 13px; }
QLabel#stepText[active="true"] { color: #0b4a63; font-weight: 700; }
QLabel#stepText[done="true"] { color: #1b5a35; }
QFrame#drop { background: #f8fafb; border: 1px dashed #7d929c; border-radius: 10px; }
QFrame#drop[hovering="true"] { background: #e5f1f6; border: 2px dashed #146a8b; }
QFrame#glyphTile { background: #e5f1f6; border-radius: 10px; }
QFrame#callout { background: #f1f8fb; border: 1px solid #c8e1ed; border-radius: 10px; }
QFrame#callout[tone="warn"] { background: #fff5de; border-color: #efc46a; }
QFrame#callout[tone="ok"] { background: #e8f5ec; border-color: #9fd0b0; }
QFrame#callout[tone="danger"] { background: #fdebed; border-color: #f0a9b0; }
QFrame#factRow { border-bottom: 1px solid #dce5ea; }
QFrame#factRow[last="true"] { border-bottom: none; }
QLabel#factDetail { color: #202f37; font-size: 13px; }
QPushButton { border: 1px solid #b9c8d0; background: #ffffff; border-radius: 9px; padding: 8px 13px;
              font-weight: 650; min-height: 19px; }
QPushButton:hover { background: #f8fafb; border-color: #7d929c; }
QPushButton:pressed { background: #e5f1f6; }
QPushButton:disabled { background: #eef3f6; color: #5b6f79; border-color: #dce5ea; }
QPushButton#primary { background: #146a8b; border-color: #146a8b; color: white; }
QPushButton#primary:hover { background: #0e5470; border-color: #0e5470; }
QPushButton#primary:pressed { background: #0b4a63; }
QPushButton#primary:disabled { background: #e5edf0; color: #4a626d; border-color: #dce5ea; }
QPushButton#critical { background: #9c1f2b; border-color: #9c1f2b; color: white; }
QPushButton#critical:hover { background: #7c1721; border-color: #7c1721; }
QPushButton#critical:disabled { background: #eef3f6; color: #5b6f79; border-color: #dce5ea; }
QPushButton#quiet { background: #eef3f6; color: #0b4a63; border-color: #eef3f6; }
QPushButton#quiet:hover { background: #e5f1f6; border-color: #a9d0e2; }
QPushButton#quiet:disabled { color: #5b6f79; }
QPushButton:focus, QLineEdit:focus, QDateTimeEdit:focus, QPlainTextEdit:focus { border: 2px solid #146a8b; }
QPushButton#primary:focus { border: 2px solid #082d40; }
QPushButton#critical:focus { border: 2px solid #541018; }
QCheckBox { spacing: 8px; font-weight: 600; padding: 6px 2px; }
QCheckBox::indicator { width: 17px; height: 17px; background: white; border: 1px solid #7d929c; border-radius: 4px; }
QCheckBox::indicator:checked { background: #146a8b; border-color: #146a8b; image: url("$ASSETS/check-white.svg"); }
QCheckBox:focus { border: 1px solid #146a8b; border-radius: 5px; }
QLineEdit, QDateTimeEdit { background: white; border: 1px solid #7d929c; border-radius: 8px; padding: 7px; }
QDateTimeEdit { padding-right: 30px; }
QDateTimeEdit::drop-down { subcontrol-origin: border; subcontrol-position: top right; width: 29px;
                           border-left: 1px solid #dce5ea; }
QDateTimeEdit::down-arrow { image: url("$ASSETS/chevron-down.svg"); width: 15px; height: 15px; }
QPlainTextEdit { background: #f8fafb; border: 1px solid #dce5ea; border-radius: 9px; padding: 9px;
                 selection-background-color: #146a8b; selection-color: white; }
QPlainTextEdit#terminal { color: #1d3a47; font-family: Consolas; font-size: 12px; }
QPlainTextEdit#aclDetails { color: #2f4955; font-family: Consolas; font-size: 12px; }
QTableWidget { background: white; alternate-background-color: #f8fafb; border: 1px solid #dce5ea;
               border-radius: 9px; selection-color: #0b4a63; selection-background-color: #e5f1f6; }
QTableWidget:focus { border: 2px solid #146a8b; }
QHeaderView::section { background: #eef3f6; color: #2f4955; padding: 6px;
                       border: 0; border-bottom: 1px solid #dce5ea; font-weight: 650; }
QTableWidget::item { padding: 3px 6px; }
QProgressBar { background: #dfe8ed; border: 0; border-radius: 3px; height: 6px; }
QProgressBar::chunk { background: #146a8b; border-radius: 3px; }
QTabWidget::pane { background: #ffffff; border: 1px solid #dce5ea; border-radius: 12px; top: -1px; }
QTabBar::tab { background: #eef3f6; border: 1px solid #dce5ea; color: #4a626d; padding: 8px 16px;
               border-top-left-radius: 9px; border-top-right-radius: 9px; font-weight: 650; margin-right: 4px; }
QTabBar::tab:selected { color: #0b4a63; background: #ffffff; border-bottom-color: #ffffff; }
QTabBar::tab:hover { color: #0b4a63; background: #e5f1f6; }
QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { background: #eef3f6; width: 11px; margin: 0; }
QScrollBar::handle:vertical { background: #b9c8d0; border-radius: 4px; min-height: 25px; margin: 2px; }
QScrollBar::handle:vertical:hover { background: #7d929c; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""


def configure(app):
    app.setStyle("Fusion")
    font_id = QFontDatabase.addApplicationFont(str(ASSETS / "Cabin.ttf"))
    families = QFontDatabase.applicationFontFamilies(font_id)
    app.setFont(QFont(families[0] if families else "Segoe UI", 10))
    app.setStyleSheet(STYLE.replace("$ASSETS", ASSETS.as_posix()))
    return tuple(families)


@lru_cache(maxsize=1)
def icon_data():
    return json.loads((ASSETS / "lucide.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=128)
def glyph(name, size=20, color=PRIMARY):
    elements = []
    for tag, attrs in icon_data()[name]:
        values = " ".join(f"{key}={quoteattr(str(value))}" for key, value in attrs.items())
        elements.append(f"<{tag} {values}/>")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
           + "".join(elements) + "</svg>")
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    bitmap = QPixmap(size * 2, size * 2)
    bitmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(bitmap)
    renderer.render(painter)
    painter.end()
    bitmap.setDevicePixelRatio(2)
    return bitmap


def icon_for(name, size=20, color=PRIMARY):
    return QIcon(glyph(name, size, color))


def emblem(size):
    original = QPixmap(str(ASSETS / "emblema-320.png"))
    scaled = original.scaled(size * 2, size * 2, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    scaled.setDevicePixelRatio(2)
    return scaled


def app_icon():
    return QIcon(str(ASSETS / "emblema-320.png"))
