"""Identidad, ACL, exclusión mutua y política local de ejecución."""

from contextlib import contextmanager
from pathlib import Path
import ctypes
import os
import sys
import winreg

import pywintypes
import win32api
import win32con
import win32event
import win32file
import win32process
import win32security as sec
# pywintypes importa win32timezone desde código C al crear fechas con zona (GetProcessTimes).
# PyInstaller no ve esa importación; sin ella el supervisor congelado falla en process_stamp().
import win32timezone  # noqa: F401
import win32ts

from . import VERSION
from .contracts import Blocked, PROFILES, require, same_path, SHA256
from .files import digest, local_path, read_json

ADMIN = "S-1-5-32-544"
SYSTEM = "S-1-5-18"
TRUSTED_INSTALLER = "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"
OPERATING_SYSTEM = {ADMIN, SYSTEM, TRUSTED_INSTALLER}
WRITE = 0x500D0156  # DELETE, WRITE_DAC/OWNER, GENERIC_WRITE/ALL, datos, EA y atributos
DELETE_OR_REASSIGN = 0x100D0040
INHERIT_ONLY = 0x08
WORK_ROOT = Path(r"D:\SIGER-Updater-Datos")
INSTALL_ROOT = Path(r"D:\Operaciones-SIGER") / f"Updater-{VERSION}"


def sid_text(sid):
    return sec.ConvertSidToStringSid(sid)


def current_identity():
    process = win32api.GetCurrentProcess()
    token = sec.OpenProcessToken(process, win32con.TOKEN_QUERY)
    with native_handle(token):
        sid = sec.GetTokenInformation(token, sec.TokenUser)[0]
        groups = sec.GetTokenInformation(token, sec.TokenGroups)
    name, domain, _ = sec.LookupAccountSid(None, sid)
    return sid_text(sid), f"{domain}\\{name}", any(sid_text(group) == ADMIN for group, _ in groups)


@contextmanager
def native_handle(handle):
    try:
        yield handle
    finally:
        handle.Close()


def account_sid(account):
    return sid_text(sec.LookupAccountName(None, account)[0])


def assert_loaded_profile(sid):
    token = sec.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    with native_handle(token):
        size = ctypes.c_ulong(32768)
        path = ctypes.create_unicode_buffer(size.value)
        userenv = ctypes.WinDLL("userenv")
        require(userenv.GetUserProfileDirectoryW(ctypes.c_void_p(int(token)), path, ctypes.byref(size)),
                "Windows no acreditó el directorio del perfil de la cuenta propietaria.")
    require(same_path(os.environ.get("USERPROFILE"), path.value), "El entorno del proceso usa un perfil distinto.")
    with winreg.OpenKey(winreg.HKEY_USERS, sid, access=winreg.KEY_READ):
        pass


def host_profile():
    host = win32api.GetComputerName().upper()
    return next((profile for profile in PROFILES if profile.host == host), None)


def validation_address():
    # Formato de GetIpAddrTable de Windows. Consulta local, sin DNS ni conexiones.
    iphelper = ctypes.WinDLL("iphlpapi")
    size = ctypes.c_ulong()
    iphelper.GetIpAddrTable(None, ctypes.byref(size), False)
    buffer = ctypes.create_string_buffer(size.value)
    require(iphelper.GetIpAddrTable(buffer, ctypes.byref(size), False) == 0, "No se pudo inventariar la red local.")
    count = int.from_bytes(buffer.raw[:4], "little")
    return {".".join(str(value) for value in buffer.raw[4 + index * 24:8 + index * 24]) for index in range(count)}


def _acl(path):
    descriptor = sec.GetNamedSecurityInfo(
        str(path), sec.SE_FILE_OBJECT, sec.OWNER_SECURITY_INFORMATION | sec.DACL_SECURITY_INFORMATION
    )
    return sid_text(descriptor.GetSecurityDescriptorOwner()), descriptor.GetSecurityDescriptorDacl()


def assert_acl(path, trusted, *, private=False, ancestors=False, report=None):
    path = local_path(path)
    for index, node in enumerate((path, *path.parents) if ancestors else (path,)):
        owner, acl = _acl(node)
        require(owner in trusted and acl is not None, f"Propietario o ACL sin acreditar en {node.name or node.drive}.")
        for ace_index in range(acl.GetAceCount()):
            header, mask, *details = acl.GetAce(ace_index)
            kind, flags = header
            if flags & INHERIT_ONLY or kind == 1:
                continue
            require(kind == 0, f"ACL de tipo no admitido en {node.name or node.drive}.")
            mask_limit = DELETE_OR_REASSIGN if index else WRITE
            sid = sid_text(details[-1])
            if sid not in trusted and ((private and not index) or mask & mask_limit):
                require(report is not None, f"ACL demasiado amplia en {node.name or node.drive}.")
                report(node, sid, mask, flags)
    return path


def assert_tree(path, writers, *, private=False, report=None):
    assert_acl(path, writers, private=private, report=report)
    for current, folders, names in os.walk(path, onerror=lambda error: _raise_walk(error)):
        for name in folders + names:
            assert_acl(Path(current) / name, writers, private=private, report=report)


def _raise_walk(error):
    raise Blocked("No se pudo inventariar una carpeta protegida.") from error


def create_private(path, sid):
    local_path(path, exists=False)
    descriptor = sec.ConvertStringSecurityDescriptorToSecurityDescriptor(
        f"D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;{sid})", 1
    )
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = descriptor
    win32file.CreateDirectory(str(path), attributes)
    assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)


def installation_root():
    require(getattr(sys, "frozen", False), "Modo de desarrollo. Las operaciones requieren el ejecutable protegido.")
    root = local_path(Path(sys.executable).parent)
    require(root == INSTALL_ROOT, f"Ubica la distribución en {INSTALL_ROOT} con ACL protegidas.")
    assert_acl(root, OPERATING_SYSTEM, ancestors=True)
    return root


def verify_installation(root):
    manifest_path = assert_acl(root / "distribucion.json", OPERATING_SYSTEM)
    data = read_json(manifest_path, limit=2_000_000)
    require(data.get("format") == "SIGER-UPDATER-DIST-1" and data.get("version") == VERSION
            and data.get("powershell") == "7.7.0",
            "Formato o intérprete de la distribución no acreditado.")
    hashes = data.get("files")
    require(isinstance(hashes, dict) and 10 <= len(hashes) <= 4000, "Manifiesto de distribución inválido.")
    roots = {"SIGER Updater.exe", "_internal", "PowerShell7", "Guias"}
    require("SIGER Updater.exe" in hashes and "PowerShell7/pwsh.exe" in hashes,
            "Faltan binarios en el manifiesto de distribución.")
    actual = set()
    for top in roots:
        node = assert_acl(root / top, OPERATING_SYSTEM)
        paths = (node,) if node.is_file() else node.rglob("*")
        for path in paths:
            assert_acl(path, OPERATING_SYSTEM)
            if path.is_file():
                key = path.relative_to(root).as_posix()
                require(key in hashes and SHA256.fullmatch(str(hashes[key])) and digest(path) == hashes[key],
                        "Un componente de la distribución difiere de su huella protegida.")
                actual.add(key)
    require(actual == set(hashes), "El inventario de la distribución difiere del manifiesto.")
    return digest(manifest_path)


def lock_name(profile):
    # Validación conserva el nombre acreditado en 1.0.4: Global\SIGER-Updater-DDN-TEST-SIGER-sigervalidacion.
    require(profile is not None and profile.enabled, "Equipo sin perfil habilitado.")
    return f"Global\\SIGER-Updater-{profile.host}-{Path(profile.root).name.lower()}"


@contextmanager
def instance_lock(sid):
    descriptor = sec.ConvertStringSecurityDescriptorToSecurityDescriptor(
        f"D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;{sid})", 1
    )
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = descriptor
    handle = win32event.CreateMutex(attributes, False, lock_name(host_profile()))
    acquired = False
    try:
        status = win32event.WaitForSingleObject(handle, 0)
        require(status in {win32event.WAIT_OBJECT_0, win32event.WAIT_ABANDONED},
                "Ya existe un supervisor que controla esta instancia.")
        acquired = True
        yield status == win32event.WAIT_ABANDONED
    finally:
        if acquired:
            win32event.ReleaseMutex(handle)
        handle.Close()


def process_stamp(pid=None):
    pid = os.getpid() if pid is None else pid
    try:
        with native_handle(win32api.OpenProcess(0x1000, False, pid)) as handle:
            stamp = win32process.GetProcessTimes(handle)["CreationTime"]
            return stamp.isoformat()
    except pywintypes.error as error:
        if error.winerror in {87, 1168}:
            return None
        raise


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("fMask", ctypes.c_ulong), ("hwnd", ctypes.c_void_p),
                ("lpVerb", ctypes.c_wchar_p), ("lpFile", ctypes.c_wchar_p), ("lpParameters", ctypes.c_wchar_p),
                ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p),
                ("lpIDList", ctypes.c_void_p), ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p),
                ("dwHotKey", ctypes.c_ulong), ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]


def launch_elevated(arguments, directory):
    """Pide a Windows (UAC) una autorización administrativa para el propio ejecutable. Devuelve su handle."""
    import subprocess
    info = _ShellExecuteInfo(cbSize=ctypes.sizeof(_ShellExecuteInfo), fMask=0x40 | 0x100, lpVerb="runas",
                             lpFile=sys.executable, lpParameters=subprocess.list2cmdline(arguments),
                             lpDirectory=str(directory), nShow=1)
    if not ctypes.WinDLL("shell32", use_last_error=True).ShellExecuteExW(ctypes.byref(info)):
        error = ctypes.get_last_error()
        require(error != 1223, "Se canceló la autorización administrativa.")
        raise Blocked("Windows no inició el registro con autorización administrativa.")
    require(info.hProcess, "Windows no entregó el proceso del registro.")
    return info.hProcess


def process_result(handle):
    """None mientras el proceso sigue activo; su código de salida cuando termina (y cierra el handle)."""
    if win32event.WaitForSingleObject(handle, 0) != win32event.WAIT_OBJECT_0:
        return None
    code = win32process.GetExitCodeProcess(handle)
    win32api.CloseHandle(handle)
    return code


def session_id():
    return win32ts.ProcessIdToSessionId(os.getpid())


def session_state(session):
    try:
        status = win32ts.WTSQuerySessionInformation(None, session, win32ts.WTSConnectState)
        return {0: "activa", 4: "desconectada", 5: "inactiva", 6: "en escucha",
                7: "restablecida", 8: "caída", 9: "en inicio"}.get(status, "indeterminada")
    except pywintypes.error:
        return "no observable"


def boot_marker():
    # Marca del arranque del kernel en unidades de 100 ns.
    buffer = (ctypes.c_longlong * 8)()
    result = ctypes.WinDLL("ntdll").NtQuerySystemInformation(3, buffer, 48, None)
    require(result == 0 and buffer[0] > 0, "Windows no permitió identificar el arranque actual.")
    return str(buffer[0])
