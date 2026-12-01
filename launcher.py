"""Punto de entrada para escritorio y supervisor."""

import argparse
import os
from pathlib import Path
import re
import sys

# Los plugins Qt se resuelven desde la distribución.
for name in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QT_QPA_PLATFORM", "QT_DEBUG_PLUGINS",
             "QML2_IMPORT_PATH", "QML_IMPORT_PATH", "QT_QPA_GENERIC_PLUGINS"):
    if getattr(sys, "frozen", False):
        os.environ.pop(name, None)

from siger_updater import VERSION


def worker(args):
    from siger_updater.contracts import require
    from siger_updater.operations import execute, facts_for_operator, root_access
    from siger_updater.supervisor import failure_notice, write_receipt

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
        notice = failure_notice(error)
        code = 2
    if root is not None:
        write_receipt(root, args.request, code, notice, sid)
    return code


def supervisor_check(parser, args):
    """Comprobación del supervisor congelado. Nunca abre la custodia, la instancia ni el mutex operativo."""
    child = args.comprobar_supervisor_hijo
    others = (args.comprobar_interfaz, args.auth_handoff, args.worker, args.source, args.job, args.confirm,
              args.acl_confirm, args.reference, args.window_end)
    if (any(value not in (None, False) for value in others) or (args.comprobar_supervisor and child)
            or bool(args.request) != bool(child)):
        parser.error("Combinación no admitida para la comprobación del supervisor.")
    from siger_updater import supervisor
    if child:
        return supervisor.check_child(child, args.request)
    return supervisor.check(args.comprobar_supervisor)


def main():
    parser = argparse.ArgumentParser(prog="SIGER Updater")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--comprobar-interfaz", action="store_true")
    parser.add_argument("--comprobar-supervisor", type=Path)
    parser.add_argument("--comprobar-supervisor-hijo", type=Path)
    parser.add_argument("--registrar-entrega", type=Path)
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
    if args.registrar_entrega:
        others = vars(args).copy()
        others.pop("registrar_entrega")
        if any(value not in (None, False) for value in others.values()):
            parser.error("El registro de entregas no admite otros argumentos.")
        from siger_updater.ui import enroll
        return enroll(args.registrar_entrega)
    if args.comprobar_supervisor or args.comprobar_supervisor_hijo:
        return supervisor_check(parser, args)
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
