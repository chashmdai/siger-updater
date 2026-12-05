import os
from pathlib import Path
import subprocess
import sys
import uuid
import zipfile

import pytest

from siger_updater.contracts import A07, Blocked, ZIP_NAME
from siger_updater.files import _index, json_object, local_path, stage_zip, verify_release
from siger_updater.runtime import (
    OPERATING_SYSTEM, assert_acl, assert_loaded_profile, boot_marker, create_private,
    current_identity, instance_lock, native_handle, process_stamp, session_id,
)
import win32event


def test_json_discards_duplicate_keys():
    with pytest.raises(Blocked):
        json_object('{"completed":true,"completed":false}')


@pytest.mark.parametrize("name", [
    "../escape", "file/../../outside", "C:/absolute", "UNC//bad", "file.txt:stream",
    "con.txt", "suffix. ", r"dir\escape", "shell?.ps1",
])
def test_malformed_zip_paths(tmp_path, name):
    path = tmp_path / "abnormal.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(A07.root + "/" + name, b"x")
    with zipfile.ZipFile(path) as archive, pytest.raises(Blocked):
        _index(archive, A07.root, A07.files)


def test_win_case_collision(tmp_path):
    path = tmp_path / "case.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(A07.root + "/Path", b"x")
        archive.writestr(A07.root + "/path", b"x")
    with zipfile.ZipFile(path) as archive, pytest.raises(Blocked, match="colisionan"):
        _index(archive, A07.root, A07.files)


def test_zip_real_staging_and_tamper(tmp_path):
    path = Path(r"C:\sigera\release") / ZIP_NAME
    if not path.is_file():
        pytest.skip("No está disponible la fuente A07 del laboratorio.")
    release, expected = stage_zip(path, tmp_path, A07)
    actual, checks = verify_release(tmp_path, A07)
    assert len(expected) == 550 and len(checks) == 551
    assert actual == release
    with (release / "manifest.json").open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(Blocked):
        verify_release(tmp_path, A07)


def test_windows_identity_profile_and_process_handles():
    sid, account, admin = current_identity()
    assert sid.startswith("S-1-") and "\\" in account and isinstance(admin, bool)
    assert_loaded_profile(sid)
    assert boot_marker().isdigit()
    assert process_stamp() == process_stamp(os.getpid())
    assert isinstance(session_id(), int)


def test_acl_private_and_unconfined_paths(tmp_path):
    sid, _, _ = current_identity()
    safe = tmp_path / "protegida"
    create_private(safe, sid)
    assert_acl(safe, OPERATING_SYSTEM | {sid}, private=True)
    with pytest.raises(Blocked):
        assert_acl(safe, OPERATING_SYSTEM, private=True)
    with pytest.raises(Blocked):
        local_path(Path(r"C:\Windows\System32"))
    with pytest.raises(Blocked):
        local_path(Path(r"D:\siger-updater\..\outside"))
    public = tmp_path / "susceptible"
    public.mkdir()
    tool = Path(os.environ["SystemRoot"]) / "System32/icacls.exe"
    subprocess.run([tool, public, "/grant", "*S-1-5-11:(M)"], check=True, capture_output=True)
    with pytest.raises(Blocked, match="amplia"):
        assert_acl(public, OPERATING_SYSTEM | {sid}, private=True)


def test_cross_process_lock(tmp_path, monkeypatch):
    from siger_updater import runtime
    sid, _, _ = current_identity()
    instance = "Global\\SIGER-Updater-Test-" + uuid.uuid4().hex
    native = runtime.win32event.CreateMutex
    monkeypatch.setattr(runtime.win32event, "CreateMutex", lambda s, o, _: native(s, o, instance))
    program = (
        "import sys,win32event; "
        "h=win32event.OpenMutex(0x00100000,False,sys.argv[1]); "
        "sys.exit(0 if win32event.WaitForSingleObject(h,0)==258 else 3)"
    )
    with instance_lock(sid):
        result = subprocess.run([sys.executable, "-c", program, instance], check=False)
    assert result.returncode == 0
