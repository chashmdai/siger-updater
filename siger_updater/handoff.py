"""Traspaso de interfaz mediante un evento local de Windows por intento."""

import re
import subprocess
import sys
import time
import uuid

import pywintypes
import win32api
import win32event
import win32security

from .contracts import require
from .runtime import account_sid, native_handle
from .operations import shell51

HANDOFF_TIMEOUT = 45
EVENT_MODIFY_STATE = 0x0002


def event_name(nonce):
    require(isinstance(nonce, str) and re.fullmatch(r"[0-9a-f]{32}", nonce),
            "Identificador de inicio de sesión inválido.")
    return rf"Local\SIGER-Updater-Auth-{nonce}"


def signal_ready(nonce):
    with native_handle(win32event.OpenEvent(EVENT_MODIFY_STATE, False, event_name(nonce))) as handle:
        win32event.SetEvent(handle)


class Handoff:
    def __init__(self, account, sid):
        nonce = uuid.uuid4().hex
        target = account_sid(account)
        descriptor = win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
            f"D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;{sid})(A;;0x0002;;;{target})", 1
        )
        attributes = pywintypes.SECURITY_ATTRIBUTES()
        attributes.SECURITY_DESCRIPTOR = descriptor
        self.event = win32event.CreateEvent(attributes, True, False, event_name(nonce))
        self.deadline = None
        try:
            require(win32api.GetLastError() != 183, "Ya existe una solicitud con ese identificador.")
            self.process = subprocess.Popen(
                [str(shell51().parents[2] / "runas.exe"), "/profile", f"/user:{account}",
                 subprocess.list2cmdline([sys.executable, "--auth-handoff", nonce])],
                creationflags=subprocess.CREATE_NEW_CONSOLE, shell=False,
            )
        except Exception:
            self.close()
            raise

    def poll(self):
        if win32event.WaitForSingleObject(self.event, 0) == win32event.WAIT_OBJECT_0:
            return "ready"
        result = self.process.poll()
        if result is None:
            return "prompt"
        if result != 0:
            return "failed"
        if self.deadline is None:
            self.deadline = time.monotonic() + HANDOFF_TIMEOUT
        return "failed" if time.monotonic() >= self.deadline else "loading"

    def close(self):
        self.event.Close()
