"""Contrato con SIGER (1.0.7): lo instalado se acredita contra la entrega activa; la candidata, contra el catálogo.

Las entregas N y N+1 son sintéticas y siguen el formato oficial. Un SIGER simulado en disco reproduce lo que hacen
Stop, Backup, Restore-Check, Update y Start (siger-a scripts/Update.ps1: copia la entrega a releases\\update-<tag>,
copia sus scripts sin borrar los anteriores y cambia el JAR activo). Las comprobaciones del actualizador (ACL,
huellas, descriptor, diario oficial, originales y salud) se ejecutan reales sobre esa instancia.

El módulo no importa nombres nuevos de 1.0.7 al cargarse: así cada prueba puede correrse sobre la base 0cffcc0 y
registrar su falla (docs/PRUEBAS.md).
"""

from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import tokenize
import zipfile

import pytest

from siger_updater import VERSION, approval, contracts, files, operations, powershell
from siger_updater.approval import window_record
from siger_updater.contracts import A07, PROFILES, VALIDATION, Blocked, Release
from siger_updater.runtime import OPERATING_SYSTEM, create_private, current_identity

PROJECT = Path(__file__).resolve().parents[1]
CONTRACT = ("Stop", "Backup", "Restore-Check", "Update", "Start", "Estado", "Environment", "Common",
            "Test-ServiceIdentity")
PROBE = "scripts/Test-ServiceIdentity.ps1"


def script_set(names, tag):
    return {f"scripts/{name}.ps1": f"# {name} {tag}\nparam([string]$Root)\n".encode() for name in names}


# Como de 0.9.1 a 0.9.2 (B10): 6 scripts modificados y 2 nuevos. Ninguno eliminado.
BASE = script_set(CONTRACT + ("Build", "Check-Scripts", "Migrate"), "N")
UV_092 = {**BASE, **script_set(("Build", "Check-Scripts", "Common", "Migrate", "Restore-Check", "Update"), "N+1"),
          **script_set(("Enable-NetworkAccess", "Remove-OldRestoreSchemas"), "N+1")}


def make_release(folder, name, record, version, schema, scripts, *, manifest=None):
    """ZIP oficial sintético y su registro de catálogo."""
    jar = f"jar {version}".encode()
    content = {"app/siger-a.jar": jar, **scripts}
    content["manifest.json"] = json.dumps(manifest if manifest is not None else {
        "version": version, "schema": schema, "automatedTestsExecuted": True,
        "jarSha256": hashlib.sha256(jar).hexdigest()}).encode()
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {key}\n" for key, data in sorted(content.items()))
    path = Path(folder) / f"{name}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for key, data in content.items():
            archive.writestr(f"{name}/{key}", data)
        archive.writestr(f"{name}/SHA256SUMS.txt", sums)
    release = Release(record, path.name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest(),
                      len(content) + 1, hashlib.sha256(jar).hexdigest(), version, schema,
                      hashlib.sha256(content.get(PROBE, b"")).hexdigest())
    return path, release, {**content, "SHA256SUMS.txt": sums.encode()}


class Ledger:
    def __init__(self):
        self.events = []

    def record(self, job, stage, kind, detail):
        self.events.append((stage, kind, detail))

    def boundary(self, job):
        self.events.append(("actualizar", "LIMITE_MIGRACION", ""))

    def kinds(self, kind):
        return [detail for _, event, detail in self.events if event == kind]


class Siger:
    """SIGER simulado: estado de la instancia en disco y efectos de los scripts oficiales."""

    def __init__(self, lab, sid, actor, schema):
        self.root = lab / "instancia"
        self.sid, self.actor = sid, actor
        self.running, self.schema = True, schema
        self.flyway = list(range(1, schema + 1))
        self.calls, self.probes = [], []
        self.drop, self.journal_phase = set(), None
        self.ps7 = Path("pwsh.exe")

    # Instancia instalada (Init-Server.ps1: copia la entrega a releases\initial-<tag> y sus scripts a scripts\).
    def install(self, content, mysql):
        root = self.root
        create_private(root, self.sid)
        for folder in ("config", "data/documents", "logs", "tmp", "run", "mysql/data", "releases", "scripts"):
            (root / folder).mkdir(parents=True)
        for name in ("mysql/my.ini", "mysql/data/ca.pem", "config/initialized.marker", "config/secrets.clixml"):
            (root / name).write_bytes(b"x")
        active = root / "releases/initial-20261125-162034"
        for key, data in content.items():
            target = active / key
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if key.startswith("scripts/"):
                (root / key).write_bytes(data)
        java = active / "runtime/java25/bin"
        java.mkdir(parents=True)
        (java / "java.exe").write_bytes(b"java")
        (mysql / "bin").mkdir(parents=True)
        for name in ("mysqld.exe", "mysql.exe", "mysqldump.exe"):
            (mysql / "bin" / name).write_bytes(name.encode())
        self.write_descriptor(root=str(root), namespace="SIGER-A-2026", ownerSid=self.sid, purpose="VALIDACION",
                              mode="INSTITUCIONAL", database="siger_a_prueba", webPort=18443, mysqlPort=13306,
                              activeJar=str(active / "app/siger-a.jar"),
                              jarSha256=hashlib.sha256(content["app/siger-a.jar"]).hexdigest(),
                              javaHome=str(active / "runtime/java25"), mysqlHome=str(mysql))

    def descriptor(self):
        return json.loads((self.root / "config/instance.json").read_text(encoding="utf-8"))

    def write_descriptor(self, **values):
        (self.root / "config/instance.json").write_text(json.dumps(values, indent=2), encoding="utf-8")

    def active(self):
        return Path(self.descriptor()["activeJar"]).parent.parent

    # Interfaz del adaptador de PowerShell.
    def bind(self, folder):
        self.temp = folder / "temp"
        return self

    def invoke(self, script, *args, result=None, **kwargs):
        if result == "identity":
            self.probes.append(Path(script).read_bytes())
            return {"sid": self.sid, "account": self.actor, "administrator": False, "instanceOwner": True,
                    "dpapi": True, "clixmlTotal": 2, "clixmlDecrypted": 2, "defender": "NO_CONFIGURADO"}
        require_name = Path(script).name
        assert require_name == "Verify-Targets.ps1", require_name
        return None

    def backup_facts(self, official, directory):
        return json.loads((Path(directory) / "backup.json").read_text(encoding="utf-8"))

    def status(self, official, restore_schema=None, since=None):
        descriptor = self.descriptor()
        manifest = json.loads((self.active() / "manifest.json").read_text(encoding="utf-8"))
        state = self.root / "config/update-state.json"
        facts = dict(ownerSid=self.sid, root=descriptor["root"], purpose="VALIDACION", namespace="SIGER-A-2026",
                     mysqlVersion="8.4.13", mode="Proceso", running=self.running, mysqlOwn=True,
                     database=descriptor["database"], activeJar=descriptor["activeJar"],
                     jarHash=descriptor["jarSha256"], jarMatches=True, manifestVersion=manifest["version"],
                     manifestSchema=manifest["schema"], dbSchema=self.schema, flywayFailed=0,
                     journal=json.loads(state.read_text(encoding="utf-8"))["phase"] if state.exists() else None,
                     health="UP" if self.running else "NOT_CHECKED")
        if self.running:
            facts.update(healthVersion=manifest["version"], healthSchema=manifest["schema"])
        if restore_schema:
            facts["originals"] = [3, 3, 0, 0]
        if since is not None:
            facts["flywayApplied"] = [str(version) for version in self.flyway if version > since]
        for key in self.drop:
            facts.pop(key, None)
        return facts

    def official(self, script, *args, engine=None, before_spawn=None):
        self.calls.append((script.name, script.parent))
        options = dict(zip(args[::2], args[1::2]))
        if script.stem == "Stop":
            self.running = False
        elif script.stem == "Backup":
            folder = Path(options["-Destination"])
            folder.mkdir()
            (folder / "backup.json").write_text(json.dumps({
                "namespace": "SIGER-A-2026", "complete": True, "sourceRoot": str(self.root),
                "database": "siger_a_prueba", "jarSha256": self.descriptor()["jarSha256"],
                "manifestSha256": "a" * 64}), encoding="utf-8")
        elif script.stem == "Restore-Check":
            folder = Path(options["-Destination"])
            folder.mkdir()
            (folder / "restore-result.json").write_text(json.dumps({
                "namespace": "SIGER-A-RESTORE-CHECK", "completed": True,
                "sourceBackup": str(options["-BackupDirectory"]), "sourceJarSha256": self.descriptor()["jarSha256"],
                "schema": "siger_a_restore_20261204120000_0a1b2c", "documentsVerified": 3}), encoding="utf-8")
        elif script.stem == "Update":
            before_spawn()
            self.update(Path(options["-Release"]), str(options["-BackupDirectory"]))
        elif script.stem == "Start":
            self.running = True
            self.write_state(phase="COMPLETE")
        else:
            raise AssertionError(script)

    def write_state(self, **values):
        path = self.root / "config/update-state.json"
        record = {**json.loads(path.read_text(encoding="utf-8")), **values} if path.exists() else values
        path.write_text(json.dumps(record), encoding="utf-8")

    def update(self, release, backup):
        """siger-a scripts/Update.ps1:29-46 (v0.9.2)."""
        descriptor = self.descriptor()
        manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
        tag = "update-20261204-120000"
        target = self.root / "releases" / tag
        shutil.copytree(release, target)
        shutil.copyfile(self.root / "config/instance.json", self.root / f"config/instance-{tag}.previous.json")
        self.write_state(phase="MIGRATING", previousJar=descriptor["activeJar"],
                         previousSha256=descriptor["jarSha256"], candidateJar=str(target / "app/siger-a.jar"),
                         candidateSha256=manifest["jarSha256"], candidateVersion=manifest["version"], backup=backup)
        for script in (target / "scripts").iterdir():  # Copy-Item -Force: agrega y reemplaza; no borra.
            shutil.copyfile(script, self.root / "scripts" / script.name)
        self.flyway += [version for version in range(self.schema + 1, manifest["schema"] + 1)
                        if version not in self.skip]
        self.schema = manifest["schema"]
        self.write_descriptor(**{**descriptor, "activeJar": str(target / "app/siger-a.jar"),
                                 "jarSha256": manifest["jarSha256"]})
        self.write_state(phase=self.after_update)

    skip = ()
    after_update = "PENDING_START"


@pytest.fixture
def lab(tmp_path, monkeypatch):
    """Instancia N instalada, custodia privada y un perfil de validación con esa raíz."""
    sid, actor, _ = current_identity()
    custody = tmp_path / "custodia"
    create_private(custody, sid)
    monkeypatch.setattr(operations, "WORK_ROOT", custody)
    mysql = tmp_path / "mysql-8.4"
    monkeypatch.setattr(operations, "MYSQL", mysql)
    monkeypatch.setattr(operations, "disk_check", lambda root, initial: 100)
    siger = Siger(tmp_path, sid, actor, 26)
    profile = replace(VALIDATION, root=str(siger.root))
    monkeypatch.setattr(approval, "PROFILES", (*PROFILES, profile))
    folder = tmp_path / "entregas"
    folder.mkdir()
    zip_n, release_n, content_n = make_release(folder, "SIGER-20261201-000001", "SINT-N", "0.9.1", 26, BASE)
    siger.install(content_n, mysql)

    class Lab:
        pass

    state = Lab()
    state.__dict__.update(siger=siger, profile=profile, sid=sid, actor=actor, custody=custody, folder=folder,
                          release_n=release_n, releases=[A07, release_n], ledger=Ledger(), tmp=tmp_path)
    monkeypatch.setattr(operations, "trusted", lambda *_: (tuple(state.releases), None))
    return state


def candidate(lab, scripts, *, version="0.9.2", schema=29, name="SIGER-20261204-214528", **options):
    path, release, content = make_release(lab.folder, name, "SINT-N1", version, schema, scripts, **options)
    lab.releases.append(release)
    return path, release, content


def start_job(lab, release):
    job = "b" * 32
    folder = lab.custody / job
    create_private(folder, lab.sid)
    create_private(folder / "temp", lab.sid)
    return job, {"release": asdict(release)}


def stage(lab, job, name, context, source=None):
    operation = operations.Operation(lab.profile, lab.sid, lab.actor, lab.tmp, lab.ledger, job, name)
    operation.adapter = lab.siger.bind(operation.folder)
    operation.run(context, source)
    if name == "preparar" and context["aclReview"]["entries"]:
        context["aclAccepted"] = context["aclReview"]["fingerprint"]  # Aceptación de validación (aceptar-acl).
    if name == "verificar":
        end = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        context["window"] = window_record("VAL-1", end)
    return context


def run_until(lab, source, release, last):
    job, context = start_job(lab, release)
    for name in ("preparar", "verificar", "detener", "respaldar", "ensayar", "actualizar", "arrancar"):
        stage(lab, job, name, context, source if name == "preparar" else None)
        if name == last:
            break
    return job, context


# --- Regresión del incidente UV-0.9.2 (1.0.6 bloqueó en «preparar» con «Un script instalado difiere»). ---

def test_uv_092_installed_equal_to_active_release_passes_all_prior_checks(lab):
    source, release, _ = candidate(lab, UV_092)
    assert {key for key in UV_092 if UV_092[key] != BASE.get(key)} - set(BASE) == {
        "scripts/Enable-NetworkAccess.ps1", "scripts/Remove-OldRestoreSchemas.ps1"}
    assert len([key for key in BASE if UV_092[key] != BASE[key]]) == 6
    _, context = run_until(lab, source, release, "verificar")
    assert context["source"] == {"version": "0.9.1", "schema": 26, "jarHash": lab.release_n.jar_hash}
    assert context["scriptSobrantes"] == [] and not lab.ledger.kinds("SCRIPTS_SOBRANTES")
    assert lab.siger.probes == [BASE[PROBE]]


def test_altered_installed_script_blocks_against_active_release(lab):
    source, release, _ = candidate(lab, UV_092)
    (lab.siger.root / "scripts/Common.ps1").write_bytes(b"# alterado\n")
    with pytest.raises(Blocked, match=r"scripts/Common\.ps1 instalado difiere de la entrega activa"):
        run_until(lab, source, release, "preparar")


def test_missing_script_of_active_release_blocks(lab):
    source, release, _ = candidate(lab, UV_092)
    assert (lab.siger.root / "scripts/Migrate.ps1").is_file()
    (lab.siger.root / "scripts/Migrate.ps1").unlink()
    with pytest.raises(Blocked, match=r"Falta scripts/Migrate\.ps1, que pertenece a la entrega activa"):
        run_until(lab, source, release, "preparar")


def test_extra_installed_script_is_recorded_and_does_not_block(lab):
    source, release, _ = candidate(lab, UV_092)
    extra = lab.siger.root / "scripts/Retirado.ps1"
    extra.write_bytes(b"# retirado en una entrega anterior\n")
    sha = hashlib.sha256(extra.read_bytes()).hexdigest()
    job, context = run_until(lab, source, release, "verificar")
    assert context["scriptSobrantes"] == [["scripts/Retirado.ps1", sha]]
    assert lab.ledger.kinds("SCRIPTS_SOBRANTES") == [f"1 fuera de la entrega activa: scripts/Retirado.ps1 · SHA-256 {sha}."]
    # Un sobrante que aparece después de la preparación ya no es la observación registrada.
    (lab.siger.root / "scripts/Nuevo.ps1").write_bytes(b"# nuevo\n")
    with pytest.raises(Blocked, match="fuera de la entrega activa"):
        stage(lab, job, "detener", context)


@pytest.mark.parametrize("change, message", [
    (None, None),
    ("sin-sums", "no trae SHA256SUMS.txt"),
    ("jar", "no acredita el JAR activo"),
    ("manifiesto", "no acredita su manifest.json"),
])
def test_active_release_inventory_is_anchored_to_the_credited_jar_and_manifest(lab, change, message):
    source, release, _ = candidate(lab, BASE)  # Mismos scripts: la base 0cffcc0 no bloquea por el conjunto.
    active = lab.siger.active()
    sums = active / "SHA256SUMS.txt"
    if change == "sin-sums":
        sums.unlink()
    elif change == "jar":
        sums.write_text(re.sub(r"^[0-9a-f]{64}(  app/siger-a\.jar)$", "f" * 64 + r"\1", sums.read_text(), flags=re.M))
    elif change == "manifiesto":
        with (active / "manifest.json").open("a", encoding="utf-8") as stream:
            stream.write(" ")
    if message is None:
        run_until(lab, source, release, "preparar")
    else:
        with pytest.raises(Blocked, match=message):
            run_until(lab, source, release, "preparar")


def test_installed_identity_probe_is_checked_against_the_active_release(lab):
    report = approval.AclReview(lab.profile).report("Instancia SIGER")
    _, inventory = operations.active_release(lab.siger.root, lab.siger.descriptor(), {lab.release_n.jar_hash},
                                             OPERATING_SYSTEM | {lab.sid}, report)
    expected = operations.identity_reference(lab.siger.root, lab.sid, lab.profile, lab.releases)
    assert expected == inventory[PROBE] == hashlib.sha256(BASE[PROBE]).hexdigest()
    create_private(lab.tmp / "identidad", lab.sid)
    lab.siger.bind(lab.tmp / "identidad")
    lab.siger.temp.mkdir()
    assert operations.probe_identity(lab.siger, lab.sid, lab.actor, expected) == 2
    (lab.siger.temp / "Test-ServiceIdentity.ps1").unlink()
    (lab.siger.root / PROBE).write_bytes(b"# sonda alterada\n")
    with pytest.raises(Blocked, match="La sonda de identidad instalada difiere de la entrega activa"):
        operations.probe_identity(lab.siger, lab.sid, lab.actor, expected)


def test_candidate_with_another_identity_probe_does_not_block_before_promotion(lab):
    scripts = {**UV_092, **script_set(("Test-ServiceIdentity",), "N+1")}
    source, release, _ = candidate(lab, scripts)
    assert release.identity_hash != lab.release_n.identity_hash
    run_until(lab, source, release, "verificar")
    assert lab.siger.probes == [BASE[PROBE]]  # Se ejecutó la sonda instalada, no la de la candidata.


# --- Mensajes y valores explícitos. ---

def test_start_console_message_of_any_version_is_recorded_without_the_port(tmp_path):
    lines = ["SIGER 0.9.2 disponible; esquema 29. Abre https://localhost:18443 desde RDP.",
             "SIGER 12.0.140 disponible; esquema 1300. Abre https://localhost:18443 desde RDP.",
             "SIGER disponible; esquema 29.", "SIGER 0.9 disponible; esquema 29."]
    script = tmp_path / "Start.ps1"
    script.write_text("param([string]$Root)\n" + "".join(f"Write-Host '{line}'\n" for line in lines), encoding="ascii")
    (tmp_path / "temp").mkdir()
    events = []
    adapter = powershell.Adapter(operations.shell51(), None, tmp_path, tmp_path, lambda *event: events.append(event))
    adapter.invoke(script)
    assert [detail for kind, detail in events if kind == "CONSOLA"] == [
        "SIGER 0.9.2 disponible; esquema 29.", "SIGER 12.0.140 disponible; esquema 1300."]
    assert "18443" not in repr(events)
    assert any("Líneas fuera del catálogo 2." in detail for kind, detail in events if kind == "SALIDA")


def test_check_journal_requires_explicit_candidate():
    journal = dict(phase="PENDING_START", backup="D:\\r", previousJar="D:\\a", candidateJar="D:\\b",
                   previousSha256="1" * 64, candidateSha256="2" * 64, candidateVersion="0.9.2")
    base = dict(phase="PENDING_START", backup="D:\\r", previous_hash="1" * 64, previous_jar="D:\\a",
                candidate_jar="D:\\b")
    with pytest.raises(TypeError):
        contracts.check_journal(journal, **base)
    contracts.check_journal(journal, **base, candidate_hash="2" * 64, candidate_version="0.9.2")
    with pytest.raises(Blocked):
        contracts.check_journal(journal, **base, candidate_hash="2" * 64, candidate_version="0.9.1")


def test_release_helpers_have_no_builtin_release_defaults():
    import inspect
    for function in (files.trusted_zip, files.stage_zip, files.verify_release, files._index, files._expected,
                     contracts.check_journal, contracts.check_status):
        defaults = [parameter.name for parameter in inspect.signature(function).parameters.values()
                    if parameter.default is not inspect.Parameter.empty]
        assert defaults == [], (function.__name__, defaults)


# --- Flyway: exactamente las migraciones consecutivas posteriores al esquema de partida. ---

def test_flyway_must_apply_exactly_the_consecutive_versions(lab):
    source, release, _ = candidate(lab, BASE)  # Mismos scripts: aísla esta comprobación.
    lab.siger.skip = (28,)
    with pytest.raises(Blocked, match="Flyway no acredita exactamente V27 a V29"):
        run_until(lab, source, release, "actualizar")


def test_flyway_rejects_migrations_beyond_the_source_before_update(lab):
    source, release, _ = candidate(lab, BASE)  # Mismos scripts: aísla esta comprobación.
    job, context = run_until(lab, source, release, "verificar")
    lab.siger.flyway.append(27)
    with pytest.raises(Blocked, match="Flyway registra migraciones posteriores al esquema 26"):
        stage(lab, job, "detener", context)


@pytest.mark.parametrize("applied, since, schema, allowed", [
    (["25", "26"], 24, 26, True),          # A07: equivale al control anterior de V25 y V26.
    (["27", "28", "29"], 26, 29, True),    # B10.
    ([], 26, 26, True),
    (["26"], 24, 26, False),
    (["25", "26", "27"], 24, 26, False),
    (["27", "29", "28"], 26, 29, False),
    (["27", "27.1", "28", "29"], 26, 29, False),
    ([27, 28, 29], 26, 29, False),
    (None, 26, 29, False),
])
def test_flyway_check(applied, since, schema, allowed):
    if allowed:
        contracts.check_flyway(applied, since=since, schema=schema)
    else:
        with pytest.raises(Blocked):
            contracts.check_flyway(applied, since=since, schema=schema)


def test_probe_reports_flyway_versions_after_the_source_schema(tmp_path):
    """Probe.ps1 real con funciones oficiales simuladas: informa las migraciones posteriores, también no enteras."""
    root = tmp_path / "instancia"
    (root / "releases/r/app").mkdir(parents=True)
    (root / "config").mkdir()
    (root / "releases/r/manifest.json").write_text('{"version":"0.9.2","schema":29,"jarSha256":"ab"}',
                                                   encoding="ascii")
    official = tmp_path / "oficial"
    official.mkdir()
    (official / "Environment.ps1").write_text(r"""
function Read-Settings($Root){[pscustomobject]@{root=$Root;ownerSid='S-1-5-21-1-2-3-4';namespace='SIGER-A-2026';
  activeJar=(Join-Path $Root 'releases\r\app\siger-a.jar');jarSha256='ab';javaHome='x';database='siger_a_prueba'}}
function Assert-InstanceOwner{}
function Require-Java25{}
function Get-InstanceMode{'INSTITUCIONAL'}
function Get-InstancePurpose{'VALIDACION'}
function Get-FormularioPullConfig{}
function Get-GraphMailConfig{}
function Get-SigerServices{$null}
function App-Running{$false}
function Import-Clixml{@{}}
function MySql-ClientFile{'cliente'}
function Require-OwnMySql{}
function Remove-SecretFile{}
function Invoke-SigerSql($s,$c,$sql,$db){
  if($sql -eq 'SELECT VERSION()'){return '8.4.13'}
  if($sql -like '*LIMIT 1'){return '29'}
  if($sql -like '*success=FALSE*'){return '0'}
  if($sql -like '*ORDER BY installed_rank'){return @(Get-Content (Join-Path $s.root 'versiones.txt'))}
  throw 'Consulta no prevista.'
}
""", encoding="ascii")
    (official / "Estado.ps1").write_text(
        "param([string]$Root)\n[pscustomobject]@{Root=$Root;AppRunning=$false;JarSha256Matches=$true;"
        "Service='NO_REGISTRADO';Health='NOT_CHECKED'}\n", encoding="ascii")
    (tmp_path / "temp").mkdir()
    adapter = powershell.Adapter(operations.shell51(), None, root, tmp_path, lambda *_: None)
    for versions, since, applied in ((range(1, 30), 26, ["27", "28", "29"]), (range(1, 27), 26, []),
                                     ([*range(1, 28), "27.1", 28, 29], 26, ["27", "27.1", "28", "29"])):
        (root / "versiones.txt").write_text("\n".join(str(value) for value in versions), encoding="ascii")
        facts = adapter.invoke(powershell.DATA / "Probe.ps1", "-Official", official, "-SinceSchema", since,
                               result="probe")
        assert facts["flywayApplied"] == applied and facts["dbSchema"] == 29
    facts = adapter.invoke(powershell.DATA / "Probe.ps1", "-Official", official, result="probe")
    assert "flywayApplied" not in facts


# --- Compatibilidad futura N → N+1: todas las etapas con el mismo actualizador. ---

@pytest.mark.parametrize("scenario", ["agregados", "modificados", "eliminados", "uv-0.9.2"])
def test_future_release_passes_every_stage(lab, scenario):
    scripts = {
        "agregados": {**BASE, **script_set(("Nuevo-Uno", "Nuevo-Dos"), "N+1")},
        "modificados": {**BASE, **script_set(("Common", "Update", "Start", "Estado"), "N+1")},
        "eliminados": {key: value for key, value in BASE.items() if key != "scripts/Build.ps1"},
        "uv-0.9.2": UV_092,
    }[scenario]
    source, release, content = candidate(lab, scripts, version="1.0.0", schema=31)
    job, context = run_until(lab, source, release, "arrancar")
    staged = lab.custody / job / release.root / "scripts"
    assert [name for name, _ in lab.siger.calls] == ["Stop.ps1", "Backup.ps1", "Restore-Check.ps1", "Update.ps1",
                                                     "Start.ps1"]
    assert all(folder == staged for _, folder in lab.siger.calls)  # Scripts de la candidata verificada.
    assert context["final"]["journal"] == "COMPLETE" and context["final"]["health"] == "UP"
    assert lab.siger.schema == 31 and lab.siger.flyway[-6:] == [26, 27, 28, 29, 30, 31]
    assert lab.ledger.kinds("HTTPS") == ["Salud UP, SIGER 1.0.0, esquema 31. Diario oficial COMPLETE."]
    removed = sorted(set(BASE) - set(scripts))
    assert context["scriptSobrantesPromocion"] == [
        [key, hashlib.sha256(BASE[key]).hexdigest()] for key in removed]
    # Tras la promoción, lo instalado es la entrega activa nueva (más lo que Update.ps1 no borra).
    for key, data in content.items():
        if key.startswith("scripts/"):
            assert (lab.siger.root / key).read_bytes() == data


def test_after_promotion_installed_scripts_match_the_new_active_release(lab):
    source, release, content = candidate(lab, UV_092)
    job, context = run_until(lab, source, release, "actualizar")
    assert lab.siger.active().name == "update-20261204-120000"
    assert context["scriptSobrantes"] == []
    stage(lab, job, "arrancar", context)
    assert context["scriptSobrantesPromocion"] == [] and context["final"]["dbSchema"] == 29


# --- Rupturas del contrato: bloquean con un mensaje claro. ---

def test_release_without_update_script_breaks_the_contract(lab):
    scripts = {key: value for key, value in UV_092.items() if key != "scripts/Update.ps1"}
    source, release, _ = candidate(lab, scripts)
    with pytest.raises(Blocked, match=r"Falta scripts/Update\.ps1 en la entrega\. Lo exige el contrato"):
        files.inspect_release(source)
    with pytest.raises(Blocked, match=r"Falta scripts/Update\.ps1 en la entrega\. Lo exige el contrato"):
        run_until(lab, source, release, "preparar")
    files.inspect_release(candidate(lab, UV_092, name="SIGER-20261204-214529")[0])


def test_manifest_without_schema_breaks_the_contract(lab):
    source, release, _ = candidate(lab, UV_092, manifest={"version": "0.9.2", "automatedTestsExecuted": True})
    with pytest.raises(Blocked, match="El manifiesto no acredita versión, esquema"):
        files.inspect_release(source)


@pytest.mark.parametrize("field, stage_name, message", [
    ("healthSchema", "arrancar", "Salud, versión o esquema por HTTPS discordantes"),
    ("running", "detener", "no coincide con la etapa"),
    ("flywayApplied", "detener", "no informó las migraciones"),
])
def test_status_or_health_without_its_fields_blocks(lab, field, stage_name, message):
    source, release, _ = candidate(lab, BASE)  # Mismos scripts: aísla esta comprobación.
    job, context = run_until(lab, source, release, "verificar")
    names = ("detener", "respaldar", "ensayar", "actualizar", "arrancar")
    for name in names[:names.index(stage_name)]:
        stage(lab, job, name, context)
    lab.siger.drop = {field}
    with pytest.raises(Blocked, match=message):
        stage(lab, job, stage_name, context)


def test_official_journal_in_another_phase_blocks(lab):
    source, release, _ = candidate(lab, BASE)  # Mismos scripts: aísla esta comprobación.
    lab.siger.after_update = "PROMOTING"
    with pytest.raises(Blocked, match="Fase inesperada en el diario oficial"):
        run_until(lab, source, release, "actualizar")


# --- Prueba guardián: ningún dato de versión de SIGER fuera de A07, BASE_JARS y las pruebas. ---

BASE_NAMES = re.compile(r"\b(A07|JAR_HASH|ZIP_NAME|ZIP_HASH|ZIP_SIZE|TARGET_VERSION|TARGET_SCHEMA|SOURCE_VERSION|"
                        r"SOURCE_SCHEMA|SOURCE_JAR_HASH|IDENTITY_HASH|BASE_JARS)\b")
VERSION_LITERAL = re.compile(r"(?<![\d.])\d+\.\d+\.\d+(?![\d.])")
# Un número de esquema pegado a la palabra («esquema 26», "dbSchema": 26, $schema -eq 26) y listas SQL de versiones.
SCHEMA_LITERAL = re.compile(r"(?i)(?:esquema|schema)[\"']?\s*(?:[:=]|-(?:eq|ne|ge|gt|le|lt)\b)?\s*['\"]?"
                            r"([1-9][0-9]{1,3})(?![\d]|\.\d)")
FLYWAY_LIST = re.compile(r"(?i)\bversion\s+IN\s*\(")
# Versiones que no son de SIGER: el propio actualizador y su cadena de construcción.
OTHER_VERSIONS = {VERSION: "SIGER Updater", "7.7.0": "PowerShell portable de la distribución",
                  "6.10.2": "PySide6 y shiboken6 de Build.ps1", "6.19.0": "PyInstaller de Build.ps1"}
# Usos legítimos de la base incorporada: el catálogo la antepone a las registradas y Render-UI la usa como ejemplo.
BASE_USERS = {"siger_updater/catalog.py", "scripts/Render-UI.py"}


def code_lines(path):
    text = path.read_text(encoding="utf-8-sig")
    text = re.sub(r"(?ms)^# --- Base incorporada.*?^# --- Fin de la base incorporada\. ---$", "", text)
    if path.suffix == ".py":
        kept = []
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                line = token.start[0] - 1
                kept.append((line, token.start[1], token.end[1]))
        lines = text.splitlines()
        for line, start, end in kept:
            lines[line] = lines[line][:start] + " " * (end - start) + lines[line][end:]
        return lines
    text = re.sub(r"(?s)<#.*?#>", lambda match: "\n" * match.group(0).count("\n"), text)
    return ["" if line.lstrip().startswith("#") else line for line in text.splitlines()]


def guarded_files():
    return sorted([*PROJECT.glob("siger_updater/*.py"), *PROJECT.glob("siger_updater/data/*.ps1"),
                   *PROJECT.glob("scripts/*.ps1"), *PROJECT.glob("scripts/*.py")])


def violations(path):
    relative = path.relative_to(PROJECT).as_posix()
    found = []
    for number, line in enumerate(code_lines(path), 1):
        for literal in VERSION_LITERAL.findall(line):
            if literal not in OTHER_VERSIONS:
                found.append(f"{relative}:{number}: versión {literal}")
        for literal in SCHEMA_LITERAL.findall(line):
            found.append(f"{relative}:{number}: esquema {literal}")
        if FLYWAY_LIST.search(line):
            found.append(f"{relative}:{number}: versiones de Flyway fijas")
        if relative not in BASE_USERS and BASE_NAMES.search(line):
            found.append(f"{relative}:{number}: base {BASE_NAMES.search(line).group(0)}")
    return found


def test_guardian_detects_version_schema_and_base_couplings(tmp_path):
    sample = PROJECT / ".lab" / "guardian-muestra.py"
    sample.parent.mkdir(exist_ok=True)
    try:
        sample.write_text('MESSAGE = "SIGER 0.9.1 disponible; esquema 26."\n'
                          'ok = "Esquema {schema}"  # SIGER 0.9.1, en un comentario, no cuenta\n'
                          "def f(release=A07): return VERSION\n"
                          "SQL = \"WHERE version IN ('25','26')\"\n"
                          "CONDITION = '$schema -eq 26'\n"
                          'facts = {"dbSchema": 29, "documentsVerified": 12, "restoreSchema": "siger_a_restore_1"}\n'
                          'mysql = "8.4.13"\n', encoding="utf-8")
        assert violations(sample) == [".lab/guardian-muestra.py:1: versión 0.9.1",
                                      ".lab/guardian-muestra.py:1: esquema 26",
                                      ".lab/guardian-muestra.py:3: base A07",
                                      ".lab/guardian-muestra.py:4: versiones de Flyway fijas",
                                      ".lab/guardian-muestra.py:5: esquema 26",
                                      ".lab/guardian-muestra.py:6: esquema 29",
                                      ".lab/guardian-muestra.py:7: versión 8.4.13"]
    finally:
        sample.unlink()


def test_guardian_no_siger_version_outside_base_and_tests():
    paths = guarded_files()
    assert PROJECT / "siger_updater/contracts.py" in paths and PROJECT / "siger_updater/data/Probe.ps1" in paths
    assert [item for path in paths for item in violations(path)] == []
