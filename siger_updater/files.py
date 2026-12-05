"""Lectura estricta y preparación privada de una entrega oficial de SIGER."""

import hashlib
import json
import ntpath
from pathlib import Path
import re
import shutil
import stat
import zipfile

from .contracts import CONTRACT_SCRIPTS, IDENTITY_SCRIPT, RELEASE_NAME, SHA256, Blocked, require, version_key

FILE_LIMIT = 20_000
EXPANDED_LIMIT = 350_000_000
REPARSE = 0x400
CHUNK = 1024 * 1024


def json_object(value):
    def unique(pairs):
        result = {}
        for key, item in pairs:
            require(key not in result, "Propiedad JSON duplicada.")
            result[key] = item
        return result

    data = json.loads(value, object_pairs_hook=unique, parse_constant=lambda _: None)
    require(isinstance(data, dict), "El documento JSON no contiene un objeto.")
    return data


def read_json(path, *, limit=1_048_576):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "El documento JSON supera el tamaño admitido.")
    return json_object(data.decode("utf-8-sig"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def local_path(path, *, exists=True):
    """Rechaza alias, puntos de reanálisis y rutas fuera de D:."""
    path = Path(path)
    require(path.drive.upper() == "D:" and path.is_absolute() and ".." not in path.parts,
            "La ruta operativa debe permanecer en D:.")
    for part in path.parts[1:]:
        validate_name(part)
    for entry in reversed((path, *path.parents)):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            require(not exists, "Falta una ruta operativa.")
            break
        require(not getattr(info, "st_file_attributes", 0) & REPARSE,
                "La ruta operativa contiene un enlace o punto de reanálisis.")
    return path


def validate_name(part):
    require(part and not part.endswith((".", " ")) and part not in {".", ".."}
            and not ntpath.isreserved(part)
            and not re.search(r'[<>:"/\\|?*\x00-\x1f]', part), "Nombre de archivo ambiguo o reservado.")


def within(path, parent):
    path = local_path(path)
    require(parent in path.parents, "Una ruta operativa escapa de su carpeta autorizada.")
    return path


def _local_zip(path):
    path = Path(path)
    # Se permite un origen local en C:, incluida la fuente oficial. Solo se lee.
    require(path.is_absolute() and re.fullmatch(r"[A-Za-z]:", path.drive)
            and ".." not in path.parts, "Selecciona un ZIP desde una unidad local.")
    if path.drive.upper() == "D:":
        local_path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & REPARSE,
            "El ZIP debe ser un archivo regular.")
    return path, info


def trusted_zip(path, release):
    require(Path(path).name == release.zip_name, f"Selecciona el ZIP oficial de la entrega {release.record}.")
    path, info = _local_zip(path)
    require(info.st_size == release.zip_size and digest(path) == release.zip_hash,
            f"El tamaño o la huella SHA-256 del ZIP difieren del registro {release.record}.")
    return path


def _relative(name):
    require("\\" not in name and not name.startswith("/"), "Ruta ZIP no admitida.")
    parts = name.split("/")
    for part in parts:
        validate_name(part)
    return "/".join(parts)


def _index(archive, root, files):
    indexed, occupied, directories = {}, set(), set()
    total = 0
    entries = archive.infolist()
    require(len(entries) <= (files or FILE_LIMIT) + 200, "El ZIP supera la cantidad admitida de entradas.")
    for entry in entries:
        name = _relative(entry.filename.removesuffix("/"))
        require(name.split("/")[0] == root, "La raíz del ZIP no corresponde a la entrega.")
        key = name.casefold()
        require(key not in occupied, "Hay nombres duplicados que colisionan en Windows.")
        occupied.add(key)
        kind = stat.S_IFMT(entry.external_attr >> 16)
        require(kind in {0, stat.S_IFREG, stat.S_IFDIR} and not entry.external_attr & REPARSE,
                "El ZIP contiene un enlace o un archivo especial.")
        require(not entry.flag_bits & 1 and entry.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED},
                "El ZIP contiene una entrada cifrada o un método no permitido.")
        if entry.is_dir():
            require(kind in {0, stat.S_IFDIR}, "Tipo de entrada ZIP incoherente.")
            directories.add(key)
            continue
        require(kind in {0, stat.S_IFREG} and name.startswith(root + "/"), "Entrada ZIP incoherente.")
        total += entry.file_size
        require(total <= EXPANDED_LIMIT, "El ZIP supera el tamaño admitido tras descompresión.")
        indexed[name[len(root) + 1:]] = entry

    file_paths = {f"{root}/{key}".casefold() for key in indexed}
    for path in file_paths | directories:
        parts = path.split("/")
        require(all("/".join(parts[:index]) not in file_paths for index in range(1, len(parts))),
                "Un archivo del ZIP colisiona con un directorio.")
    require(len(indexed) == files if files else 2 <= len(indexed) <= FILE_LIMIT,
            "La cantidad de archivos del ZIP no coincide con su registro.")
    return indexed


SUMS = "SHA256SUMS.txt"
SUMS_LIMIT = 1_000_000


def parse_sums(text):
    """Inventario SHA256SUMS.txt de una entrega: ruta relativa → SHA-256 en minúsculas."""
    expected = {}
    for line in text.splitlines():
        fields = line.split(maxsplit=1)
        require(len(fields) == 2 and SHA256.fullmatch(fields[0]), "Línea inválida en SHA256SUMS.txt.")
        key = _relative(fields[1].strip())
        require(key not in expected, "Ruta duplicada en SHA256SUMS.txt.")
        expected[key] = fields[0].lower()
    return expected


def read_sums(path):
    with path.open("rb") as stream:
        data = stream.read(SUMS_LIMIT + 1)
    require(len(data) <= SUMS_LIMIT, "SHA256SUMS.txt supera el tamaño admitido.")
    return parse_sums(data.decode("utf-8-sig"))


def require_contract(expected):
    """Archivos que el actualizador usa de cada entrega (docs/CONTRATO-SIGER.md)."""
    for name in ("manifest.json", "app/siger-a.jar", *CONTRACT_SCRIPTS):
        require(name in expected, f"Falta {name} en la entrega. Lo exige el contrato del actualizador con SIGER.")


def _expected(archive, indexed, jar_hash):
    name = SUMS
    require(name in indexed and indexed[name].file_size <= SUMS_LIMIT, "Falta el inventario SHA-256 de la entrega.")
    expected = parse_sums(archive.read(indexed[name]).decode("utf-8-sig"))
    require(set(expected) == set(indexed) - {name}, "El inventario interno difiere de los archivos del ZIP.")
    require(jar_hash is None or expected.get("app/siger-a.jar") == jar_hash,
            "La huella del JAR no coincide con el registro de la entrega.")
    return expected


def _entry_digest(archive, entry):
    with archive.open(entry) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_release(path):
    """Hechos de una entrega todavía no registrada. Lee el ZIP sin extraerlo."""
    path, info = _local_zip(path)
    require(RELEASE_NAME.fullmatch(path.name), "El nombre no corresponde a una entrega oficial de SIGER.")
    root = path.name.removesuffix(".zip")
    with zipfile.ZipFile(path) as archive:
        indexed = _index(archive, root, None)
        expected = _expected(archive, indexed, None)
        require_contract(expected)
        for name, hash_value in expected.items():
            require(_entry_digest(archive, indexed[name]) == hash_value,
                    f"{name} difiere del inventario interno de la entrega.")
        require(indexed["manifest.json"].file_size <= 1_048_576, "El manifiesto de la entrega es demasiado grande.")
        manifest = json_object(archive.read(indexed["manifest.json"]).decode("utf-8-sig"))
    version_key(manifest.get("version"))
    require(type(manifest.get("schema")) is int and manifest.get("automatedTestsExecuted") is True
            and manifest.get("jarSha256") == expected["app/siger-a.jar"],
            "El manifiesto no acredita versión, esquema, pruebas automatizadas y JAR.")
    return {"zip_name": path.name, "zip_size": info.st_size, "zip_hash": digest(path), "files": len(indexed),
            "jar_hash": expected["app/siger-a.jar"], "version": manifest["version"], "schema": manifest["schema"],
            "identity_hash": expected[IDENTITY_SCRIPT]}


def stage_zip(source, folder, release):
    source = trusted_zip(source, release)
    stored = folder / release.zip_name
    with source.open("rb") as src, stored.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=CHUNK)
    trusted_zip(stored, release)
    staged = folder / release.root
    with zipfile.ZipFile(stored) as archive:
        indexed = _index(archive, release.root, release.files)
        expected = _expected(archive, indexed, release.jar_hash)
        require_contract(expected)
        staged.mkdir()
        for name, entry in indexed.items():
            target = staged.joinpath(*name.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=CHUNK)
            if name in expected:
                require(digest(target) == expected[name], "Una huella interna del release difiere del inventario.")
    manifest = read_json(staged / "manifest.json")
    require(manifest.get("version") == release.version and manifest.get("schema") == release.schema
            and manifest.get("automatedTestsExecuted") is True and manifest.get("jarSha256") == release.jar_hash,
            f"Los metadatos de la candidata no coinciden con el registro {release.record}.")
    require(expected.get(IDENTITY_SCRIPT) == release.identity_hash,
            f"La sonda de identidad no coincide con el registro {release.record}.")
    return staged, expected


def verify_release(job, release):
    source = trusted_zip(job / release.zip_name, release)
    staged = within(job / release.root, job)
    with zipfile.ZipFile(source) as archive:
        indexed = _index(archive, release.root, release.files)
        expected = _expected(archive, indexed, release.jar_hash)
        expected["SHA256SUMS.txt"] = hashlib.sha256(archive.read(indexed["SHA256SUMS.txt"])).hexdigest()
    actual = set()
    for entry in staged.rglob("*"):
        within(entry, staged)
        if not entry.is_dir():
            actual.add(entry.relative_to(staged).as_posix())
    require(actual == set(expected), "Cambió el inventario de la candidata preparada.")
    for name, hash_value in expected.items():
        require(digest(staged / name) == hash_value, "Cambió la candidata preparada en D:.")
    return staged, expected
