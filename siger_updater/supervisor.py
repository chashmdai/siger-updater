"""Constancias del supervisor y comprobación del supervisor desde el ejecutable congelado."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

from .approval import AclReview
from .contracts import Blocked, VALIDATION, require
from .files import local_path, read_json
from .journal import Journal, snapshot
from .operations import DATABASE, facts_for_operator, latest_notice, observed_worker
from .runtime import (
    OPERATING_SYSTEM, assert_acl, boot_marker, create_private, current_identity, process_stamp, session_id,
)

REQUEST = re.compile(r"[0-9a-f]{32}")
# Mismas banderas que usa la interfaz al iniciar el supervisor.
FLAGS = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
CHECK_TIMEOUT = 120
CHECK_EVENTS = ["CREADA", "INICIO", "COMPROBACION", "CONFORME"]


def failure_notice(error):
    return str(error) if isinstance(error, Blocked) else f"El supervisor se bloqueó ({type(error).__name__})."


def write_receipt(root, request, code, notice, sid):
    receipt = root / f"respuesta-{request}.json"
    temporary = root / f"respuesta-{request}-{uuid.uuid4().hex}.tmp"
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump({"codigo": code, "aviso": notice}, stream, ensure_ascii=False)
    assert_acl(temporary, OPERATING_SYSTEM | {sid}, private=True)
    os.rename(temporary, receipt)
    return receipt


def _command(arguments):
    if getattr(sys, "frozen", False):
        return [sys.executable, *arguments]
    return [sys.executable, str(Path(__file__).resolve().parents[1] / "launcher.py"), *arguments]


def check_child(folder, request):
    """Supervisor de comprobación. Recorre la ruta nativa de «preparar» en una carpeta privada desechable.

    No toma el mutex operativo ni abre la custodia, la instancia o el diario de actualización.
    """
    root, sid = None, None
    try:
        require(isinstance(request, str) and REQUEST.fullmatch(request), "Solicitud inválida.")
        sid, account, _ = current_identity()
        root = assert_acl(local_path(folder), OPERATING_SYSTEM | {sid}, private=True)
        path = root / DATABASE
        require(not path.exists(), "La carpeta de comprobación ya contiene un diario.")
        profile, _, _, _ = facts_for_operator()
        journal = Journal(path)
        assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
        job = uuid.uuid4().hex
        context = {"comprobacion": request, "host": profile.host if profile else None}
        # Misma llamada que «preparar» en operations.execute; aquí falló 1.0.2 congelado.
        journal.create(job, "COMPROBACION", account, sid, boot_marker(), context,
                       worker=(os.getpid(), process_stamp(), session_id()))
        current, events = snapshot(path)
        require(current and current["id"] == job and observed_worker(current),
                "El diario no reconoce al supervisor activo.")
        journal.record(job, "preparar", "COMPROBACION", latest_notice(current, events))
        review = AclReview(VALIDATION)
        review.report("Comprobación")(root, sid, 0, 0)
        require(review.document()["entries"][0]["sid"] == sid, "La revisión de ACL no resolvió la identidad.")
        journal.finish(job, "preparar", context)
        notice, code = f"Supervisor conforme · PID {os.getpid()} · diario, proceso, sesión y ACL ejercitados.", 0
    except Exception as error:
        notice, code = failure_notice(error), 2
        if isinstance(error, ModuleNotFoundError):
            notice += f" Módulo ausente: {error.name}."
    if root is not None:
        write_receipt(root, request, code, notice, sid)
    return code


def check(folder):
    """Inicia el supervisor como lo hace la interfaz y valida la respuesta que deja en la carpeta."""
    sid, _, _ = current_identity()
    root = local_path(Path(folder), exists=False)
    create_private(root, sid)
    request = uuid.uuid4().hex
    child = subprocess.Popen(
        _command(["--comprobar-supervisor-hijo", str(root), "--request", request]),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        cwd=Path(sys.executable).parent, creationflags=FLAGS,
    )
    try:
        exit_code = child.wait(CHECK_TIMEOUT)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
        exit_code = None
    result = {"formato": "SIGER-UPDATER-COMPROBACION-1", "solicitud": request, "pidSupervisor": child.pid,
              "salida": exit_code, "congelado": bool(getattr(sys, "frozen", False)), "conforme": False}
    try:
        receipt = root / f"respuesta-{request}.json"
        require(receipt.is_file(), "El supervisor terminó sin dejar constancia.")
        assert_acl(receipt, OPERATING_SYSTEM | {sid}, private=True)
        answer = read_json(receipt, limit=8192)
        result["aviso"] = answer.get("aviso")
        require(exit_code == 0 and answer.get("codigo") == 0, answer.get("aviso") or "Respuesta no conforme.")
        job, events = snapshot(root / DATABASE)
        require(job and job["status"] == "INSPECCIONADA" and job["context"].get("comprobacion") == request,
                "El diario no vincula la respuesta con la solicitud.")
        # El lanzador del entorno virtual crea un segundo proceso; el ejecutable congelado no.
        require(not result["congelado"] or job["worker_pid"] == child.pid,
                "La respuesta no proviene del supervisor iniciado.")
        require([event["kind"] for event in events] == CHECK_EVENTS, "Secuencia de eventos inesperada.")
        result.update(conforme=True, eventos=CHECK_EVENTS, pidRegistrado=job["worker_pid"])
    except Blocked as error:
        result["observacion"] = str(error)
    with (root / "resultado.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    if sys.stdout is not None:
        print(json.dumps(result, ensure_ascii=False))
    return 0 if result["conforme"] else 2
