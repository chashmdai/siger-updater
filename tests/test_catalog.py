"""Catálogo protegido de entregas y compatibilidad de un mismo ejecutable con validación y producción."""

from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import zipfile

import pytest
import pywintypes
import win32file
import win32security as sec

from siger_updater import catalog, operations, runtime
from siger_updater.contracts import A07, CONTRACT_SCRIPTS, PRODUCTION, SOURCE_JAR_HASH, VALIDATION, Blocked, Release
from siger_updater.files import inspect_release, stage_zip, verify_release
from siger_updater.runtime import OPERATING_SYSTEM, create_private, current_identity

NAME = "SIGER-20270115-120000"


def synthetic_release(folder, *, version="0.9.2", schema=27, jar=b"jar 0.9.2", tamper=False):
    """ZIP con la estructura oficial: raíz con nombre de entrega, SHA256SUMS, manifiesto, JAR y scripts del contrato."""
    files = {"app/siger-a.jar": jar,
             **{name: f"# {name}\nparam([string]$Root)\n".encode() for name in CONTRACT_SCRIPTS}}
    jar_hash = hashlib.sha256(jar).hexdigest()
    files["manifest.json"] = json.dumps({"version": version, "schema": schema, "automatedTestsExecuted": True,
                                         "jarSha256": jar_hash}).encode()
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items()))
    path = Path(folder) / f"{NAME}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(f"{NAME}/{name}", b"alterado" if tamper and name == "scripts/Stop.ps1" else data)
        archive.writestr(f"{NAME}/SHA256SUMS.txt", sums)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def protected(tmp_path, monkeypatch):
    """Carpeta del catálogo con la ACL de producción. Los ancestros de .lab no son de Administradores."""
    original = catalog.assert_acl
    monkeypatch.setattr(catalog, "assert_acl", lambda path, trusted, **kwargs: original(
        path, trusted, **{**kwargs, "ancestors": False}))
    monkeypatch.setattr(catalog, "elevated", lambda: True)
    monkeypatch.setattr(catalog, "current_identity", lambda: ("S-1-5-32-544", r"EQUIPO\administrador", True))
    # Equivalente de D:\Operaciones-SIGER: sólo SYSTEM y Administradores escriben.
    operations_root = tmp_path / "Operaciones"
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = sec.ConvertStringSecurityDescriptorToSecurityDescriptor(catalog.PROTECTED, 1)
    win32file.CreateDirectory(str(operations_root), attributes)
    return operations_root / "Catalogo" / "entregas.json"


def test_without_catalog_only_the_builtin_release_is_trusted(tmp_path):
    releases, fingerprint = catalog.trusted(tmp_path / "ausente" / "entregas.json")
    assert releases == (A07,) and fingerprint is None


def test_inspection_reads_official_facts_without_extracting(tmp_path):
    path, zip_hash = synthetic_release(tmp_path)
    facts = inspect_release(path)
    assert facts["zip_hash"] == zip_hash and facts["version"] == "0.9.2" and facts["schema"] == 27
    assert facts["files"] == len(CONTRACT_SCRIPTS) + 3 and facts["jar_hash"] == hashlib.sha256(b"jar 0.9.2").hexdigest()
    altered = tmp_path / "alterada"
    altered.mkdir()
    with pytest.raises(Blocked, match="Stop.ps1 difiere del inventario interno"):
        inspect_release(synthetic_release(altered, tamper=True)[0])


def test_registration_requires_official_hash_and_is_append_only(tmp_path, protected):
    path, zip_hash = synthetic_release(tmp_path)
    with pytest.raises(Blocked, match="no coincide con el ZIP"):
        catalog.register(path, "0" * 64, "A08", protected)
    with pytest.raises(Blocked, match="referencia"):
        catalog.register(path, zip_hash, "", protected)
    release = catalog.register(path, zip_hash.upper(), "A08 · BITACORA_0_9_2", protected)
    assert release.record == "A08 · BITACORA_0_9_2" and release.zip_hash == zip_hash
    releases, fingerprint = catalog.trusted(protected)
    assert releases == (A07, release) and fingerprint
    stored = json.loads(protected.read_text(encoding="utf-8"))["releases"][0]
    assert stored["registeredBy"] == r"EQUIPO\administrador" and stored["registeredUtc"].endswith("+00:00")
    with pytest.raises(Blocked, match="ya está registrada"):
        catalog.register(path, zip_hash, "A08", protected)
    assert not list(protected.parent.glob("*.tmp"))


def test_registration_requires_elevated_administrator(tmp_path, protected, monkeypatch):
    path, zip_hash = synthetic_release(tmp_path)
    monkeypatch.setattr(catalog, "elevated", lambda: False)
    with pytest.raises(Blocked, match="administrativa elevada"):
        catalog.register(path, zip_hash, "A08", protected)
    assert not protected.exists()


def test_catalog_writable_by_users_is_rejected(tmp_path, monkeypatch):
    original = catalog.assert_acl
    monkeypatch.setattr(catalog, "assert_acl", lambda path, trusted, **kwargs: original(
        path, trusted, **{**kwargs, "ancestors": False}))
    sid, _, _ = current_identity()
    folder = tmp_path / "abierto"
    create_private(folder, sid)  # Concede escritura a la cuenta que ejecuta la prueba, ajena al sistema operativo.
    (folder / "entregas.json").write_text(json.dumps({"format": catalog.FORMAT, "releases": []}), encoding="utf-8")
    with pytest.raises(Blocked):
        catalog.trusted(folder / "entregas.json")


def test_tampered_catalog_entries_are_rejected(tmp_path, protected):
    path, zip_hash = synthetic_release(tmp_path)
    release = catalog.register(path, zip_hash, "A08", protected)
    with pytest.raises(Blocked, match="ya no está acreditada"):
        catalog.resolve({**asdict(release), "jar_hash": "f" * 64}, catalog.trusted(protected)[0])
    with pytest.raises(Blocked, match="Versión de SIGER no reconocida"):
        catalog.resolve({**asdict(release), "version": "0.9"}, catalog.trusted(protected)[0])
    with pytest.raises(Blocked, match="inválida"):
        catalog.resolve({**asdict(release), "zip_hash": "z" * 64}, catalog.trusted(protected)[0])
    assert catalog.resolve(asdict(release), catalog.trusted(protected)[0]) == release


def test_registered_release_is_staged_and_verified_like_a07(tmp_path, protected):
    path, zip_hash = synthetic_release(tmp_path)
    release = catalog.register(path, zip_hash, "A08", protected)
    job = tmp_path / "trabajo"
    job.mkdir()
    staged, expected = stage_zip(path, job, release)
    assert verify_release(job, release) == (staged, {**expected, "SHA256SUMS.txt": verify_release(job, release)[1]["SHA256SUMS.txt"]})
    (staged / "scripts" / "Stop.ps1").write_bytes(b"alterado")
    with pytest.raises(Blocked):
        verify_release(job, release)


@pytest.mark.parametrize("installed, allowed", [
    (("0.8.1", 24, SOURCE_JAR_HASH), True),         # Validación antes de A07.
    (("0.9.1", 26, A07.jar_hash), False),            # Producción hoy: A07 no es posterior.
    (("0.8.1", 24, "e" * 64), False),               # JAR desconocido.
    (("0.8.0", 24, SOURCE_JAR_HASH), False),        # Versión que no corresponde a su JAR.
])
def test_a07_requires_a_known_older_installation(installed, allowed):
    if allowed:
        catalog.require_upgrade(A07, *installed, (A07,))
    else:
        with pytest.raises(Blocked):
            catalog.require_upgrade(A07, *installed, (A07,))


def test_production_upgrades_from_a07_to_a_registered_release():
    future = Release("A08", f"{NAME}.zip", 10, "a" * 64, 5, "b" * 64, "0.9.2", 27, "c" * 64)
    catalog.require_upgrade(future, "0.9.1", 26, A07.jar_hash, (A07, future))
    with pytest.raises(Blocked, match="no es posterior"):
        catalog.require_upgrade(replace(future, version="0.9.1"), "0.9.1", 26, A07.jar_hash, (A07, future))
    with pytest.raises(Blocked, match="no es posterior"):
        catalog.require_upgrade(replace(future, schema=25), "0.9.1", 26, A07.jar_hash, (A07, future))


def test_validation_mutex_name_is_unchanged_and_production_has_its_own():
    assert runtime.lock_name(VALIDATION) == r"Global\SIGER-Updater-DDN-TEST-SIGER-sigervalidacion"
    assert runtime.lock_name(PRODUCTION) == r"Global\SIGER-Updater-DDN-SIGER-siger"
    with pytest.raises(Blocked):
        runtime.lock_name(None)


class StatusAdapter:
    def __init__(self, **facts):
        self.facts = facts

    def status(self, official, restore_schema, since):
        return self.facts


@pytest.mark.parametrize("profile", [VALIDATION, PRODUCTION])
def test_status_is_bound_to_the_profile_purpose_and_mysql_branch(profile):
    facts = dict(ownerSid="S-1", root=profile.root, purpose=profile.purpose, namespace="SIGER-A-2026",
                 mysqlVersion="8.4.13")
    assert operations._status(StatusAdapter(**facts), None, Path(profile.root), "S-1", None, profile, None) == facts
    other = VALIDATION if profile is PRODUCTION else PRODUCTION
    with pytest.raises(Blocked, match="otra instancia"):
        operations._status(StatusAdapter(**{**facts, "purpose": other.purpose}), None, Path(profile.root), "S-1",
                           None, profile, None)
    with pytest.raises(Blocked, match="rama 8.4"):
        operations._status(StatusAdapter(**{**facts, "mysqlVersion": "8.0.40"}), None, Path(profile.root), "S-1",
                           None, profile, None)


def test_identity_probe_accepts_only_the_active_release_hash(tmp_path):
    class Probe:
        root = tmp_path / "instancia"
        temp = tmp_path / "temp"

        def invoke(self, script, result):
            return {"sid": SID, "account": "EQUIPO\\svc", "administrator": False, "instanceOwner": True,
                    "dpapi": True, "clixmlTotal": 1, "clixmlDecrypted": 1, "defender": "NO_CONFIGURADO"}

    SID = "S-1-5-21-1-2-3-1004"
    (Probe.root / "scripts").mkdir(parents=True)
    Probe.temp.mkdir()
    (Probe.root / "scripts" / "Test-ServiceIdentity.ps1").write_bytes(b"sonda")
    accepted = hashlib.sha256(b"sonda").hexdigest()
    assert operations.probe_identity(Probe(), SID, "EQUIPO\\svc", accepted) == 1
    with pytest.raises(Blocked, match="difiere de la entrega activa"):
        operations.probe_identity(Probe(), SID, "EQUIPO\\svc", A07.identity_hash)
