import subprocess
import sys
import time

import pytest

from siger_updater.contracts import Blocked
from siger_updater.operations import shell51
from siger_updater.powershell import Adapter, _captured_lines


def test_adapter_validates_machine_result_and_filters_raw(tmp_path):
    script = tmp_path / "Probe.ps1"
    script.write_text(
        "param([string]$Root)\n"
        "Write-Output 'SENTINELA no apta para registro'\n"
        "Write-Output 'SIGER_UPDATER_FACTS:{\"ok\":true}'\n", encoding="ascii")
    (tmp_path / "temp").mkdir()
    output = []
    engine = shell51()
    adapter = Adapter(engine, None, tmp_path, tmp_path, lambda *args: output.append(args))
    assert adapter.invoke(script, result="probe") == {"ok": True}
    assert "SENTINELA" not in repr(output)
    assert any("Código 0" in line[1] for line in output)


@pytest.mark.parametrize("body", [
    "Write-Output 'sin resultado'\nexit 0",
    "Write-Output 'SIGER_UPDATER_FACTS:{\"ok\":true,\"ok\":false}'\nexit 0",
    "Write-Output 'SIGER_UPDATER_FACTS:{\"ok\":true}'\nWrite-Output 'SIGER_UPDATER_FACTS:{\"ok\":true}'",
    "Write-Output 'SIGER_UPDATER_FACTS:{\"ok\":true}'\nexit 2",
])
def test_adapter_success_code_is_not_enough(tmp_path, body):
    script = tmp_path / "Custom.ps1"
    script.write_text("param([string]$Root)\n" + body, encoding="ascii")
    (tmp_path / "temp").mkdir()
    adapter = Adapter(shell51(), None, tmp_path, tmp_path, lambda *_: None)
    with pytest.raises(Blocked):
        adapter.invoke(script, result="probe")


def test_capture_returns_when_grandchild_keeps_stdout_open():
    code = ("import subprocess,sys; "
            "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(4)'], stdout=sys.stdout); "
            "print('fin', flush=True)")
    with subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE) as child:
        start = time.monotonic()
        assert list(_captured_lines(child)) == [b"fin\r"]
        assert time.monotonic() - start < 3
