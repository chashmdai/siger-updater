"""Catálogo protegido de entregas oficiales, acreditadas por SHA-256 y su registro de entrega."""

from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import uuid

import pywintypes
import win32api
import win32con
import win32file
import win32security as sec

from .contracts import A07, BASE_JARS, RECORD, Release, check_release, require, version_key
from .files import digest, inspect_release, local_path, read_json
from .runtime import OPERATING_SYSTEM, assert_acl, current_identity, native_handle

CATALOG = Path(r"D:\Operaciones-SIGER\Catalogo\entregas.json")
FORMAT = "SIGER-UPDATER-CATALOGO-1"
FIELDS = tuple(Release.__dataclass_fields__)
# Administradores y SYSTEM escriben; los usuarios sólo leen. Igual que la distribución protegida.
PROTECTED = "O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;0x1200a9;;;BU)"


def _document(path):
    if not path.exists():
        return {"format": FORMAT, "releases": []}
    assert_acl(path, OPERATING_SYSTEM, ancestors=True)
    data = read_json(path, limit=1_048_576)
    require(data.get("format") == FORMAT and isinstance(data.get("releases"), list) and len(data["releases"]) <= 200,
            "El catálogo de entregas tiene un formato no reconocido.")
    return data


def _release(item):
    require(isinstance(item, dict), "Una entrega del catálogo es inválida.")
    return check_release(Release(**{name: item.get(name) for name in FIELDS}))


def trusted(path=CATALOG):
    """Entregas acreditadas (A07 y las registradas) y la huella del catálogo, o None si aún no existe."""
    data = _document(path)
    releases = (A07, *(_release(item) for item in data["releases"]))
    names = [release.zip_name.casefold() for release in releases]
    hashes = [release.zip_hash for release in releases]
    require(len(set(names)) == len(names) and len(set(hashes)) == len(hashes), "El catálogo repite una entrega.")
    return releases, digest(path) if path.exists() else None


def find(name, releases):
    return next((release for release in releases if release.zip_name.casefold() == str(name).casefold()), None)


def resolve(stored, releases):
    """La entrega registrada en el diario debe seguir acreditada por el binario o el catálogo protegido."""
    require(isinstance(stored, dict), "La ejecución no registra su entrega.")
    release = _release(stored)
    require(release in releases, "La entrega de esta ejecución ya no está acreditada en el catálogo.")
    return release


def require_upgrade(release, version, schema, jar_hash, releases):
    known = dict(BASE_JARS)
    known.update({item.jar_hash: (item.version, item.schema) for item in releases})
    require(known.get(jar_hash) == (version, schema),
            "El JAR instalado no corresponde a una entrega acreditada por el catálogo.")
    require(version_key(release.version) > version_key(version) and release.schema >= schema,
            f"La entrega {release.record} ({release.version}) no es posterior a la instalada ({version}).")


def known_jars(releases):
    return set(BASE_JARS) | {release.jar_hash for release in releases}


def elevated():
    token = sec.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    with native_handle(token):
        return bool(sec.GetTokenInformation(token, sec.TokenElevation))


def _protected_directory(folder):
    assert_acl(folder.parent, OPERATING_SYSTEM, ancestors=True)
    local_path(folder, exists=False)
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = sec.ConvertStringSecurityDescriptorToSecurityDescriptor(PROTECTED, 1)
    win32file.CreateDirectory(str(folder), attributes)


def register(source, declared_hash, record, path=CATALOG):
    """Incorpora una entrega cotejada por un administrador. Sólo agrega; nunca reemplaza una entrada."""
    _, account, admin = current_identity()
    require(admin and elevated(), "El registro de entregas requiere una sesión administrativa elevada.")
    record = record.strip() if isinstance(record, str) else ""
    require(RECORD.fullmatch(record), "Indica la referencia del registro oficial de entrega.")
    facts = inspect_release(source)
    require(isinstance(declared_hash, str) and declared_hash.strip().lower() == facts["zip_hash"],
            "La huella SHA-256 del registro oficial no coincide con el ZIP.")
    release = check_release(Release(record=record, **facts))
    releases, _ = trusted(path)
    require(not any(item.zip_name.casefold() == release.zip_name.casefold() or item.zip_hash == release.zip_hash
                    for item in releases), "La entrega ya está registrada en el catálogo.")
    if not path.parent.exists():
        _protected_directory(path.parent)
    assert_acl(path.parent, OPERATING_SYSTEM, ancestors=True)
    data = _document(path)
    entry = {**asdict(release), "registeredUtc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "registeredBy": account}
    data["releases"].append(entry)
    temporary = path.parent / f"entregas-{uuid.uuid4().hex}.tmp"
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
    try:
        assert_acl(temporary, OPERATING_SYSTEM)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()
    assert_acl(path, OPERATING_SYSTEM, ancestors=True)
    require(release in trusted(path)[0], "El catálogo no confirmó la entrega registrada.")
    return release
