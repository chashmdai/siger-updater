"""Punto de entrada para escritorio y supervisor."""

import argparse
import os
from pathlib import Path
import re
import sys
import uuid

# Los plugins Qt se resuelven desde la distribución.
for name in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QT_QPA_PLATFORM", "QT_DEBUG_PLUGINS",
             "QML2_IMPORT_PATH", "QML_IMPORT_PATH", "QT_QPA_GENERIC_PLUGINS"):
    if getattr(sys, "frozen", False):
        os.environ.pop(name, None)

from siger_updater import VERSION


def worker(args):
    import json
    from siger_updater.contracts import Blocked, require
    from siger_updater.operations import execute, facts_for_operator, root_access
    from siger_updater.runtime import OPERATING_SYSTEM, assert_acl

    root, sid, notice = None, "", ""
    try:
        _, sid, _, owner = facts_for_operator()
        require(owner and re.fullmatch(r"[0-9a-f]{32}", args.request or ""), "Identidad o solicitud inválida.")
        root = root_access(sid)
        messages = []
        execute(args.worker, source=args.source, job_id=args.job, confirmation=args.confirm,
                acl_confirmation=args.acl_confirm, reference=args.reference, window_end=args.window_end,
                notifier=messages.append)
        notice = " ".join(messages)
        code = 0
    except Exception as error:
        notice = str(error) if isinstance(error, Blocked) else f"El supervisor se bloqueó ({type(error).__name__})."
        code = 2
    if root is not None:
        receipt = root / f"respuesta-{args.request}.json"
        temporary = root / f"respuesta-{args.request}-{uuid.uuid4().hex}.tmp"
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump({"codigo": code, "aviso": notice}, stream, ensure_ascii=False)
        assert_acl(temporary, OPERATING_SYSTEM | {sid}, private=True)
        os.rename(temporary, receipt)
    return code


def main():
    parser = argparse.ArgumentParser(prog="SIGER Updater")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--comprobar-interfaz", action="store_true")
    parser.add_argument("--auth-handoff")
    parser.add_argument("--worker")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--job")
    parser.add_argument("--confirm")
    parser.add_argument("--request")
    parser.add_argument("--acl-confirm")
    parser.add_argument("--reference")
    parser.add_argument("--window-end")
    args = parser.parse_args()
    if args.version:
        if sys.stdout is not None:
            print(VERSION)
        return 0
    if args.worker:
        if args.auth_handoff is not None:
            parser.error("El traspaso de autenticación pertenece a la interfaz.")
        return worker(args)
    if any((args.source, args.job, args.confirm, args.request, args.acl_confirm, args.reference, args.window_end)):
        parser.error("Argumentos reservados para el supervisor.")
    from siger_updater.ui import launch
    return launch(smoke=args.comprobar_interfaz, handoff=args.auth_handoff)


if __name__ == "__main__":
    raise SystemExit(main())
