"""Observaciones de ACL y autorización de una ventana local de validación."""

from datetime import datetime, timezone
import hashlib
import json
import re

import pywintypes
import win32security as sec

from .contracts import PROFILES, require


class AclReview:
    """En validación agrupa concesiones para su aceptación. En los demás perfiles no hay informe: la ACL bloquea."""

    def __init__(self, profile):
        require(profile in PROFILES and profile.enabled, "Perfil no habilitado para revisar ACL.")
        self.accepting = profile.acl_acceptance
        self.grants = {}

    def report(self, scope):
        if not self.accepting:
            return None

        def capture(path, sid, mask, flags):
            inherited = bool(flags & 0x10)
            key = (scope, sid, mask, inherited, "" if inherited else str(path).casefold())
            self.grants.setdefault(key, set()).add(str(path))
        return capture

    def document(self):
        keys = sorted(self.grants)
        fingerprint = hashlib.sha256(json.dumps(keys, ensure_ascii=False).encode("utf-8")).hexdigest()
        entries = []
        for scope, sid, mask, inherited, anchor in keys:
            try:
                name, domain, _ = sec.LookupAccountSid(None, sec.ConvertStringSidToSid(sid))
                identity = f"{domain}\\{name}"
            except pywintypes.error:
                identity = "SID sin resolver"
            paths = sorted(self.grants[(scope, sid, mask, inherited, anchor)])
            entries.append({"scope": scope, "sid": sid, "identity": identity, "mask": f"0x{mask:08X}",
                            "inherited": inherited, "count": len(paths), "firstPath": paths[0],
                            "paths": paths})
        return {"fingerprint": fingerprint, "entries": entries}

    def require_known(self, scope, accepted):
        if not self.accepting:
            return None
        keys = {(row["scope"], row["sid"], row["mask"], row["inherited"],
                 "" if row["inherited"] else row["firstPath"].casefold()) for row in accepted["entries"]}
        def check(path, sid, mask, flags):
            inherited = bool(flags & 0x10)
            require((scope, sid, f"0x{mask:08X}", inherited, "" if inherited else str(path).casefold()) in keys,
                    "Apareció una concesión ACL fuera de las observaciones aceptadas.")
        return check


def require_acl_ack(context):
    review = context["aclReview"]
    if review["entries"]:
        require(context.get("aclAccepted") == review["fingerprint"],
                "Revisa y acepta expresamente las observaciones de ACL de esta ejecución.")


def window_record(reference, end, *, now=None):
    require(isinstance(reference, str) and re.fullmatch(r"[A-Za-z0-9._/-]{3,80}", reference),
            "La referencia de la ventana debe usar 3 a 80 caracteres: letras, números, punto, guion o barra.")
    require(isinstance(end, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", end),
            "Fecha UTC de término de ventana inválida.")
    try:
        valid_until = datetime.fromisoformat(end)
    except ValueError:
        require(False, "Fecha UTC de término de ventana inválida.")
    start = now or datetime.now(timezone.utc)
    require(start < valid_until, "La ventana de operación ya venció.")
    return {"reference": reference, "start": start.isoformat(), "end": end}


def require_window(context, *, now=None):
    window = context.get("window")
    require(window is not None, "Falta la autorización operativa de la ventana.")
    instant = now or datetime.now(timezone.utc)
    require(datetime.fromisoformat(window["start"]) <= instant < datetime.fromisoformat(window["end"]),
            "La ventana de operación ya no está vigente.")
