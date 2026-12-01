"""Invocación acotada de PowerShell y filtrado de diagnóstico."""

import os
import msvcrt
from pathlib import Path
import subprocess
import time

import pywintypes
import win32api
import win32pipe

from .contracts import require
from .files import json_object, local_path

DATA = Path(__file__).parent / "data"

MESSAGES = {
    "Stop.ps1": (),
    "Backup.ps1": ("Respaldo coherente e integridad verificada.",),
    "Restore-Check.ps1": ("Restauracion comprobada en ",),
    "Update.ps1": ("Candidata migrada y seleccionada.",),
    "Start.ps1": ("SIGER 0.9.1 disponible; esquema 26.",),
}
FACTS = "SIGER_UPDATER_FACTS:"
DIAGNOSTICS = (
    ("Dump incompleto.", "MySQL no generó un dump completo."),
    ("Restore SQL fallido", "La importación del esquema de ensayo falló."),
    ("Original restaurado no coincide con SQL", "Un original restaurado difiere del inventario SQL."),
    ("Fallo la migracion.", "La migración oficial falló. Conserva el diario y el respaldo."),
    ("No se acredito salud HTTPS", "El arranque no acreditó HTTPS, versión y esquema."),
    ("Arranque bloqueado por actualizacion", "El bloqueo oficial de actualización impidió el arranque."),
)


def child_environment(temp, engine):
    allowed = {
        "ALLUSERSPROFILE", "APPDATA", "COMPUTERNAME", "HOMEDRIVE", "HOMEPATH", "LOCALAPPDATA",
        "NUMBER_OF_PROCESSORS", "OS", "PROCESSOR_ARCHITECTURE", "PROCESSOR_IDENTIFIER",
        "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "SYSTEMDRIVE", "SYSTEMROOT",
        "USERDOMAIN", "USERNAME", "USERPROFILE", "WINDIR",
    }
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    system = Path(win32api.GetWindowsDirectory())
    modules = system / "System32/WindowsPowerShell/v1.0/Modules"
    env.update({
        "PATH": os.pathsep.join(str(path) for path in (system / "System32", system,
                                                     system / "System32/WindowsPowerShell/v1.0")),
        "SYSTEMROOT": str(system), "WINDIR": str(system),
        "COMSPEC": str(system / "System32/cmd.exe"),
        "TEMP": str(temp), "TMP": str(temp),
        "POWERSHELL_UPDATECHECK": "Off", "POWERSHELL_TELEMETRY_OPTOUT": "1",
        "PSModuleAnalysisCachePath": str(temp / (engine.name + ".module-cache")),
        "PSModulePath": os.pathsep.join(dict.fromkeys((str(engine.parent / "Modules"), str(modules)))),
    })
    return env


def _decode(raw):
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    return raw.decode("utf-8", errors="replace")


def _captured_lines(child):
    # Start.ps1 puede dejar Java activo. La finalización se basa en el handle
    # del intérprete y los bytes disponibles, no en un EOF heredado por Java.
    handle = msvcrt.get_osfhandle(child.stdout.fileno())
    pending = b""
    dropping = False
    while True:
        try:
            _, ready, _ = win32pipe.PeekNamedPipe(handle, 0)
        except pywintypes.error as error:
            if error.winerror not in {109, 232}:
                raise
            break
        if not ready:
            if child.poll() is not None:
                break
            time.sleep(0.05)
            continue
        parts = (pending + os.read(child.stdout.fileno(), min(ready, 16384))).split(b"\n")
        pending = parts.pop()
        for line in parts:
            yield b"" if dropping or len(line) > 32768 else line
            dropping = False
        if len(pending) > 32768:
            dropping = True
            pending = b""
    if pending:
        yield b"" if dropping else pending


class Adapter:
    def __init__(self, ps51, ps7, root, directory, log):
        self.ps51 = ps51
        self.ps7 = ps7
        self.root = root
        self.directory = directory
        self.temp = directory / "temp"
        self.log = log

    def private_client(self):
        root = self.temp / "client"
        for name in ("tmp", "mysql/data"):
            local_path(root / name, exists=False).mkdir(parents=True, exist_ok=True)
        require(not any((root / "tmp").glob("client-*.cnf")),
                "Hay un temporal privado de MySQL pendiente de revisión en la custodia del actualizador.")
        if (root / "mysql/data/ca.pem").exists():
            local_path(root / "mysql/data/ca.pem")
        return root

    def invoke(self, script, *args, engine=None, result=None, before_spawn=None, label=None):
        require(script.is_file(), "Falta el script verificado de la etapa.")
        interpreter = engine or self.ps51
        argv = [str(interpreter), "-NoLogo", "-NoProfile", "-NonInteractive",
                "-ExecutionPolicy", "Bypass", "-File", str(script), "-Root", str(self.root),
                *(str(value) for value in args)]
        name = label or script.name
        self.log("LANZAMIENTO", f"{name} · {('PowerShell 7 portable' if engine else 'Windows PowerShell 5.1')}.")
        if before_spawn:
            before_spawn()
        start_time = time.monotonic()
        with subprocess.Popen(argv, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, cwd=self.directory,
                              env=child_environment(self.temp, interpreter), creationflags=subprocess.CREATE_NO_WINDOW) as child:
            self.log("PROCESO", f"PID de PowerShell {child.pid}.")
            data, suppressed = [], 0
            saw_force = invalid = False
            for raw in _captured_lines(child):
                line = _decode(raw).strip()
                candidate = (line[len(FACTS):] if result == "probe" and line.startswith(FACTS) else
                             line if result == "identity" and line.startswith("{") and line.endswith("}") else None)
                if candidate is not None:
                    try:
                        if data:
                            invalid = True
                        else:
                            data.append(json_object(candidate))
                    except Exception:
                        invalid = True
                elif any(line.startswith(value) for value in MESSAGES.get(name, ())):
                    safe = next(value for value in MESSAGES[name] if line.startswith(value))
                    self.log("CONSOLA", safe.strip())
                elif line and ("No termino en el plazo" in line or "se detiene el proceso" in line):
                    saw_force = True
                else:
                    detail = next((message for key, message in DIAGNOSTICS if key in line), None)
                    if detail:
                        self.log("DIAGNOSTICO", detail)
                    else:
                        suppressed += 1
            code = child.wait()
        self.log("SALIDA", f"Código {code}. Duración {time.monotonic() - start_time:.1f} s. "
                            f"Líneas fuera del catálogo {suppressed}.")
        require(code == 0, f"{name} terminó con código {code}. Consulta los logs privados de SIGER.")
        require(not saw_force, "SIGER excedió el plazo de parada ordenada. Revisa el estado antes de continuar.")
        if result:
            require(not invalid and len(data) == 1, "La sonda no devolvió un único resultado estructurado válido.")
            return data[0]
        return None

    def status(self, official, restore_schema=None):
        options = ["-RestoreSchema", restore_schema] if restore_schema else []
        return self.invoke(DATA / "Probe.ps1", "-Official", official, "-ClientRoot", self.private_client(),
                           *options, result="probe")

    def official(self, script, *args, engine=None, before_spawn=None):
        return self.invoke(DATA / "Run-Official.ps1", "-Official", script.parent,
                           "-ClientRoot", self.private_client(), "-Operation", script.stem, *args,
                           engine=engine, before_spawn=before_spawn, label=script.name)

    def backup_facts(self, official, directory):
        return self.invoke(DATA / "Probe.ps1", "-Official", official, "-Operation", "Backup",
                           "-BackupDirectory", directory, result="probe")
