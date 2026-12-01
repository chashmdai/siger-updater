import json
from pathlib import Path
import subprocess
import sys

import pytest

from siger_updater import operations
from siger_updater.contracts import Blocked, PRODUCTION, VALIDATION


def test_production_rejected_before_installation_or_paths(monkeypatch):
    monkeypatch.setattr(operations, "facts_for_operator", lambda: (PRODUCTION, "sid", "account", True))

    def unexpected():
        pytest.fail("El perfil de producción pasó al acceso operativo.")

    monkeypatch.setattr(operations, "installation_root", unexpected)
    with pytest.raises(Blocked, match="Solo se admite validación"):
        operations.execute("actualizar", job_id="a" * 32, confirmation="a" * 32)


def test_wrong_owner_rejected_before_path_access(monkeypatch):
    monkeypatch.setattr(operations, "facts_for_operator", lambda: (VALIDATION, "sid", "otro", False))
    with pytest.raises(Blocked, match="cuenta propietaria"):
        operations.execute("detener", job_id="a" * 32, confirmation="a" * 32)


def test_detached_supervisor_survives_parent_exit(tmp_path):
    signal = tmp_path / "resultado.json"
    parent = tmp_path / "parent.py"
    child = tmp_path / "child.py"
    child.write_text("import pathlib,sys,time; time.sleep(0.7); pathlib.Path(sys.argv[1]).write_text('{\"conforme\":true}')",
                     encoding="ascii")
    parent.write_text(
        "import subprocess,sys\n"
        "subprocess.Popen([sys.executable,sys.argv[1],sys.argv[2]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, "
        "stderr=subprocess.DEVNULL, creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP)\n",
        encoding="ascii")
    subprocess.run([sys.executable, parent, child, signal], check=True, timeout=6)
    from time import monotonic, sleep
    deadline = monotonic() + 5
    while not signal.exists() and monotonic() < deadline:
        sleep(0.05)
    assert json.loads(signal.read_text(encoding="ascii")) == {"conforme": True}
