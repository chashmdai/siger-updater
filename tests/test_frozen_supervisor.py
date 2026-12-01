"""Regresión 1.0.2: «El supervisor se bloqueó (ModuleNotFoundError)» al inspeccionar paquete e instancia.

pywintypes importa win32timezone desde código C al crear la fecha de GetProcessTimes. PyInstaller sólo empaqueta
lo que su análisis estático ve, de modo que el supervisor congelado fallaba en process_stamp() durante «preparar».
"""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import launcher
from siger_updater import supervisor
from siger_updater.contracts import Blocked
from siger_updater.files import read_json
from siger_updater.runtime import create_private, current_identity

ROOT = Path(__file__).resolve().parents[1]

# Simula el ejecutable congelado. PyInstaller recorre el bytecode y sólo ve sentencias import. Tras cargar el
# lanzador y el supervisor, toda importación nueva que no provenga de una sentencia import (por ejemplo, la de
# win32timezone desde el código C de pywintypes) falla como en 1.0.2.
FROZEN_IMPORTS = r"""
import dis, importlib.abc, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import launcher
from siger_updater import supervisor
from siger_updater.operations import execute, facts_for_operator, root_access
available = set(sys.modules)

def import_statement():
    frame = sys._getframe(2)
    while frame is not None and frame.f_code.co_filename.startswith("<frozen importlib"):
        frame = frame.f_back
    if frame is None:
        return False
    return any(item.offset == frame.f_lasti and item.opname == "IMPORT_NAME"
               for item in dis.get_instructions(frame.f_code))

class StaticInventory(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name not in available and not import_statement():
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return None

sys.meta_path.insert(0, StaticInventory())
sys.exit(supervisor.check_child(Path(sys.argv[2]), sys.argv[3]))
"""


def _private(tmp_path, name):
    sid, _, _ = current_identity()
    folder = tmp_path / name
    create_private(folder, sid)
    return folder


def test_preparation_native_path_needs_no_import_hidden_from_pyinstaller(tmp_path):
    folder = _private(tmp_path, "inventario")
    request = "b" * 32
    result = subprocess.run([sys.executable, "-I", "-c", FROZEN_IMPORTS, str(ROOT), str(folder), request],
                            cwd=ROOT, timeout=60, check=False)
    answer = read_json(folder / f"respuesta-{request}.json")
    assert "Módulo ausente" not in answer["aviso"], answer["aviso"]
    assert result.returncode == 0 and answer["codigo"] == 0, answer["aviso"]


def test_runtime_imports_win32timezone_eagerly():
    program = "import sys; import siger_updater.runtime; sys.exit(0 if 'win32timezone' in sys.modules else 1)"
    assert subprocess.run([sys.executable, "-c", program], cwd=ROOT, timeout=60).returncode == 0


def test_supervisor_check_exchanges_request_and_response(tmp_path):
    folder = tmp_path / "comprobacion"
    assert supervisor.check(folder) == 0
    result = read_json(folder / "resultado.json")
    assert result["conforme"] and result["eventos"] == supervisor.CHECK_EVENTS
    answer = read_json(folder / f"respuesta-{result['solicitud']}.json")
    assert answer["codigo"] == 0 and answer["aviso"].startswith("Supervisor conforme")


def test_check_child_reports_missing_module_name(tmp_path, monkeypatch):
    folder = _private(tmp_path, "ausente")

    def missing():
        raise ModuleNotFoundError("No module named 'win32timezone'", name="win32timezone")

    monkeypatch.setattr(supervisor, "process_stamp", missing)
    assert supervisor.check_child(folder, "c" * 32) == 2
    answer = read_json(folder / f"respuesta-{'c' * 32}.json")
    assert answer["aviso"] == "El supervisor se bloqueó (ModuleNotFoundError). Módulo ausente: win32timezone."


def test_worker_failure_notice_is_unchanged():
    assert supervisor.failure_notice(ModuleNotFoundError("x")) == "El supervisor se bloqueó (ModuleNotFoundError)."
    assert supervisor.failure_notice(Blocked("Detalle.")) == "Detalle."


@pytest.mark.parametrize("extra", [
    ["--comprobar-supervisor", r"D:\x", "--worker", "preparar"],
    ["--comprobar-supervisor", r"D:\x", "--request", "a" * 32],
    ["--comprobar-supervisor-hijo", r"D:\x"],
    ["--comprobar-supervisor-hijo", r"D:\x", "--request", "a" * 32, "--job", "a" * 32],
    ["--comprobar-supervisor", r"D:\x", "--comprobar-supervisor-hijo", r"D:\x", "--request", "a" * 32],
])
def test_supervisor_check_rejects_operational_arguments(monkeypatch, extra):
    monkeypatch.setattr(sys, "argv", ["SIGER Updater", *extra])
    monkeypatch.setattr(supervisor, "check", lambda _: pytest.fail("Se aceptó una combinación prohibida."))
    monkeypatch.setattr(supervisor, "check_child", lambda *_: pytest.fail("Se aceptó una combinación prohibida."))
    with pytest.raises(SystemExit) as stop:
        launcher.main()
    assert stop.value.code == 2


@pytest.mark.skipif(not os.environ.get("SIGER_UPDATER_DIST"), reason="Define SIGER_UPDATER_DIST con la distribución.")
def test_frozen_executable_starts_its_supervisor(tmp_path):
    executable = Path(os.environ["SIGER_UPDATER_DIST"]) / "SIGER Updater.exe"
    folder = tmp_path / "congelado"
    process = subprocess.run([executable, "--comprobar-supervisor", folder], cwd=executable.parent,
                             timeout=180, check=False)
    result = read_json(folder / "resultado.json")
    assert process.returncode == 0 and result["conforme"] and result["congelado"], json.dumps(result)
    assert result["pidRegistrado"] == result["pidSupervisor"]
