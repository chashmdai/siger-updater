"""Orquestación local. Las mutaciones están a cargo de los scripts de SIGER."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import uuid

from dataclasses import asdict

from .approval import AclReview, require_acl_ack, require_window, window_record
from .catalog import find, known_jars, require_upgrade, resolve, trusted
from .contracts import (
    IDENTITY_SCRIPT, MYSQL_HOME, Blocked, check_backup, check_journal, check_originals, check_restore, check_status,
    identity_result, require, same_path,
)
from .files import SUMS, digest, local_path, read_json, read_sums, stage_zip, verify_release, within
from .journal import FLOW, Journal, interruption, restartable, snapshot
from .powershell import Adapter, DATA
from .runtime import (
    OPERATING_SYSTEM, WORK_ROOT, account_sid, assert_acl, assert_loaded_profile, assert_tree, boot_marker, create_private,
    current_identity, host_profile, installation_root, instance_lock, process_stamp,
    session_id, session_state, validation_address, verify_installation,
)

CRITICAL = {"detener", "actualizar", "arrancar"}
DATABASE = "operaciones.sqlite3"
WORKSPACE = WORK_ROOT
JOB = re.compile(r"[0-9a-f]{32}")
OLD = {None, "COMPLETE"}
GIB = 1024 ** 3
MYSQL = Path(MYSQL_HOME)


def facts_for_operator():
    profile = host_profile()
    sid, account, admin = current_identity()
    owner = bool(profile and profile.enabled and not admin and account.casefold() == profile.account.casefold())
    return profile, sid, account, owner


def root_access(sid):
    assert_acl(WORK_ROOT, OPERATING_SYSTEM | {sid}, private=True, ancestors=True)
    return WORK_ROOT


def load_snapshot(sid):
    root = root_access(sid)
    path = root / DATABASE
    if path.exists():
        assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
    return snapshot(path)


def shell51():
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.WinDLL("kernel32").GetSystemDirectoryW(buffer, len(buffer))
    require(0 < length < len(buffer), "No se encontró el directorio protegido de Windows.")
    return Path(buffer.value) / "WindowsPowerShell/v1.0/powershell.exe"


def latest_notice(job, events=()):
    if job["status"] != "EN_CURSO":
        return ""
    current_boot = boot_marker()
    same_boot = job["boot"] == current_boot
    return interruption(job, boot=current_boot,
                        process_time=process_stamp(job["worker_pid"]) if same_boot else None,
                        current_session_state=session_state(job["session"]) if same_boot else "no observable",
                        logoff_observed=any(item["kind"] == "CIERRE_SESION_OBSERVADO" for item in events))


def observed_worker(job):
    return (job["status"] == "EN_CURSO" and job["boot"] == boot_marker()
            and job["worker_time"] is not None and process_stamp(job["worker_pid"]) == job["worker_time"])


def _verified_context(facts):
    return {key: facts.get(key) for key in (
        "mode", "activeJar", "database", "health", "manifestVersion", "manifestSchema", "mysqlVersion",
        "serviceNames", "formulario", "correo", "dbSchema", "journal",
    ) if key in facts}


def active_release(root, descriptor, known, writer, report):
    """Entrega activa de la instancia (D1-D2): la carpeta del JAR activo y su SHA256SUMS.txt.

    El inventario queda anclado por dos líneas: la del JAR, que debe ser la huella acreditada del JAR activo, y la de
    manifest.json, que debe coincidir con el archivo. Lo instalado se acredita contra este inventario, nunca contra la
    candidata, que se acredita contra su registro en el catálogo.
    """
    active = within(Path(descriptor["activeJar"]), root / "releases")
    require(active.parent.name.casefold() == "app" and active.name.casefold() == "siger-a.jar",
            "La ubicación del JAR activo no corresponde a un release de SIGER.")
    folder = active.parent.parent
    assert_acl(active, writer, ancestors=True, report=report)
    manifest = assert_acl(folder / "manifest.json", writer, ancestors=True, report=report)
    jar_hash = str(descriptor.get("jarSha256", "")).lower()
    require(jar_hash in known and digest(active) == jar_hash, "El SHA-256 del JAR activo no está acreditado.")
    sums = folder / SUMS
    require(sums.is_file(), f"La entrega activa {folder.name} no trae SHA256SUMS.txt.")
    assert_acl(sums, writer, ancestors=True, report=report)
    inventory = read_sums(sums)
    require(inventory.get("app/siger-a.jar") == jar_hash,
            f"SHA256SUMS.txt de la entrega activa {folder.name} no acredita el JAR activo.")
    require(inventory.get("manifest.json") == digest(manifest),
            f"SHA256SUMS.txt de la entrega activa {folder.name} no acredita su manifest.json.")
    return folder, inventory


def installed_scripts(root, inventory, writer, report):
    """Scripts instalados frente al inventario de la entrega activa (D2). Devuelve los sobrantes: [nombre, SHA-256]."""
    official = assert_acl(root / "scripts", writer, ancestors=True, report=report)
    installed = {}
    for path in official.rglob("*"):
        assert_acl(path, writer, report=report)
        if path.is_file():
            installed[path.relative_to(root).as_posix()] = digest(path)
    for key, value in sorted(inventory.items()):
        if key.startswith("scripts/"):
            require(key in installed, f"Falta {key}, que pertenece a la entrega activa.")
            require(installed[key] == value, f"{key} instalado difiere de la entrega activa.")
    return [[key, value] for key, value in sorted(installed.items()) if key not in inventory]


def _instance_descriptor(root, sid, review, profile, known):
    writer = OPERATING_SYSTEM | {sid}
    instance = review.report("Instancia SIGER")
    assert_acl(root, writer, ancestors=True, report=instance)
    for folder in ("config", "data", "data/documents", "logs", "tmp", "run", "mysql", "mysql/data", "releases"):
        assert_acl(root / folder, writer, private=folder in {"tmp", "config", "data/documents", "logs", "mysql/data"},
                   report=instance)
    assert_tree(root / "config", writer, private=True, report=instance)
    for name in ("mysql/my.ini", "mysql/data/ca.pem", "config/initialized.marker", "config/secrets.clixml"):
        assert_acl(root / name, writer, private=True, report=instance)
    require(not (root / "config/piloto-cerrado.json").exists(), "La validación está cerrada.")
    require(not (root / "config/update-state.json.new").exists()
            and not (root / "config/instance.json.new").exists(), "Hay una escritura oficial interrumpida.")
    require(not any((root / "tmp").glob("client-*.cnf")), "Hay temporales privados de MySQL pendientes de revisión.")
    config = root / "config/instance.json"
    descriptor = read_json(config)
    require(descriptor.get("namespace") == "SIGER-A-2026" and same_path(descriptor.get("root"), str(root))
            and descriptor.get("ownerSid") == sid and descriptor.get("purpose") == profile.purpose
            and descriptor.get("mode") == "INSTITUCIONAL", f"El descriptor no corresponde a {profile.label.lower()}.")
    require(re.fullmatch(r"siger_a_[a-z0-9_]{1,40}", str(descriptor.get("database", ""))), "Esquema ajeno a SIGER.")
    ports = [descriptor.get(key) for key in ("webPort", "mysqlPort")]
    require(len(set(ports)) == 2 and all(type(port) is int and 1024 <= port <= 65535 for port in ports),
            "Puertos locales no válidos.")
    release_root = root / "releases"
    _, inventory = active_release(root, descriptor, known, writer, instance)
    executables = {}
    for key, scope, binaries in (("javaHome", "Java", ("java.exe",)),
                                 ("mysqlHome", "MySQL", ("mysqld.exe", "mysql.exe", "mysqldump.exe"))):
        top = local_path(Path(descriptor[key]))
        require(top == MYSQL if key == "mysqlHome" else top.is_relative_to(release_root),
                "El directorio del motor o de Java escapa de la topología acreditada.")
        report = review.report(scope)
        assert_acl(top, writer, ancestors=True, report=report)
        for name in binaries:
            binary = assert_acl(top / "bin" / name, writer, ancestors=True, report=report)
            executables[str(binary)] = digest(binary)
        # El proveedor y la firma Authenticode se verifican antes de invocar Java o MySQL.
        assert_tree(top / "bin", writer, report=report)
        for component in ("lib", "conf"):
            if (top / component).exists():
                assert_tree(top / component, writer, report=report)
        for component in ("bin", "lib"):
            location = top / component
            if location.exists():
                for binary in location.rglob("*"):
                    if binary.is_file() and (binary.suffix.lower() == ".dll" or binary.name == "modules"):
                        executables[str(binary)] = digest(local_path(binary))
    if (root / "config/service.json").exists():
        assert_acl(root / "service/SigerService.exe", writer, ancestors=True, report=instance)
    return descriptor, executables, inventory


def identity_reference(root, sid, profile, releases):
    """Huella de la sonda instalada según el inventario de la entrega activa (D3), fuera de una ejecución."""
    review = AclReview(profile)  # Sin aceptación: la consulta no cambia nada y las ACL se revisan al preparar.
    descriptor = read_json(local_path(root / "config/instance.json"))
    _, inventory = active_release(root, descriptor, known_jars(releases), OPERATING_SYSTEM | {sid},
                                  review.report("Instancia SIGER"))
    return inventory.get(IDENTITY_SCRIPT)


def probe_identity(adapter, sid, actor, expected):
    """Ejecuta la sonda instalada, acreditada contra el inventario de la entrega activa (D3)."""
    root = adapter.root
    av = root / "config/antivirus.json"
    if av.exists():
        require(read_json(local_path(av)).get("engine") != "DEFENDER",
                "La sonda de Defender requiere un temporal en la instancia. La comprobación de consulta se detuvo.")
    require(isinstance(expected, str), "La entrega activa no trae la sonda de identidad.")
    installed = local_path(root / IDENTITY_SCRIPT)
    source = installed.read_bytes()
    require(hashlib.sha256(source).hexdigest() == expected, "La sonda de identidad instalada difiere de la entrega activa.")
    script = local_path(adapter.temp / "Test-ServiceIdentity.ps1", exists=False)
    if not script.exists():
        with script.open("xb") as stream:
            stream.write(source)
    require(digest(script) == expected, "La copia privada de la sonda de identidad fue alterada.")
    data = adapter.invoke(script, result="identity")
    return identity_result(data, sid, actor)


def disk_check(root, *, initial):
    size = 0
    for current, folders, files in os.walk(root, onerror=lambda error: _disk_error(error)):
        for name in folders + files:
            path = Path(current) / name
            info = path.lstat()
            require(not info.st_file_attributes & 0x400, "La instancia contiene un enlace o punto de reanálisis.")
            if path.is_file():
                size += info.st_size
    required = max(20 * GIB, size * (3 if initial else 2))
    free = shutil.disk_usage(root).free
    require(free >= required, f"Espacio libre insuficiente en D:. Se requieren al menos {required / GIB:.1f} GiB.")
    return free // GIB


def _disk_error(error):
    raise Blocked("No se pudo verificar todo el espacio ocupado por la instancia.") from error


def _status(adapter, official, root, sid, restore_schema, profile, since):
    status = adapter.status(official, restore_schema, since)
    require(status.get("ownerSid") == sid and same_path(status.get("root"), str(root))
            and status.get("purpose") == profile.purpose and status.get("namespace") == "SIGER-A-2026",
            "La sonda oficial respondió por otra instancia.")
    require(re.fullmatch(re.escape(profile.mysql) + r"\.[0-9]+(?:[-+][A-Za-z0-9.]+)?", str(status.get("mysqlVersion", ""))),
            f"El MySQL propio no corresponde a la rama {profile.mysql} acreditada.")
    return status


def _same_topology(status, context):
    base = context["original"]
    require(status["mode"] == base["mode"] and status["database"] == base["database"]
            and status.get("serviceNames") == base.get("serviceNames"), "Cambió la topología durante la ejecución.")


def _old_status(status, source, *, running, since):
    check_status(status, running=running, version=source["version"], schema=source["schema"],
                 active_hash=source["jarHash"], phase=OLD, since=since)


def _target_status(status, release, source, *, running, phase):
    check_status(status, running=running, version=release.version, schema=release.schema,
                 active_hash=release.jar_hash, phase={phase}, since=source["schema"])


def _prior_facts(adapter, official, root, job_dir, writer, context, *, needs_restore):
    backup = within(job_dir / "respaldo", job_dir)
    assert_tree(backup, writer, private=True)
    result = adapter.backup_facts(official, backup)
    check_backup(result, str(root), context["original"]["database"], context["source"]["jarHash"])
    backup_hash = digest(backup / "backup.json")
    if "backupManifest" in context:
        require(backup_hash == context["backupManifest"], "La constancia del respaldo cambió.")
    if needs_restore:
        restore = within(job_dir / "restauracion", job_dir)
        assert_tree(restore, writer, private=True)
        result_path = restore / "restore-result.json"
        check_restore(read_json(result_path), str(backup), context["source"]["jarHash"])
        require(digest(result_path) == context["restoreManifest"], "La constancia del ensayo cambió.")
    return backup_hash


def _check_promotion(root, directory, context, status, phase, report, release):
    path = root / "config/update-state.json"
    writers = OPERATING_SYSTEM | {current_identity()[0]}
    assert_acl(path, writers, private=True, report=report)
    journal = read_json(path)
    check_journal(journal, phase=phase, backup=str(directory / "respaldo"), previous_hash=context["source"]["jarHash"],
                  previous_jar=context["original"]["activeJar"], candidate_jar=status["activeJar"],
                  candidate_hash=release.jar_hash, candidate_version=release.version)
    candidate = within(Path(status["activeJar"]), root / "releases")
    tag = candidate.parent.parent.name
    require(re.fullmatch(r"update-[0-9]{8}-[0-9]{6}", tag), "La candidata no quedó en el directorio oficial de promoción.")
    previous = root / "config" / f"instance-{tag}.previous.json"
    assert_acl(previous, writers, private=True, report=report)
    require(digest(previous) == context["descriptorHash"], "El descriptor anterior difiere de la línea base.")
    return digest(path)


class Operation:
    def __init__(self, profile, sid, actor, installation, journal, job, stage):
        self.profile, self.sid, self.actor = profile, sid, actor
        self.journal, self.job, self.stage = journal, job, stage
        self.root = Path(profile.root)
        self.folder = WORK_ROOT / job
        self.writers = OPERATING_SYSTEM | {sid}
        self.review = AclReview(profile)
        self.adapter = Adapter(shell51(), installation / "PowerShell7/pwsh.exe", self.root, self.folder, self.log)

    def log(self, kind, detail):
        self.journal.record(self.job, self.stage, kind, detail)

    def prepare(self, source, context, release):
        stage_zip(source, self.folder, release)
        self.log("PAQUETE", f"Registro {release.record}. SHA-256 {release.zip_hash}. {release.zip_size:,} bytes.")
        return context

    def run(self, context, source=None):
        releases, _ = trusted()
        release = resolve(context.get("release"), releases)
        if self.stage == "preparar":
            self.prepare(source, context, release)
        staged, _ = verify_release(self.folder, release)
        descriptor, executables, active = _instance_descriptor(self.root, self.sid, self.review, self.profile,
                                                               known_jars(releases))
        extras = installed_scripts(self.root, active, self.writers, self.review.report("Instancia SIGER"))
        acl = self.review.document()
        official = staged / "scripts"
        root = self.root
        descriptor_hash = digest(root / "config/instance.json")
        if self.stage == "preparar":
            context.update(descriptorHash=descriptor_hash, profile=self.profile.label, aclReview=acl, executables=executables,
                           scriptSobrantes=extras)
            self._extras(extras, "la entrega activa")
            if acl["entries"]:
                self.log("ACL_OBSERVADAS", f"{len(acl['entries'])} concesiones agrupadas. Huella {acl['fingerprint']}.")
            return context
        require(acl["fingerprint"] == context["aclReview"]["fingerprint"], "Las observaciones de ACL cambiaron desde la preparación.")
        require(executables == context["executables"], "Cambió un ejecutable acreditado desde la preparación.")
        if self.stage != "arrancar":
            require(extras == context["scriptSobrantes"], "Cambiaron los scripts instalados fuera de la entrega activa.")
        else:
            context["scriptSobrantesPromocion"] = extras
            self._extras(extras, "la entrega promovida")
        require_acl_ack(context)
        if self.stage != "arrancar":
            require(context["descriptorHash"] == descriptor_hash, "Cambió el descriptor activo entre las etapas.")
        self.adapter.invoke(DATA / "Verify-Targets.ps1", "-JavaHome", descriptor["javaHome"],
                            "-MySqlHome", descriptor["mysqlHome"])
        if self.stage == "verificar":
            total = probe_identity(self.adapter, self.sid, self.actor, active.get(IDENTITY_SCRIPT))
            self.log("IDENTIDAD", f"{total} de {total} archivos CLIXML verificados por la sonda oficial.")
        since = context["source"]["schema"] if "source" in context else None
        status = _status(self.adapter, official, root, self.sid, context.get("restoreSchema"), self.profile, since)
        if self.stage == "verificar":
            source = {"version": status.get("manifestVersion"), "schema": status.get("manifestSchema"),
                      "jarHash": status.get("jarHash")}
            require_upgrade(release, source["version"], source["schema"], source["jarHash"], releases)
            _old_status(status, source, running=True, since=None)
            if status["mode"] == "Servicios":
                # SCM inicia otro PowerShell, fuera del adaptador de credenciales.
                assert_acl(root / "tmp", self.writers, private=True)
            free = disk_check(root, initial=True)
            context.update(original=_verified_context(status), source=source, freeGiB=free)
            self.log("INSTANCIA", f"SIGER {source['version']} · esquema {source['schema']} · {status['mode']} · "
                                  f"MySQL {status['mysqlVersion']} · {free} GiB disponibles.")
            return context

        _same_topology(status, context)
        if self.stage != "arrancar":
            _old_status(status, context["source"], running=self.stage == "detener", since=since)
        else:
            _target_status(status, release, context["source"], running=False, phase="PENDING_START")
            report = self.review.require_known("Instancia SIGER", context["aclReview"])
            require(context.get("officialJournal") == _check_promotion(root, self.folder, context, status,
                                                                       "PENDING_START", report, release),
                    "Cambió el diario oficial tras la promoción.")
        if self.stage in {"actualizar", "arrancar"}:
            check_originals(status, running=False)
        self._change(context, staged, official, release)
        return context

    def _extras(self, extras, origin):
        if extras:
            self.log("SCRIPTS_SOBRANTES", f"{len(extras)} fuera de {origin}: " +
                     "; ".join(f"{name} · SHA-256 {value}" for name, value in extras) + ".")

    def _change(self, context, staged, official, release):
        root, folder, stage = self.root, self.folder, self.stage
        backup, restore = folder / "respaldo", folder / "restauracion"
        invoke = self.adapter.official
        report = self.review.require_known("Instancia SIGER", context["aclReview"])
        if stage in {"respaldar", "ensayar", "actualizar"}:
            disk_check(root, initial=False)
        if stage in {"ensayar", "actualizar", "arrancar"}:
            _prior_facts(self.adapter, official, root, folder, self.writers, context,
                         needs_restore=stage in {"actualizar", "arrancar"})
        require_window(context)

        if stage == "detener":
            invoke(official / "Stop.ps1")
        elif stage == "respaldar":
            local_path(backup, exists=False)
            require(not backup.exists(), "La carpeta de respaldo debe ser nueva.")
            invoke(official / "Backup.ps1", "-Destination", backup)
            context["backupManifest"] = _prior_facts(self.adapter, official, root, folder, self.writers, context,
                                                      needs_restore=False)
            self.log("RESPALDO", f"Respaldo verificado. SHA-256 de backup.json {context['backupManifest']}.")
        elif stage == "ensayar":
            local_path(restore, exists=False)
            require(not restore.exists(), "La carpeta del ensayo debe ser nueva.")
            invoke(staged / "scripts/Restore-Check.ps1", "-BackupDirectory", backup, "-Destination", restore,
                   engine=self.adapter.ps7)
            assert_tree(restore, self.writers, private=True)
            result = read_json(restore / "restore-result.json")
            check_restore(result, str(backup), context["source"]["jarHash"])
            context.update(restoreManifest=digest(restore / "restore-result.json"), restoreSchema=result["schema"],
                           documentsVerified=result["documentsVerified"])
            self.log("RESTAURACION", f"Esquema {result['schema']}. Documentos verificados {result['documentsVerified']}.")
        elif stage == "actualizar":
            invoke(official / "Update.ps1", "-Release", staged, "-BackupDirectory", backup,
                   before_spawn=lambda: self.journal.boundary(self.job))
        elif stage == "arrancar":
            invoke(official / "Start.ps1")
        else:
            raise Blocked("Etapa fuera del catálogo.")

        after = _status(self.adapter, official, root, self.sid, context.get("restoreSchema"), self.profile,
                        context["source"]["schema"])
        _same_topology(after, context)
        if context.get("restoreSchema"):
            context["originals"] = check_originals(after, running=stage == "arrancar")
        if stage == "actualizar":
            _target_status(after, release, context["source"], running=False, phase="PENDING_START")
            context["officialJournal"] = _check_promotion(root, folder, context, after, "PENDING_START", report, release)
            context["promoted"] = _verified_context(after)
            self.log("MIGRACION", f"Esquema {release.schema} acreditado. Candidata seleccionada, pendiente de arranque.")
        elif stage == "arrancar":
            _target_status(after, release, context["source"], running=True, phase="COMPLETE")
            context["officialJournal"] = _check_promotion(root, folder, context, after, "COMPLETE", report, release)
            context["final"] = _verified_context(after)
            self.log("HTTPS", f"Salud UP, SIGER {release.version}, esquema {release.schema}. Diario oficial COMPLETE.")
        else:
            _old_status(after, context["source"], running=False, since=context["source"]["schema"])
        require(not any((root / "tmp").glob("client-*.cnf")), "Quedó un temporal de MySQL pendiente de revisión.")


def require_owner_session():
    profile, sid, actor, owner = facts_for_operator()
    require(profile is not None and profile.enabled, "Entorno bloqueado. El equipo no tiene un perfil habilitado.")
    require(owner and sid == account_sid(profile.account), "Abre el actualizador con la cuenta propietaria.")
    assert_loaded_profile(sid)
    require(profile.address in validation_address(), "La dirección local de validación no coincide.")
    return profile, sid, actor


def execute(stage, *, source=None, job_id=None, confirmation=None, acl_confirmation=None,
            reference=None, window_end=None, notifier=lambda _: None):
    profile, sid, actor = require_owner_session()
    require(stage in {*FLOW, "identidad", "aceptar-acl", "reconciliar"}, "Etapa no reconocida.")
    installation = installation_root()
    distr = verify_installation(installation)
    base = root_access(sid)
    if stage == "identidad":
        folder = base / f"identidad-{uuid.uuid4().hex}"
        create_private(folder, sid)
        create_private(folder / "temp", sid)
        adapter = Adapter(shell51(), None, Path(profile.root), folder, lambda *_: None)
        expected = identity_reference(Path(profile.root), sid, profile, trusted()[0])
        total = probe_identity(adapter, sid, actor, expected)
        notifier(f"DPAPI acreditada · perfil Windows cargado · {total} de {total} archivos CLIXML descifrados.")
        return
    with instance_lock(sid) as abandoned:
        previous, events = load_snapshot(sid)
        path = base / DATABASE
        if path.exists():
            assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
        journal = Journal(path)
        assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
        if previous and previous["status"] == "EN_CURSO":
            require(not observed_worker(previous), "El supervisor anterior sigue activo.")
            journal.block(previous["id"], latest_notice(previous, events), interrupted=True)
            notifier("Ejecución interrumpida. Se preservaron las evidencias.")
            return
        if stage == "reconciliar":
            if previous and previous["status"] in {v[1] for v in FLOW.values() if v[1] != "COMPLETA"}:
                if previous["boot"] != boot_marker() or previous["session"] != session_id() or abandoned:
                    journal.block(previous["id"], "Interrupción entre etapas. Revisión manual requerida.", interrupted=True)
            return
        require((stage not in CRITICAL) or confirmation == job_id,
                "Falta la confirmación de la operación crítica.")
        if stage == "preparar":
            require(source is not None and (not previous or previous["status"] == "COMPLETA" or restartable(previous)),
                    "Hay una ejecución anterior pendiente o falta un paquete.")
            releases, catalog_hash = trusted()
            release = find(Path(source).name, releases)
            require(release is not None, "La entrega no está registrada en el catálogo protegido.")
            job_id = uuid.uuid4().hex
            folder = base / job_id
            create_private(folder, sid)
            create_private(folder / "temp", sid)
            context = {"distributionHash": distr, "zipHash": release.zip_hash, "host": profile.host,
                       "root": profile.root, "release": asdict(release), "catalogHash": catalog_hash}
            journal.create(job_id, "PENDIENTE", actor, sid, boot_marker(), context,
                           worker=(os.getpid(), process_stamp(), session_id()))
        else:
            require(isinstance(job_id, str) and JOB.fullmatch(job_id) and previous and previous["id"] == job_id,
                    "Identificador de ejecución inválido.")
            if previous["boot"] != boot_marker() or previous["session"] != session_id() or abandoned:
                journal.block(job_id, "Interrupción entre etapas. Revisión manual requerida.", interrupted=True)
                return
            require(previous["sid"] == sid, "Cambió la identidad de la ejecución.")
            context = previous["context"]
            require(context["distributionHash"] == distr, "La distribución cambió durante la ejecución.")
            assert_acl(base / job_id, OPERATING_SYSTEM | {sid}, private=True)
            assert_acl(base / job_id / "temp", OPERATING_SYSTEM | {sid}, private=True)
            if stage == "aceptar-acl":
                require(confirmation == job_id, "Falta la confirmación de las observaciones de ACL.")
                journal.acknowledge_acl(job_id, acl_confirmation)
                notifier("Observaciones de ACL aceptadas para esta ejecución de validación.")
                return
            require_acl_ack(context)
            window = None
            if stage == "detener":
                require(not context.get("window"), "Ya se registró una ventana para esta ejecución.")
                window = window_record(reference, window_end)
                context["window"] = window
            if stage != "verificar":
                require_window(context)
            journal.begin(job_id, stage, os.getpid(), process_stamp(), session_id(),
                          authorized=stage in CRITICAL, window=window, context=context)
        operation = Operation(profile, sid, actor, installation, journal, job_id, stage)
        try:
            operation.run(context, source)
            journal.finish(job_id, stage, context)
        except Exception as error:
            detail = str(error) if isinstance(error, Blocked) else f"Error interno controlado ({type(error).__name__})."
            journal.block(job_id, detail)
            raise Blocked(detail) from error


def export_evidence(job, events, path):
    path = local_path(path, exists=False)
    require(job and JOB.fullmatch(job["id"]) and path.parent == WORK_ROOT / job["id"]
            and re.fullmatch(r"Bitacora-[a-f0-9]{8}\.json", path.name), "Destino de bitácora inválido.")
    sid = current_identity()[0]
    assert_acl(path.parent, OPERATING_SYSTEM | {sid}, private=True)
    envelope = {"format": "SIGER-UPDATER-1", "job": job, "events": events}
    payload = json.dumps(envelope, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    envelope["contenidoSha256"] = hashlib.sha256(payload).hexdigest()
    with path.open("x", encoding="utf-8") as stream:
        json.dump(envelope, stream, ensure_ascii=False, indent=2, sort_keys=True)
    assert_acl(path, OPERATING_SYSTEM | {sid}, private=True)
