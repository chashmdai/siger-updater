"""Render reproducible de la interfaz PySide6 y del icono de Windows."""

from argparse import ArgumentParser
import os
from pathlib import Path
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from siger_updater.ui import STYLE, Window, icon


def main():
    parser = ArgumentParser()
    parser.add_argument("--icon", type=Path)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    for name in ("segoeui.ttf", "segoeuib.ttf", "segoeuisl.ttf", "consola.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["SystemRoot"]) / "Fonts" / name))
    if args.icon:
        data = QBuffer()
        data.open(QIODevice.OpenModeFlag.WriteOnly)
        icon().pixmap(64, 64).save(data, "PNG")
        png = bytes(data.data())
        args.icon.write_bytes(struct.pack("<HHHBBBBHHII", 0, 1, 1, 64, 64, 0, 0, 1, 32, len(png), 22) + png)
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
        window = Window(preview=True)
        window.user.setText("Cuenta de operación de ejemplo")
        window.show()
        for width, height in ((1080, 795), (850, 640)):
            window.resize(width, height)
            app.processEvents()
            assert window.grab().save(str(args.screenshots / f"consulta-{width}.png"))
        window.resize(1080, 795)
        window.job = {
            "stage": "ensayar", "status": "ENSAYADA",
            "context": {"original": {"mode": "Proceso", "mysqlVersion": "8.4.13"}, "restoreSchema": "siger_a_restore_20261201152315_ff37aa",
                        "documentsVerified": 12},
        }
        window.events = [
            {"timestamp": "2026-12-01T18:22:00Z", "kind": "RESPALDO", "detail": "Respaldo coherente e integridad verificada."},
            {"timestamp": "2026-12-01T18:23:15Z", "kind": "RESTAURACION", "detail": "Ensayo conforme · 12 documentos verificados."},
        ]
        window.ready, window.owner = True, True
        window.reference = "SIMULACION"
        window.observation = "Vista de simulación para la revisión visual."
        window.render()
        app.processEvents()
        assert window.grab().save(str(args.screenshots / "ensayo-conforme.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
