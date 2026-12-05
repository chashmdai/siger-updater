"""Capturas de los widgets PySide6 con estados simulados y generación del icono."""

from argparse import ArgumentParser
from copy import deepcopy
import os
from pathlib import Path
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QFontDatabase, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QCheckBox
from siger_updater.contracts import A07, BASE_JARS, VALIDATION

# Datos de la simulación derivados de la base incorporada: ninguna versión ni esquema de SIGER escritos aquí.
BASE_VERSION, BASE_SCHEMA = next(iter(BASE_JARS.values()))
from siger_updater.theme import configure, emblem
from siger_updater.ui import AclDialog, AuthWindow, Confirm, Window


def save_icon(file):
    square = QPixmap(64, 64)
    square.fill(Qt.GlobalColor.transparent)
    mark = emblem(56)
    painter = QPainter(square)
    painter.drawPixmap(4, 5, mark)
    painter.end()
    data = QBuffer()
    data.open(QIODevice.OpenModeFlag.WriteOnly)
    square.save(data, "PNG")
    png = bytes(data.data())
    file.write_bytes(struct.pack("<HHHBBBBHHII", 0, 1, 1, 64, 64, 0, 0, 1, 32, len(png), 22) + png)


def screenshots(app, folder):
    folder.mkdir(parents=True, exist_ok=True)

    def save(widget, name):
        widget.show()
        app.processEvents()
        app.processEvents()
        if not widget.grab().save(str(folder / f"{name}.png")):
            raise RuntimeError(f"No se pudo guardar {name}")

    auth = AuthWindow(VALIDATION, "simulacion")
    auth.primary.setEnabled(True)
    auth.auth_status("Ingresa la contraseña en la consola de Windows.")
    save(auth, "01-identificacion")
    auth.auth_status("El inicio de sesión se canceló o no se completó. Puedes volver a intentarlo.", error=True)
    save(auth, "02-identificacion-cancelada")
    auth.close()

    window = Window(preview=True)
    window.user.setText("svc-siger-validacion")
    window.user.setToolTip("Cuenta simulada para la revisión visual")
    window.ready, window.owner, window.identity_ok = True, True, True
    window.identity_notice = "DPAPI acreditada · 1 de 1 archivos CLIXML descifrados (simulación)."
    window.render()
    save(window, "03-paquete")
    window.resize(900, 640)
    save(window, "04-paquete-compacto")
    window.resize(1120, 720)

    review = {
        "fingerprint": "a" * 64,
        "entries": [
            {"scope": "Instancia SIGER", "identity": "DDN-TEST-SIGER\\Grupo de ejemplo", "sid": "S-1-5-21-1-2-3-1002",
             "mask": "0x001301BF", "inherited": False, "count": 1, "firstPath": "D:\\sigervalidacion"},
            {"scope": "MySQL", "identity": "Usuarios autentificados", "sid": "S-1-5-11",
             "mask": "0x001301BF", "inherited": True, "count": 236, "firstPath": "D:\\Herramientas\\mysql-8.4"},
        ],
    }
    job = {
        "id": "a" * 32, "stage": "preparar", "status": "INSPECCIONADA", "reference": "SIMULACION",
        "context": {"aclReview": review, "zipHash": A07.zip_hash},
    }
    window.source = Path(r"D:\Operaciones-SIGER\Entregas") / A07.zip_name
    window.job = deepcopy(job)
    window.render()
    save(window, "05-revision-de-acl")
    acl = AclDialog(window, review, can_accept=True)
    save(acl, "06-dialogo-de-acl")
    acl.close()

    window.job["context"].update(aclAccepted=review["fingerprint"],
                                 original={"mode": "Proceso", "mysqlVersion": f"{VALIDATION.mysql}.13",
                                           "manifestVersion": BASE_VERSION, "manifestSchema": BASE_SCHEMA})
    window.job.update(stage="verificar", status="PREPARADA")
    window.render()
    save(window, "07-lista-para-parada")
    stop = Confirm(window, "detener", "SIMULACION", "")
    stop.reference.setText("VAL-SIMULACION")
    save(stop, "08-confirmacion-de-parada")
    stop.findChild(QCheckBox).setChecked(True)
    save(stop, "08b-parada-confirmable")
    stop.close()

    window.job.update(stage="ensayar", status="ENSAYADA")
    window.job["context"].update(
        window={"reference": "VAL-SIMULACION"}, backupManifest="4c38295aa821d63f" + "f" * 48,
        restoreSchema="siger_a_restore_20261201152315_ff37aa", documentsVerified=12)
    window.events = [
        {"timestamp": "2026-12-01T18:22:00Z", "kind": "RESPALDO", "detail": "Respaldo coherente e integridad verificada."},
        {"timestamp": "2026-12-01T18:23:15Z", "kind": "RESTAURACION", "detail": "Ensayo conforme · 12 documentos verificados."},
    ]
    window.render()
    save(window, "09-evidencias")
    window.tabs.setCurrentIndex(1)
    save(window, "10-consola")
    window.tabs.setCurrentIndex(0)
    window.job.update(stage="arrancar", status="COMPLETA")
    window.job["context"].update(promoted={"journal": "PENDING_START"},
                                 final={"journal": "COMPLETE", "health": "UP", "dbSchema": A07.schema})
    window.render()
    save(window, "11-resultado")
    window.owner = False
    window.close()


def main():
    parser = ArgumentParser()
    parser.add_argument("--icon", type=Path)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    app = QApplication([])
    QFontDatabase.addApplicationFont(str(Path(os.environ["SystemRoot"]) / "Fonts/consola.ttf"))
    fonts = configure(app)
    if "Cabin" not in fonts:
        raise RuntimeError(f"Qt no cargó Cabin: {fonts!r}")
    if args.icon:
        save_icon(args.icon)
    if args.screenshots:
        screenshots(app, args.screenshots)
        print(f"Capturas de widgets Qt · {app.platformName()} · fuente {app.font().family()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
