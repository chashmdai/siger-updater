import subprocess
import sys
import time

import pytest

from siger_updater.contracts import Blocked
from siger_updater.operations import shell51
from siger_updater.powershell import DATA, PATHEXT, Adapter, _captured_lines, child_environment, safe_detail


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


def _adapter(tmp_path, log=None):
    (tmp_path / "temp").mkdir(exist_ok=True)
    return Adapter(shell51(), None, tmp_path, tmp_path, log or (lambda *_: None))


def test_native_executable_in_pipeline_runs_under_adapter_environment(tmp_path):
    # Regresión 1.0.3: Require-Java25 ejecuta `& java.exe --version | Out-String`. Sin PATHEXT, Windows PowerShell trata
    # el .exe como documento y Probe.ps1 terminaba con código 1 (CantActivateDocumentInPipeline).
    script = tmp_path / "Pipeline.ps1"
    script.write_text(
        "param([string]$Root)\n$ErrorActionPreference='Stop'\n"
        "$v=(& (Join-Path $env:SystemRoot 'System32\\whoami.exe') | Out-String)\n"
        "if(-not $v){throw 'sin salida'}\nWrite-Output 'SIGER_UPDATER_FACTS:{\"ok\":true}'\n", encoding="ascii")
    assert _adapter(tmp_path).invoke(script, result="probe") == {"ok": True}


def test_pathext_is_fixed_and_not_inherited(tmp_path, monkeypatch):
    monkeypatch.setenv("PATHEXT", ".PS1;.EVIL")
    env = child_environment(tmp_path, shell51())
    assert env["PATHEXT"] == PATHEXT and ".EXE" in env["PATHEXT"].split(";") and ".EVIL" not in env["PATHEXT"]


@pytest.mark.parametrize("wrapper, official, extra", [
    ("Probe.ps1", "Environment.ps1", []),
    ("Run-Official.ps1", "Stop.ps1", ["-ClientRoot", "{client}", "-Operation", "Stop"]),
])
def test_wrapper_reports_safe_technical_error(tmp_path, wrapper, official, extra):
    folder = tmp_path / "oficial"
    folder.mkdir()
    (folder / official).write_text("throw 'Falla sintetica de la etapa. password=abc123'\n", encoding="ascii")
    (folder / "Common.ps1").write_text("", encoding="ascii")
    events = []
    adapter = _adapter(tmp_path, lambda kind, detail: events.append((kind, detail)))
    client = tmp_path / "temp" / "cliente"
    arguments = ["-Official", folder, *[str(client) if value == "{client}" else value for value in extra]]
    with pytest.raises(Blocked) as error:
        adapter.invoke(DATA / wrapper, *arguments, result="probe" if wrapper == "Probe.ps1" else None)
    message = str(error.value)
    assert message.startswith(f"{wrapper} terminó con código 1 · {official}:1 · Falla sintetica de la etapa.")
    assert "password=[omitido]" in message and "abc123" not in message and "abc123" not in repr(events)
    assert ("DIAGNOSTICO", f"PowerShell · {message.split(' · ', 1)[1]}") in events


def test_verify_targets_reports_safe_technical_error(tmp_path):
    adapter = _adapter(tmp_path)
    missing = tmp_path / "no-existe"
    with pytest.raises(Blocked, match=r"Verify-Targets\.ps1 terminó con código 1 · Verify-Targets\.ps1:\d+ · "):
        adapter.invoke(DATA / "Verify-Targets.ps1", "-JavaHome", missing, "-MySqlHome", missing)


def test_script_without_trap_reports_error_identifier(tmp_path):
    script = tmp_path / "Oficial.ps1"
    script.write_text("param([string]$Root)\n$ErrorActionPreference='Stop'\nGet-Item -LiteralPath (Join-Path $Root 'x')\n",
                      encoding="ascii")
    with pytest.raises(Blocked, match=r"Oficial\.ps1 terminó con código 1 · PathNotFound,"):
        _adapter(tmp_path).invoke(script)


def test_safe_detail_keeps_one_short_line():
    text = safe_detail("Linea\x1b[31m uno\r\nclave: s3cr3t token=abc " + "x" * 400)
    assert "\n" not in text and "\x1b" not in text and "s3cr3t" not in text and "abc " not in text
    assert len(text) <= 300 and text.endswith("…")
