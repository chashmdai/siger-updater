"""Contratos de entorno, paquetes y postcondiciones."""

from dataclasses import dataclass
from pathlib import PureWindowsPath
import re


class Blocked(Exception):
    """Discrepancia que requiere detener el flujo."""


@dataclass(frozen=True)
class Profile:
    label: str
    host: str
    address: str
    root: str
    account: str
    purpose: str
    mysql: str
    services: tuple[str, str] | None = None
    enabled: bool = False
    # Sólo el equipo temporal de validación admite aceptar observaciones de ACL. Producción exige ACL estrictas.
    acl_acceptance: bool = False


VALIDATION = Profile(
    "Validación", "DDN-TEST-SIGER", "192.168.100.235", r"D:\sigervalidacion",
    r"DDN-TEST-SIGER\svc-siger-validacion", "VALIDACION", "8.4", enabled=True, acl_acceptance=True,
)
PRODUCTION = Profile(
    "Producción", "DDN-SIGER", "192.168.100.9", r"D:\SIGER", r"DDN-SIGER\svc-siger",
    "PRODUCCION", "8.4", ("SIGER", "SIGERMySQL"), enabled=True,
)
PROFILES = (VALIDATION, PRODUCTION)
MYSQL_HOME = r"D:\Herramientas\mysql-8.4"

# --- Base incorporada: A07 y BASE_JARS. Únicos datos de versión de SIGER fuera del catálogo (prueba guardián). ---
ZIP_NAME = "SIGER-20261201-091441.zip"
ZIP_SIZE = 168_638_524
ZIP_HASH = "97c0b0416898e482ac1f6d946ebb4ba2edefe6687312c6055ea35867adf10bc7"
JAR_HASH = "0a92b73f409d883bdace318ff3d1c153daab054df16809074ddf7c4f904860f4"
SOURCE_VERSION = "0.8.1"
SOURCE_SCHEMA = 24
SOURCE_JAR_HASH = "6322cc04e2e0bef09480f81700b266ac14cdf715866c02ac28ffa4e864a0ac12"
TARGET_VERSION = "0.9.1"
TARGET_SCHEMA = 26
IDENTITY_HASH = "5b73eb11ec737abb56c7c126df9f6b71be847d8e9087e4083cb9691a395507cd"
# --- Fin de la base incorporada. ---
SHA256 = re.compile(r"[0-9A-Fa-f]{64}")
SID = re.compile(r"S-1-5-21-(?:[0-9]+-){3}[0-9]+")
VERSION_TEXT = re.compile(r"(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})")
RELEASE_NAME = re.compile(r"SIGER-[0-9]{8}-[0-9]{6}\.zip")
RECORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._/·-]{1,79}")
# Contrato con SIGER (docs/CONTRATO-SIGER.md): scripts que el actualizador invoca o carga de cada entrega.
IDENTITY_SCRIPT = "scripts/Test-ServiceIdentity.ps1"
CONTRACT_SCRIPTS = tuple(f"scripts/{name}.ps1" for name in (
    "Stop", "Backup", "Restore-Check", "Update", "Start", "Estado", "Environment", "Common", "Test-ServiceIdentity"))


@dataclass(frozen=True)
class Release:
    """Entrega oficial acreditada por su registro: ZIP, JAR, versión, esquema y sonda de identidad."""
    record: str
    zip_name: str
    zip_size: int
    zip_hash: str
    files: int
    jar_hash: str
    version: str
    schema: int
    identity_hash: str

    @property
    def root(self):
        return self.zip_name.removesuffix(".zip")


# --- Base incorporada: entrega A07 en el binario; las siguientes se registran en el catálogo protegido. ---
A07 = Release("A07", ZIP_NAME, ZIP_SIZE, ZIP_HASH, 551, JAR_HASH, TARGET_VERSION, TARGET_SCHEMA, IDENTITY_HASH)
# JAR instalados acreditados que no provienen de una entrega del catálogo.
BASE_JARS = {SOURCE_JAR_HASH: (SOURCE_VERSION, SOURCE_SCHEMA)}
# --- Fin de la base incorporada. ---


def version_key(text):
    match = VERSION_TEXT.fullmatch(str(text))
    require(match, "Versión de SIGER no reconocida.")
    return tuple(int(part) for part in match.groups())


def check_release(release):
    """Coherencia formal de una entrega, incorporada o leída del catálogo."""
    require(isinstance(release, Release) and RECORD.fullmatch(release.record)
            and RELEASE_NAME.fullmatch(release.zip_name)
            and type(release.zip_size) is int and 0 < release.zip_size <= 2_000_000_000
            and type(release.files) is int and 2 <= release.files <= 20_000
            and type(release.schema) is int and 1 <= release.schema <= 10_000
            and all(SHA256.fullmatch(value) and value == value.lower()
                    for value in (release.zip_hash, release.jar_hash, release.identity_hash)),
            "Una entrega del catálogo es inválida.")
    version_key(release.version)
    return release


def require(condition, message):
    if not condition:
        raise Blocked(message)


def same_path(left, right):
    return isinstance(left, str) and PureWindowsPath(left) == PureWindowsPath(right)


def identity_result(data, sid, account):
    require(isinstance(data, dict), "La sonda de identidad no devolvió un objeto.")
    require(data.get("sid") == sid and SID.fullmatch(sid), "El SID efectivo no corresponde al propietario.")
    require(str(data.get("account", "")).casefold() == account.casefold(), "La cuenta de la sonda no coincide.")
    require(data.get("administrator") is False, "La cuenta propietaria tiene privilegios administrativos.")
    require(data.get("instanceOwner") is True and data.get("dpapi") is True, "La sonda no acreditó propietario y DPAPI.")
    total = data.get("clixmlTotal")
    decrypted = data.get("clixmlDecrypted")
    require(type(total) is int and type(decrypted) is int and total > 0 and total == decrypted,
            "La sonda no acreditó el descifrado de todos los CLIXML.")
    require(data.get("defender") in {"OPERATIVO", "NO_CONFIGURADO", "NO_APLICA"},
            "Defender está configurado y la sonda no acreditó su operación.")
    return total


def check_flyway(applied, *, since, schema):
    """Migraciones exitosas posteriores al esquema de partida: exactamente V(since+1) … V(schema), consecutivas."""
    expected = [str(version) for version in range(since + 1, schema + 1)]
    require(isinstance(applied, list) and all(isinstance(item, str) for item in applied),
            "La sonda no informó las migraciones de Flyway posteriores al esquema de partida.")
    if not expected:
        require(applied == [], f"Flyway registra migraciones posteriores al esquema {since} antes de la actualización.")
    require(applied == expected, f"Flyway no acredita exactamente V{since + 1} a V{schema}, consecutivas y en orden, "
                                 f"después del esquema {since}.")


def check_status(data, *, running, version, schema, active_hash, phase, since):
    """Estado oficial. Con since (esquema de partida de la ejecución) exige además las migraciones exactas."""
    require(data.get("running") is running, "El estado de SIGER no coincide con la etapa.")
    require(data.get("mysqlOwn") is True, "No se acreditó el MySQL propio.")
    require(data.get("jarMatches") is True and data.get("jarHash") == active_hash,
            "El JAR activo no coincide con el esperado.")
    require(data.get("manifestVersion") == version and data.get("manifestSchema") == schema,
            "El manifiesto instalado no coincide con la versión o el esquema esperados.")
    require(data.get("dbSchema") == schema and data.get("flywayFailed") == 0,
            "El historial real de Flyway no coincide con el esquema esperado.")
    require(data.get("journal") in phase, "Fase inesperada en el diario oficial.")
    require(data.get("mode") in {"Proceso", "Servicios"}, "Modalidad de operación indeterminada.")
    if running:
        require(data.get("health") == "UP" and data.get("healthVersion") == version
                and data.get("healthSchema") == schema, "Salud, versión o esquema por HTTPS discordantes.")
    if since is not None:
        check_flyway(data.get("flywayApplied"), since=since, schema=schema)
    if data.get("mode") == "Servicios":
        require(data.get("appServiceState") == ("Running" if running else "Stopped")
                and data.get("mysqlServiceState") == "Running", "Estado incoherente de los servicios respectivos.")


def check_restore(data, backup_dir, jar_hash):
    require(data.get("namespace") == "SIGER-A-RESTORE-CHECK" and data.get("completed") is True,
            "El ensayo no contiene una constancia completa.")
    require(same_path(data.get("sourceBackup"), backup_dir) and data.get("sourceJarSha256", "").lower() == jar_hash,
            "El ensayo no corresponde al respaldo previo de esta ejecución.")
    require(re.fullmatch(r"siger_a_restore_[0-9]{14}_[0-9a-f]{6}", str(data.get("schema", ""))),
            "El esquema del ensayo no es el generado por SIGER.")
    require(type(data.get("documentsVerified")) is int and data["documentsVerified"] >= 0,
            "El ensayo no acreditó el recuento de documentos.")


def check_backup(data, root, database, jar_hash):
    require(data.get("namespace") == "SIGER-A-2026" and data.get("complete") is True,
            "Falta un respaldo oficial completo.")
    require(same_path(data.get("sourceRoot"), root) and data.get("database") == database
            and data.get("jarSha256", "").lower() == jar_hash, "El respaldo no corresponde a la instancia activa.")
    require(SHA256.fullmatch(str(data.get("manifestSha256", ""))), "Huella del manifiesto de respaldo inválida.")


def check_journal(data, *, phase, backup, previous_hash, previous_jar, candidate_jar, candidate_hash, candidate_version):
    """Diario oficial de Update.ps1. La candidata llega siempre explícita desde la entrega de la ejecución."""
    expected = (
        data.get("phase") == phase,
        same_path(data.get("backup"), backup),
        same_path(data.get("previousJar"), previous_jar),
        str(data.get("previousSha256", "")).lower() == previous_hash,
        same_path(data.get("candidateJar"), candidate_jar),
        str(data.get("candidateSha256", "")).lower() == candidate_hash,
        data.get("candidateVersion") == candidate_version,
    )
    require(all(expected), "El diario oficial no acredita la misma promoción, candidata y copia de respaldo.")


def check_originals(data, *, running):
    counts = data.get("originals")
    require(isinstance(counts, list) and len(counts) == 4
            and all(type(value) is int and value >= 0 for value in counts),
            "No se acreditó el cotejo de originales con el esquema restaurado.")
    live, restored, extra, missing = counts
    require(missing == 0 and live == restored + extra and (running or extra == 0),
            "Los originales de la instancia difieren de los originales restaurados.")
    return counts
