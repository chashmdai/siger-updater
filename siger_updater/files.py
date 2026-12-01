"""Lectura estricta y preparación privada de la entrega A07."""

import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import zipfile

from .contracts import (
    Blocked, JAR_HASH, SHA256, TARGET_SCHEMA, TARGET_VERSION, ZIP_HASH, ZIP_NAME, ZIP_SIZE, require,
)

ZIP_ROOT = ZIP_NAME.removesuffix(".zip")
ITEM_LIMIT = 550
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
            and not PureWindowsPath(part).is_reserved()
            and not re.search(r'[<>:"/\\|?*\x00-\x1f]', part), "Nombre de archivo ambiguo o reservado.")


def within(path, parent):
    path = local_path(path)
    require(parent in path.parents, "Una ruta operativa escapa de su carpeta autorizada.")
    return path


def trusted_zip(path):
    path = Path(path)
    require(path.name == ZIP_NAME, "Selecciona el ZIP oficial de la entrega A07.")
    # Se permite un origen local en C:, incluida la fuente oficial. Solo se lee.
    require(path.is_absolute() and re.fullmatch(r"[A-Za-z]:", path.drive)
            and ".." not in path.parts, "Selecciona un ZIP desde una unidad local.")
    if path.drive.upper() == "D:":
        local_path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & REPARSE,
            "El ZIP debe ser un archivo regular.")
    require(info.st_size == ZIP_SIZE and digest(path) == ZIP_HASH,
            "El tamaño o la huella SHA-256 del ZIP difieren del registro A07.")
    return path


def _relative(name):
    require("\\" not in name and not name.startswith("/"), "Ruta ZIP no admitida.")
    parts = name.split("/")
    for part in parts:
        validate_name(part)
    return "/".join(parts)


def _index(archive):
    indexed, occupied, directories = {}, set(), set()
    total = 0
    entries = archive.infolist()
    require(len(entries) <= ITEM_LIMIT + 200, "El ZIP supera la cantidad admitida de entradas.")
    for entry in entries:
        name = _relative(entry.filename.removesuffix("/"))
        require(name.split("/")[0] == ZIP_ROOT, "La raíz del ZIP no corresponde a A07.")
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
        require(kind in {0, stat.S_IFREG} and name.startswith(ZIP_ROOT + "/"), "Entrada ZIP incoherente.")
        total += entry.file_size
        require(total <= EXPANDED_LIMIT, "El ZIP supera el tamaño admitido tras descompresión.")
        indexed[name[len(ZIP_ROOT) + 1:]] = entry

    file_paths = {f"{ZIP_ROOT}/{key}".casefold() for key in indexed}
    for path in file_paths | directories:
        parts = path.split("/")
        require(all("/".join(parts[:index]) not in file_paths for index in range(1, len(parts))),
                "Un archivo del ZIP colisiona con un directorio.")
    require(len(indexed) == ITEM_LIMIT + 1, "La cantidad de archivos del ZIP no coincide con A07.")
    return indexed


def _expected(archive, indexed):
    name = "SHA256SUMS.txt"
    require(name in indexed and indexed[name].file_size <= 128_000, "Falta el inventario SHA-256 de A07.")
    expected = {}
    for line in archive.read(indexed[name]).decode("utf-8-sig").splitlines():
        fields = line.split(maxsplit=1)
        require(len(fields) == 2 and SHA256.fullmatch(fields[0]), "Línea inválida en SHA256SUMS.txt.")
        key = _relative(fields[1].strip())
        require(key not in expected, "Ruta duplicada en SHA256SUMS.txt.")
        expected[key] = fields[0].lower()
    require(set(expected) == set(indexed) - {name}, "El inventario interno difiere de los archivos del ZIP.")
    require(expected.get("app/siger-a.jar") == JAR_HASH, "La huella del JAR no coincide con el registro A07.")
    return expected


def stage_zip(source, folder):
    source = trusted_zip(source)
    stored = folder / ZIP_NAME
    with source.open("rb") as src, stored.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=CHUNK)
    trusted_zip(stored)
    release = folder / ZIP_ROOT
    with zipfile.ZipFile(stored) as archive:
        indexed = _index(archive)
        expected = _expected(archive, indexed)
        release.mkdir()
        for name, entry in indexed.items():
            target = release.joinpath(*name.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=CHUNK)
            if name in expected:
                require(digest(target) == expected[name], "Una huella interna del release difiere del inventario.")
    manifest = read_json(release / "manifest.json")
    require(manifest.get("version") == TARGET_VERSION and manifest.get("schema") == TARGET_SCHEMA
            and manifest.get("automatedTestsExecuted") is True and manifest.get("jarSha256") == JAR_HASH,
            "Los metadatos de la candidata no coinciden con el registro A07.")
    return release, expected


def verify_release(job):
    source = trusted_zip(job / ZIP_NAME)
    staged = within(job / ZIP_ROOT, job)
    with zipfile.ZipFile(source) as archive:
        indexed = _index(archive)
        expected = _expected(archive, indexed)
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
