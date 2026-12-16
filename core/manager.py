#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Yagih Daz Manager
=================
Ayuda a instalar y desinstalar assets de Daz Studio a mano, sin dejar basura.

Idea:
  1) Tu librería "buena" se guarda como BASE (una foto de todos sus archivos).
  2) Instalas un asset a mano (copiando el ZIP a la librería).
  3) El script compara contra la BASE: lo nuevo es el asset.
     - Si te gusta: lo CONSERVAS (se registra como producto y pasa a la base).
     - Si no: lo mandas a CUARENTENA (no se borra de verdad, se puede restaurar).
  También puede desinstalar desde el ZIP original o por producto registrado.

Solo usa la librería estándar de Python (3.8 o superior).
No pongas este script dentro de tu librería de contenido.
"""
import xml.etree.ElementTree as ET
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]  # raíz del proyecto
DATA_DIR = APP_DIR / "daz_manager_datos"
CONFIG = DATA_DIR / "config.json"
BASELINE = DATA_DIR / "base.json"
PRODUCTS = DATA_DIR / "productos"
QUARANTINE = DATA_DIR / "cuarentena"
INSTALLATIONS = DATA_DIR / "instalaciones"
ASSET_DATABASE = DATA_DIR / "AssetDatabase"
PENDING = DATA_DIR / "carpetas_pendientes.json"
# DATA_DIR contiene configuración y logs globales. Los datos mutables de cada
# biblioteca se separan en DATA_DIR/libraries/<id>/ para evitar mezclar registros.
LIBRARY_DATA_DIR = DATA_DIR

IGNORE_NAMES = {"thumbs.db", ".ds_store", "desktop.ini"}
ZIP_IGNORE = {"manifest.dsx", "supplement.dsx"}  # Solo se excluyen en la raíz del ZIP.
MAX_DSX_BYTES = 5_000_000
IS_WIN = os.name == "nt"

class PackageManifestError(ValueError):
    """El manifiesto DSX no puede procesarse de forma segura."""


# ------------------------------------------------- archivos (Windows-friendly)
def lp(p):
    """Ruta extendida de Windows: permite rutas de más de 260 caracteres."""
    p = os.path.abspath(str(p))
    if IS_WIN and not p.startswith("\\\\?\\"):
        return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p
    return p


def isfile(p):
    return os.path.isfile(lp(p))


def _remove(p):
    try:
        os.remove(lp(p))
    except PermissionError:
        os.chmod(lp(p), stat.S_IWRITE)      # quizá es de solo lectura
        os.remove(lp(p))


def move_file(src, dst):
    """Mueve un archivo (también entre discos). Si no puede quitar el original,
    deshace la copia y avisa con una excepción: nunca deja duplicados."""
    os.makedirs(lp(os.path.dirname(str(dst))), exist_ok=True)
    try:
        os.replace(lp(src), lp(dst))
        return
    except OSError:
        pass
    shutil.copy2(lp(src), lp(dst))
    try:
        _remove(src)
    except OSError:
        try:
            _remove(dst)
        except OSError:
            pass
        raise


# ----------------------------------------------------------------- utilidades
def ensure_dirs():
    for d in (DATA_DIR, LIBRARY_DATA_DIR, PRODUCTS, QUARANTINE, INSTALLATIONS, ASSET_DATABASE):
        d.mkdir(parents=True, exist_ok=True)


def set_library_context(library, migrate_legacy=True):
    """Selecciona el espacio persistente correspondiente a una biblioteca DAZ.

    La configuración y los logs siguen en DATA_DIR; BASE, productos, cuarentena,
    diarios, respaldos y AssetDatabase quedan aislados por ruta de biblioteca.
    La primera biblioteca persistente recibe una migración única de los datos
    históricos que antes vivían directamente en DATA_DIR. Los contextos temporales
    (pruebas o ventanas con persist_library=False) nunca pueden reclamar esa migración.
    """
    global LIBRARY_DATA_DIR, BASELINE, PRODUCTS, QUARANTINE
    global INSTALLATIONS, ASSET_DATABASE, PENDING

    resolved = Path(library).expanduser().resolve()
    identity = os.path.normcase(str(resolved)).casefold()
    key = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
    destination = DATA_DIR / "libraries" / key
    destination.mkdir(parents=True, exist_ok=True)

    migration_marker = DATA_DIR / "legacy_library_scope_migration.json"
    library_marker = destination / "library.json"
    if migrate_legacy and not migration_marker.exists():
        legacy_items = (
            "base.json", "base.anterior.json", "productos", "cuarentena",
            "instalaciones", "AssetDatabase", "carpetas_pendientes.json",
        )
        for name in legacy_items:
            old = DATA_DIR / name
            new = destination / name
            if old.exists() and not new.exists():
                shutil.move(str(old), str(new))
        _atomic_write_json(migration_marker, {
            "migrated_at": datetime.now().isoformat(timespec="seconds"),
            "first_library_key": key,
            "first_library_path": str(resolved),
        })

    _atomic_write_json(library_marker, {
        "schema": 1, "library_key": key, "library_path": str(resolved),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    })
    LIBRARY_DATA_DIR = destination
    BASELINE = destination / "base.json"
    PRODUCTS = destination / "productos"
    QUARANTINE = destination / "cuarentena"
    INSTALLATIONS = destination / "instalaciones"
    ASSET_DATABASE = destination / "AssetDatabase"
    PENDING = destination / "carpetas_pendientes.json"
    ensure_dirs()
    return destination


def _atomic_write_json(path, data):
    """Escribe JSON en temporal y lo sustituye solo cuando está completo."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with open(lp(tmp), "x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=1, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(lp(tmp), lp(path))
    except Exception:
        try:
            os.remove(lp(tmp))
        except OSError:
            pass
        raise


def _sha256_file(path):
    digest = hashlib.sha256()
    size = 0
    with open(lp(path), "rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def safe_name(name):
    cleaned = "".join(c if (c.isalnum() or c in " -_.") else "_" for c in name).strip()
    return cleaned or "producto"


def stamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def load_config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    return {}


def target(lib, rel):
    """Ruta absoluta de rel dentro de lib; None si se sale de la librería."""
    p = (lib / rel).resolve()
    try:
        p.relative_to(lib.resolve())
    except ValueError:
        return None
    return p


# ------------------------------------------------------------- escaneo / base
def scan(lib):
    """Devuelve {ruta_en_minúsculas: (ruta_original, tamaño, mtime_ns)}."""
    result = {}
    count = 0
    for root, _dirs, files in os.walk(lib):
        for f in files:
            if f.lower() in IGNORE_NAMES:
                continue
            full = os.path.join(root, f)
            try:
                st = os.stat(lp(full))
            except OSError:
                continue
            rel = os.path.relpath(full, lib).replace("\\", "/")
            result[rel.lower()] = (rel, st.st_size, st.st_mtime_ns)
            count += 1
            if count % 2000 == 0:
                print(f"\r  Escaneando... {count} archivos", end="", flush=True)
    print(f"\r  Escaneo listo: {count} archivos.          ")
    return result


def save_baseline(snap):
    if BASELINE.exists():
        shutil.copy2(BASELINE, LIBRARY_DATA_DIR / "base.anterior.json")
    data = {v[0]: [v[1], v[2]] for v in snap.values()}
    _atomic_write_json(BASELINE, data)


def load_baseline():
    if not BASELINE.exists():
        return None
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    return {k.lower(): (k, v[0], v[1]) for k, v in data.items()}


# ------------------------------------------------------------------ productos
def load_products():
    out = {}
    for f in sorted(PRODUCTS.glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        d["_path"] = f
        out[d["nombre"]] = d
    return out


def save_product(name, files, origin, extra=None):
    if (PRODUCTS / (safe_name(name) + ".json")).exists():
        name = f"{name}_{stamp()}"
    d = {"nombre": name,
         "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
         "origen": origin,
         "archivos": sorted(files)}
    d.update(extra or {})
    _atomic_write_json(PRODUCTS / (safe_name(name) + ".json"), d)
    return name


def asset_database_path_owners():
    """Rutas protegidas por AssetDatabase o por un índice que exige ese registro."""
    owners = {}
    records = _load_asset_records()
    for installation_id, record in records.items():
        if record.get("status") not in ("prueba", "conservado", "rollback_incomplete"):
            continue
        label = record.get("product_name") or installation_id
        for item in record.get("files", []):
            if item.get("status") in ("installed", "replaced", "identical") and item.get("rel"):
                owners.setdefault(item["rel"].casefold(), []).append(label)

    # Si el índice de Productos afirma que existe un AssetDatabase pero falta o
    # está corrupto, también se protege su contenido. Nunca se convierte ese
    # defecto de registro en permiso para retirar archivos.
    for name, data in load_products().items():
        record_id = data.get("asset_record_id")
        if record_id and record_id not in records:
            for rel in data.get("archivos", []):
                owners.setdefault(rel.casefold(), []).append(
                    f"{name} (AssetDatabase ausente)"
                )
    return owners


def registered_asset_path_owners():
    """Combina AssetDatabase y productos históricos aún activos para evitar duplicados."""
    owners = asset_database_path_owners()
    records = _load_asset_records()
    for name, data in load_products().items():
        if data.get("instalacion_id") in records:
            continue
        if data.get("estado") in ("descartado", "desinstalado", "rolled_back"):
            continue
        for rel in data.get("archivos", []):
            owners.setdefault(rel.casefold(), []).append(name)
    return owners


def find_registered_installations_for_zip(zpath):
    """Encuentra instalaciones activas por SHA-256, incluidas las del diario heredado."""
    digest = _sha256_file(zpath)[1]
    matches = set()
    for installation_id, record in _load_asset_records().items():
        if (
            record.get("zip_sha256") == digest
            and record.get("status") in (
                "prueba", "conservado", "rollback_incomplete"
            )
        ):
            matches.add(installation_id)

    # Compatibilidad segura con productos transaccionales anteriores a AssetDatabase.
    # El diario antiguo sigue siendo suficiente para rollback cuando el índice no
    # declara un asset_record_id; nunca se adivina por coincidencia de rutas.
    for _name, product in load_products().items():
        installation_id = product.get("instalacion_id")
        if not installation_id or product.get("asset_record_id"):
            continue
        try:
            _path, journal = _load_installation_manifest(installation_id)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        if (
            journal.get("zip_sha256") == digest
            and journal.get("status") in (
                "prueba", "conservado", "rollback_incomplete"
            )
        ):
            matches.add(installation_id)
    return sorted(matches)


def split_shared(rels, products, exclude=()):
    """Consulta primero AssetDatabase y usa JSON de productos solo para registros antiguos."""
    owners = {}
    records = _load_asset_records()
    registered = set(records)
    for name, data in products.items():
        if name in exclude or data.get("instalacion_id") in registered:
            continue
        for rel in data.get("archivos", []):
            owners.setdefault(rel.casefold(), []).append(name)
    for installation_id, record in records.items():
        if record.get("status") not in ("prueba", "conservado", "rollback_incomplete"):
            continue
        name = record.get("product_name") or installation_id
        if name in exclude:
            continue
        for item in record.get("files", []):
            if item.get("status") in ("installed", "replaced", "identical") and item.get("rel"):
                owners.setdefault(item["rel"].casefold(), []).append(name)
    ok, shared = [], {}
    for rel in rels:
        found = list(dict.fromkeys(owners.get(rel.casefold(), [])))
        if found:
            shared[rel] = found
        else:
            ok.append(rel)
    return ok, shared


def forget(removed):
    """Quita archivos retirados de BASE/productos históricos, nunca del registro central."""
    rs = {r.lower() for r in removed}
    protected = asset_database_path_owners()
    conflicts = sorted(rel for rel in removed if rel.casefold() in protected)
    if conflicts:
        raise InstallationTransactionError(
            "No se pueden olvidar rutas que siguen vinculadas a AssetDatabase: "
            + ", ".join(conflicts[:5])
        )
    base = load_baseline()
    if base is not None:
        save_baseline({k: v for k, v in base.items() if k not in rs})
    for _name, d in load_products().items():
        rest = [f for f in d["archivos"] if f.lower() not in rs]
        if len(rest) == len(d["archivos"]):
            continue
        path = d.pop("_path")
        if rest:
            d["archivos"] = rest
            d.pop("tamano", None)
            path.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        else:
            path.unlink()


# ----------------------------------------------------------------- cuarentena
def exists_rel(lib, rel):
    t = target(lib, rel)
    return bool(t) and isfile(t)


def _try_rmdir(d):
    """Borra la carpeta si está vacía o solo tiene basura de Windows (Thumbs.db...)."""
    try:
        names = os.listdir(lp(d))
        if any(n.lower() not in IGNORE_NAMES for n in names):
            return False
        for n in names:
            _remove(os.path.join(str(d), n))
        os.rmdir(lp(d))
        return True
    except OSError:
        return False


def prune_empty(lib, rels):
    """Quita las carpetas que quedaron vacías al mover esos archivos (nunca las de
    primer nivel: People, data, Runtime...). Devuelve cuántas."""
    libr = lib.resolve()
    dirs = {(libr / r).parent for r in rels}
    removed = 0
    for d in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        while d != libr and libr in d.parents and len(d.relative_to(libr).parts) >= 2:
            if not _try_rmdir(d):
                break
            removed += 1
            d = d.parent
    return removed


def _load_pending():
    try:
        return set(json.loads(PENDING.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def _add_pending(rels):
    """Recuerda las carpetas de archivos que NO se pudieron mover (p. ej. en uso),
    para limpiarlas luego si quedan vacías. Así nunca se tocan carpetas vacías ajenas."""
    pend = _load_pending()
    for r in rels:
        parts = r.split("/")[:-1]
        for i in range(2, len(parts) + 1):
            pend.add("/".join(parts[:i]))
    if pend:
        PENDING.write_text(json.dumps(sorted(pend), ensure_ascii=False), encoding="utf-8")


def pending_empty_dirs(lib):
    """Carpetas recordadas por _add_pending que ya están vacías (o solo con Thumbs.db)."""
    gone, out = set(), []        # de la más profunda a la menos; solo carpetas recordadas
    for rel in sorted(_load_pending(), key=lambda r: -r.count("/")):
        p = os.path.join(str(lib), *rel.split("/"))
        try:
            names = os.listdir(lp(p))
        except OSError:
            continue
        if all(n.lower() in IGNORE_NAMES or os.path.join(p, n) in gone for n in names):
            gone.add(p)
            out.append(p)
    return out


def remove_pending_dirs(lib, paths):
    """Borra esas carpetas (en el orden dado: hijas antes que padres). Una carpeta que
    tenga cualquier otra cosa dentro, aunque sea una carpeta vacía ajena, no se toca."""
    n = sum(1 for p in paths if _try_rmdir(p))
    keep = {r for r in _load_pending() if os.path.isdir(lp(os.path.join(str(lib), *r.split("/"))))}
    PENDING.write_text(json.dumps(sorted(keep), ensure_ascii=False), encoding="utf-8")
    return n


def _rollback_quarantine_root(manifest_path, manifest, label):
    """Obtiene un directorio exclusivo de cuarentena y lo registra antes de mover archivos."""
    ensure_dirs()
    name = manifest.get("quarantine_root")
    if name:
        if Path(str(name)).name != str(name) or str(name) in ("", ".", ".."):
            raise InstallationTransactionError("El directorio de cuarentena del rollback no es válido.")
        root = QUARANTINE / str(name)
        if root.is_symlink() or (root.exists() and not root.is_dir()):
            raise InstallationTransactionError("El destino de cuarentena no es una carpeta segura.")
        root.mkdir(parents=True, exist_ok=True)
        try:
            root.resolve().relative_to(QUARANTINE.resolve())
        except (OSError, ValueError) as exc:
            raise InstallationTransactionError("La carpeta de cuarentena sale de su ubicación autorizada.") from exc
        return root

    base_name = f"{stamp()}_{safe_name(label)}"
    for attempt in range(20):
        name = base_name if attempt == 0 else f"{base_name}_{uuid.uuid4().hex[:8]}"
        root = QUARANTINE / name
        try:
            root.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            continue
        manifest["quarantine_root"] = name
        _save_installation_manifest(manifest_path, manifest)
        return root
    raise InstallationTransactionError("No se pudo crear un directorio exclusivo de cuarentena.")


def _rollback_quarantine_destination(root, rel):
    parts = _zip_safe_parts(rel)
    if not parts:
        raise InstallationTransactionError(f"Ruta insegura para cuarentena: {rel!r}.")
    destination = Path(root).joinpath(*parts)
    try:
        destination.resolve().relative_to(Path(root).resolve())
    except (OSError, ValueError) as exc:
        raise InstallationTransactionError(f"El destino de cuarentena sale de la carpeta: {rel!r}.") from exc
    return destination


def _move_rollback_file_to_quarantine(src, destination, expected_size, expected_hash):
    """Mueve un archivo verificado sin borrar el original antes de validar copias entre discos."""
    src, destination = Path(src), Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists():
        size, digest = _sha256_file(destination)
        if size != expected_size or digest != expected_hash:
            raise InstallationTransactionError(
                f"Ya existe en cuarentena una copia distinta de {src.name!r}."
            )
        if src.exists():
            source_size, source_hash = _sha256_file(src)
            if source_size != expected_size or source_hash != expected_hash:
                raise InstallationTransactionError(
                    f"El archivo original cambió mientras se reintentaba su cuarentena: {src.name!r}."
                )
            _remove(src)
        return size, digest

    try:
        os.replace(lp(src), lp(destination))
    except OSError:
        # En volúmenes distintos, primero se copia y verifica; solo entonces se retira el original.
        try:
            shutil.copy2(lp(src), lp(destination))
            copied_size, copied_hash = _sha256_file(destination)
            if copied_size != expected_size or copied_hash != expected_hash:
                raise InstallationTransactionError(
                    f"La copia de {src.name!r} no superó la verificación de integridad."
                )
            _remove(src)
        except Exception:
            try:
                _remove(destination)
            except OSError:
                pass
            raise

    final_size, final_hash = _sha256_file(destination)
    if final_size != expected_size or final_hash != expected_hash:
        if not src.exists():
            try:
                move_file(destination, src)
            except OSError:
                pass
        raise InstallationTransactionError(
            f"El archivo {src.name!r} no superó la verificación después de moverlo a cuarentena."
        )
    return final_size, final_hash


def delete_files(lib, rels):
    """Elimina archivos no gestionados de forma directa y limpia solo sus carpetas vacías."""
    protected = asset_database_path_owners()
    blocked = sorted({str(rel) for rel in rels if str(rel).casefold() in protected})
    if blocked:
        raise InstallationTransactionError(
            "No se pueden eliminar directamente archivos que siguen vinculados a AssetDatabase: "
            + ", ".join(blocked[:8])
        )

    removed, errors, pending = [], [], []
    for rel in rels:
        try:
            _normal_rel, src = _validated_install_target(lib, rel)
            if not src.is_file():
                continue
            _remove(src)
            removed.append(_normal_rel)
        except OSError as exc:
            errors.append((str(rel), str(exc)))
            pending.append(str(rel))
        except InstallationTransactionError as exc:
            errors.append((str(rel), str(exc)))
    prune_empty(lib, removed)
    _add_pending(pending)
    return removed, errors


def quarantine(lib, rels, label):
    protected = asset_database_path_owners()
    blocked = sorted({str(rel) for rel in rels if str(rel).casefold() in protected})
    if blocked:
        raise InstallationTransactionError(
            "La cuarentena no puede retirar archivos que siguen vinculados a AssetDatabase: "
            + ", ".join(blocked[:8])
        )
    dest_root = QUARANTINE / f"{stamp()}_{safe_name(label)}"
    moved, errors = [], []
    for rel in rels:
        src = target(lib, rel)
        if not src or not isfile(src):
            continue
        try:
            move_file(src, dest_root / rel)
            moved.append(rel)
        except OSError as e:
            errors.append((rel, str(e)))
    prune_empty(lib, moved)
    _add_pending([r for r, _e in errors])
    return dest_root, moved, errors


QUARANTINE_META_NAME = ".daz_manager_meta.json"


def _rewrite_asset_manifest_dsx(record_dir, record):
    """Mantiene Manifest.dsx sincronizado con los archivos activos de AssetDatabase."""
    dsx_manifest = ET.Element("DAZInstallManifest", {"VERSION": "0.1"})
    ET.SubElement(dsx_manifest, "GlobalID", {"VALUE": str(record.get("global_id") or "")})
    for item in record.get("files", []):
        if item.get("status") in ("installed", "replaced", "identical") and item.get("rel"):
            ET.SubElement(dsx_manifest, "File", {
                "TARGET": "Content", "ACTION": "Install", "VALUE": "Content/" + item["rel"],
            })
    ET.indent(dsx_manifest, space="  ")
    temporary = record_dir / ".Manifest.dsx.tmp"
    ET.ElementTree(dsx_manifest).write(
        str(temporary), encoding="utf-8", xml_declaration=True
    )
    os.replace(lp(temporary), lp(record_dir / "Manifest.dsx"))


def _unique_quarantine_dir(label):
    ensure_dirs()
    base_name = f"{stamp()}_{safe_name(label)}"
    for attempt in range(100):
        name = base_name if attempt == 0 else f"{base_name}_{attempt}"
        candidate = QUARANTINE / name
        if not candidate.exists():
            return candidate
    raise OSError("No se pudo crear una carpeta exclusiva en cuarentena.")


def quarantine_product_files(lib, product_key, rels, label=None):
    """Envía a cuarentena archivos concretos de un producto registrado y sincroniza registros.

    Mantiene coherentes AssetDatabase (marcando los archivos como `quarantined`
    con su estado previo), el JSON del producto y BASE, y guarda metadatos en la
    carpeta de cuarentena para permitir una restauración completa.
    """
    products = load_products()
    product = products.get(product_key)
    if product is None:
        raise InstallationTransactionError(f"No se encontró el producto registrado {product_key!r}.")

    requested = []
    seen = set()
    for raw in rels:
        rel = str(raw).replace("\\", "/").lstrip("/")
        if not rel or rel.casefold() in seen:
            continue
        seen.add(rel.casefold())
        requested.append(rel)
    if not requested:
        return None, [], []

    product_files_by_fold = {
        str(item).replace("\\", "/"): str(item)
        for item in product.get("archivos", [])
    }
    product_files_fold_map = {k.casefold(): v for k, v in product_files_by_fold.items()}
    not_owned = [rel for rel in requested if rel.casefold() not in product_files_fold_map]
    if not_owned:
        raise InstallationTransactionError(
            "Hay rutas que no pertenecen al producto seleccionado: " + ", ".join(not_owned[:6])
        )

    canonical_rels = [product_files_fold_map[rel.casefold()] for rel in requested]
    _ok, shared = split_shared(canonical_rels, products, exclude=(product_key,))
    if shared:
        raise InstallationTransactionError(
            "No se pueden retirar archivos compartidos con otros productos: "
            + ", ".join(sorted(shared)[:6])
        )

    installation_id = product.get("asset_record_id") or product.get("instalacion_id")
    asset_record = _asset_record_for_installation(installation_id) if installation_id else None
    if product.get("asset_record_id") and asset_record is None:
        raise InstallationTransactionError(
            "Falta el registro central AssetDatabase de este producto; no se retirarán archivos."
        )

    quarantine_label = label or f"{product.get('nombre') or product_key}_personalizar"
    dest_root = _unique_quarantine_dir(quarantine_label)
    moved, errors = [], []
    for rel in canonical_rels:
        src = target(lib, rel)
        if not src or src.is_symlink() or not isfile(src):
            continue
        try:
            move_file(src, dest_root / rel)
            moved.append(rel)
        except OSError as exc:
            errors.append((rel, str(exc)))

    if not moved:
        if dest_root.exists():
            shutil.rmtree(lp(dest_root), ignore_errors=True)
        _add_pending([r for r, _e in errors])
        return dest_root, moved, errors

    prune_empty(lib, moved)
    moved_fold = {rel.casefold() for rel in moved}
    meta_files = {}

    if asset_record is not None and installation_id:
        record_dir = _asset_record_dir(installation_id)
        for item in asset_record.get("files", []):
            item_rel = item.get("rel")
            if not item_rel or item_rel.casefold() not in moved_fold:
                continue
            prev_status = item.get("status", "installed")
            if prev_status != "quarantined":
                item["previous_status"] = prev_status
            item["status"] = "quarantined"
            meta_files[item_rel] = {"previous_status": item.get("previous_status", "installed")}
        asset_record["updated_at"] = datetime.now().isoformat(timespec="seconds")
        _atomic_write_json(record_dir / "metadata.json", asset_record)
        _rewrite_asset_manifest_dsx(record_dir, asset_record)
    else:
        for rel in moved:
            meta_files[rel] = {"previous_status": "installed"}

    product_path = product.get("_path")
    if product_path is not None:
        updated_product = {k: v for k, v in product.items() if k != "_path"}
        updated_product["archivos"] = [
            item for item in updated_product.get("archivos", [])
            if str(item).casefold() not in moved_fold
        ]
        updated_product.pop("tamano", None)
        _atomic_write_json(product_path, updated_product)

    base = load_baseline()
    if base is not None:
        save_baseline({k: v for k, v in base.items() if k.casefold() not in moved_fold})

    meta = {
        "schema": 1,
        "origin": "personalizar",
        "product_key": product_key,
        "product_name": product.get("nombre") or product_key,
        "installation_id": installation_id if asset_record is not None else None,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "files": meta_files,
    }
    _atomic_write_json(dest_root / QUARANTINE_META_NAME, meta)
    _add_pending([r for r, _e in errors])
    return dest_root, moved, errors


def _relink_restored_personalizar_files(lib, meta, restored):
    """Re-vincula a Productos, AssetDatabase y BASE los archivos restaurados de Personalizar."""
    if not restored or not isinstance(meta, dict) or meta.get("origin") != "personalizar":
        return
    restored_fold = {rel.casefold(): rel for rel in restored}
    meta_files_fold = {
        str(k).casefold(): v for k, v in (meta.get("files") or {}).items()
    }

    product_key = meta.get("product_key")
    if product_key:
        products = load_products()
        product = products.get(product_key)
        if product is not None and product.get("_path") is not None:
            existing = list(product.get("archivos", []))
            existing_fold = {str(item).casefold() for item in existing}
            added = False
            for fold, rel in restored_fold.items():
                if fold not in existing_fold:
                    existing.append(rel)
                    existing_fold.add(fold)
                    added = True
            if added:
                updated = {k: v for k, v in product.items() if k != "_path"}
                updated["archivos"] = sorted(existing)
                updated.pop("tamano", None)
                _atomic_write_json(product["_path"], updated)

    installation_id = meta.get("installation_id")
    if installation_id:
        asset_record = _asset_record_for_installation(installation_id)
        if asset_record is not None:
            record_dir = _asset_record_dir(installation_id)
            changed = False
            for item in asset_record.get("files", []):
                item_rel = item.get("rel")
                if not item_rel or item_rel.casefold() not in restored_fold:
                    continue
                if item.get("status") == "quarantined":
                    prev = (
                        item.pop("previous_status", None)
                        or (meta_files_fold.get(item_rel.casefold()) or {}).get("previous_status")
                        or "installed"
                    )
                    item["status"] = prev
                    changed = True
            if changed:
                asset_record["updated_at"] = datetime.now().isoformat(timespec="seconds")
                _atomic_write_json(record_dir / "metadata.json", asset_record)
                _rewrite_asset_manifest_dsx(record_dir, asset_record)

    base = load_baseline()
    if base is not None:
        updated_base = dict(base)
        for rel in restored:
            dst = target(lib, rel)
            if not dst or not isfile(dst):
                continue
            try:
                st = os.stat(lp(dst))
                updated_base[rel.casefold()] = (rel, st.st_size, st.st_mtime_ns)
            except OSError:
                continue
        save_baseline(updated_base)


def restore_quarantine(lib, folder, only_rels=None):
    """Devuelve archivos de una carpeta de cuarentena a la librería.

    Si `only_rels` se indica, solo restaura las rutas relativas coincidentes y
    conserva el resto en cuarentena actualizando `.daz_manager_meta.json`.
    -> (restaurados, omitidos, errores)
    """
    restored, skipped, errors = [], [], []
    folder_path = Path(folder)
    top = lp(folder_path)
    meta = None
    meta_path = folder_path / QUARANTINE_META_NAME
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            meta = None

    filter_fold = (
        {str(rel).replace("\\", "/").lstrip("/").casefold() for rel in only_rels}
        if only_rels is not None
        else None
    )
    remaining_files = 0
    for root, _d, files in os.walk(top):
        for f in files:
            src = os.path.join(root, f)
            rel = os.path.relpath(src, top).replace("\\", "/")
            if rel == QUARANTINE_META_NAME:
                continue
            if filter_fold is not None and rel.casefold() not in filter_fold:
                remaining_files += 1
                continue
            dst = Path(lib) / rel
            if isfile(dst):
                skipped.append(rel)
                remaining_files += 1
                continue
            try:
                move_file(src, dst)
                restored.append(rel)
            except OSError as e:
                errors.append((rel, str(e)))
                remaining_files += 1

    if restored and meta is not None:
        _relink_restored_personalizar_files(lib, meta, restored)

    if remaining_files == 0 and not skipped and not errors:
        shutil.rmtree(top, ignore_errors=True)
    elif restored:
        prune_empty(folder_path, restored)
        if meta is not None and isinstance(meta.get("files"), dict):
            restored_fold = {rel.casefold() for rel in restored}
            meta["files"] = {
                k: v for k, v in meta["files"].items()
                if str(k).casefold() not in restored_fold
            }
            _atomic_write_json(meta_path, meta)

    return restored, skipped, errors


def dir_stats(folder):
    count = size = 0
    top = lp(folder)
    for root, _d, files in os.walk(top):
        for f in files:
            full = os.path.join(root, f)
            if os.path.relpath(full, top).replace("\\", "/") == QUARANTINE_META_NAME:
                continue
            count += 1
            try:
                size += os.path.getsize(full)
            except OSError:
                pass
    return count, size


def list_personalizar_quarantines():
    """Lista carpetas de cuarentena creadas desde Personalizar (más recientes primero)."""
    items = []
    if not QUARANTINE.is_dir():
        return items
    for folder in sorted(QUARANTINE.iterdir(), key=lambda p: p.name, reverse=True):
        if not folder.is_dir():
            continue
        meta_path = folder / QUARANTINE_META_NAME
        if not meta_path.is_file():
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            continue
        if meta.get("origin") != "personalizar":
            continue
        count, size = dir_stats(folder)
        if count <= 0:
            continue
        items.append({
            "folder_name": folder.name,
            "folder": folder,
            "product_key": str(meta.get("product_key") or ""),
            "product_name": str(meta.get("product_name") or folder.name),
            "created_at": str(meta.get("created_at") or ""),
            "count": count,
            "size": size,
            "files": sorted((meta.get("files") or {}).keys(), key=str.casefold),
        })
    return items


def _zip_fix_name(info):
    """Nombre del archivo dentro del ZIP; corrige los ZIP sin marca UTF-8."""
    n = info.filename
    if not (info.flag_bits & 0x800):
        try:    # Python lo leyó como cp437; si en realidad era UTF-8, se corrige
            n = n.encode("cp437").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return n.replace("\\", "/")


DAZ_LIBRARY_ROOTS = {
    "people", "data", "runtime", "props", "presets", "shader presets",
    "light presets", "aniblocks", "scripts", "scenes", "render settings",
    "documents", "documentation", "readme", "readme's", "scene subsets",
    "render presets", "scene builder", "environments", "lights", "shaders",
}


def _zip_content_relative_parts(parts):
    """Retira envoltorios conocidos sin convertirlos en carpetas de destino."""
    library_indexes = [i for i, part in enumerate(parts) if part.casefold() == "my library"]
    if len(library_indexes) > 1:
        raise PackageManifestError(
            "La ruta del ZIP contiene más de una carpeta My Library y es ambigua."
        )
    if library_indexes:
        return parts[library_indexes[0] + 1:]
    content_index = next(
        (i for i, part in enumerate(parts[:2]) if part.casefold() == "content"), None
    )
    if content_index is not None:
        return parts[content_index + 1:]
    if parts and parts[0].casefold() in DAZ_LIBRARY_ROOTS:
        return parts
    if len(parts) > 1 and parts[1].casefold() in DAZ_LIBRARY_ROOTS:
        return parts[1:]
    return []


def _zip_safe_parts(name):
    """Normaliza una ruta interna y rechaza rutas absolutas o con traversal."""
    value = str(name).replace("\\", "/")
    if value.startswith("/") or re.match(r"^[A-Za-z]:", value):
        return None
    parts = []
    for part in value.split("/"):
        if part in ("", "."):
            continue
        if part == ".." or ":" in part or "\x00" in part:
            return None
        parts.append(part)
    return parts


def _is_root_dsx(info, filename):
    """True solo para Manifest/Supplement ubicados en la raíz real del ZIP."""
    if info.is_dir() or info.filename.endswith(("/", "\\")):
        return False
    parts = _zip_safe_parts(_zip_fix_name(info))
    return bool(parts and len(parts) == 1 and parts[0].casefold() == filename.casefold())


def _find_root_dsx(z, filename):
    matches = [info for info in z.infolist() if _is_root_dsx(info, filename)]
    if len(matches) > 1:
        raise PackageManifestError(
            f"El ZIP contiene más de un {filename} en la raíz; no se puede determinar cuál usar."
        )
    return matches[0] if matches else None


def _xml_local_name(tag):
    return str(tag).rsplit("}", 1)[-1]


def _read_dsx_root(z, filename, expected_root):
    """Lee un DSX de control de la raíz y valida su XML sin resolver entidades."""
    info = _find_root_dsx(z, filename)
    if info is None:
        return None
    if info.file_size > MAX_DSX_BYTES:
        raise PackageManifestError(
            f"{filename} supera el límite seguro de {MAX_DSX_BYTES // 1000000} MB."
        )
    try:
        raw = z.read(info)
        if len(raw) > MAX_DSX_BYTES:
            raise PackageManifestError(f"{filename} supera el límite seguro de tamaño.")
        decoded = raw.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError, RuntimeError, zipfile.BadZipFile) as exc:
        raise PackageManifestError(f"No se pudo leer {filename}: {exc}") from exc

    upper = decoded.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise PackageManifestError(
            f"{filename} contiene declaraciones DTD/ENTITY no admitidas."
        )
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise PackageManifestError(f"{filename} no contiene XML válido: {exc}") from exc

    if _xml_local_name(root.tag).casefold() != expected_root.casefold():
        raise PackageManifestError(
            f"{filename} debe tener un elemento raíz {expected_root}."
        )
    version = root.attrib.get("VERSION")
    if version and version.strip() != "0.1":
        raise PackageManifestError(
            f"{filename} usa VERSION={version!r}; solo se admite la versión 0.1."
        )
    return root


def _dsx_value(root, element_name):
    """Devuelve el primer atributo VALUE de un elemento hijo, si existe."""
    if root is None:
        return None
    for child in list(root):
        if _xml_local_name(child.tag).casefold() == element_name.casefold():
            value = child.attrib.get("VALUE")
            if value is not None:
                value = value.strip()
                return value or None
    return None


def _dsx_csv(root, element_name):
    value = _dsx_value(root, element_name)
    return [part.strip() for part in value.split(",") if part.strip()] if value else []


def dsx_product_name(raw, filename=None):
    """Extrae el nombre comercial de un DSX de soporte, con fallback conservador."""
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_DSX_BYTES:
        raw = b""

    if raw:
        try:
            decoded = bytes(raw).decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                decoded = bytes(raw).decode("utf-16")
            except UnicodeDecodeError:
                decoded = ""
        upper = decoded.upper()
        if decoded and "<!DOCTYPE" not in upper and "<!ENTITY" not in upper:
            try:
                root = ET.fromstring(decoded)
            except ET.ParseError:
                root = None
            if root is not None:
                for wanted in ("productname", "product"):
                    for element in root.iter():
                        if _xml_local_name(element.tag).casefold() != wanted:
                            continue
                        value = (element.attrib.get("VALUE") or "").strip()
                        if value:
                            return value

    if filename:
        stem = Path(str(filename).replace("\\", "/")).stem
        match = re.match(r"^(.*?)_(\d+)_(.+)$", stem)
        if match:
            return match.group(3).replace("_", " ").strip() or None
    return None


def _validate_supported_install_types(supplement_root):
    """Solo admite paquetes de contenido; Software/Plugin requieren otro destino."""
    types = _dsx_csv(supplement_root, "InstallTypes")
    unsupported = [value for value in types if value.casefold() != "content"]
    if unsupported:
        values = ", ".join(unsupported)
        raise PackageManifestError(
            "Supplement.dsx declara InstallTypes no compatibles con una biblioteca "
            f"de contenido: {values}. Solo se admite Content."
        )


def _manifest_entries(z, infos, manifest_root):
    """Resuelve entradas DAZ contra rutas con Content/My Library y carpetas contenedoras."""
    root_allowed = {
        "globalid", "productname", "productstoreidx", "productfileguid",
        "producttags", "installtypes", "userorderdate", "installerdate",
    }
    file_records = []
    for child in list(manifest_root):
        tag = _xml_local_name(child.tag).casefold()
        if tag in root_allowed:
            continue
        if tag != "file":
            raise PackageManifestError(
                f"Manifest.dsx contiene el elemento {tag!r}, que todavía no está soportado."
            )
        attrs = {key.upper(): (value or "").strip() for key, value in child.attrib.items()}
        action, target_name = attrs.get("ACTION", "").casefold(), attrs.get("TARGET", "").casefold()
        if action != "install" or target_name != "content":
            raise PackageManifestError(
                "Manifest.dsx contiene una entrada no compatible: "
                f"ACTION={attrs.get('ACTION') or '(ausente)'!r}, "
                f"TARGET={attrs.get('TARGET') or '(ausente)'!r}. "
                "Solo se admite ACTION=Install con TARGET=Content."
            )
        for flag_name in ("EXECUTEONINSTALL", "EXECUTEONUNINSTALL", "EXECUTEELEVATED"):
            if attrs.get(flag_name, "").casefold() not in ("", "false", "0", "no"):
                raise PackageManifestError(
                    f"Manifest.dsx solicita {flag_name}; las acciones ejecutables no están soportadas."
                )
        if attrs.get("VARIABLE"):
            raise PackageManifestError(
                "Manifest.dsx solicita una variable de instalación; SetVariable no está soportado."
            )
        platform = attrs.get("PLATFORM", "").casefold()
        if platform and platform != "pc":
            raise PackageManifestError(
                f"Manifest.dsx usa PLATFORM={attrs['PLATFORM']!r}; solo se admite PC."
            )
        if attrs.get("BITARCH") and attrs["BITARCH"] != "64":
            raise PackageManifestError(
                f"Manifest.dsx usa BITARCH={attrs['BITARCH']!r}; solo se admite 64 bits."
            )
        value = attrs.get("VALUE")
        parts = _zip_safe_parts(value) if value else None
        if not parts or len(parts) < 2:
            raise PackageManifestError(
                f"Manifest.dsx contiene una ruta VALUE no válida: {value!r}."
            )
        file_records.append((value, parts))
    if not file_records:
        raise PackageManifestError("Manifest.dsx no contiene entradas File compatibles para instalar.")

    raw_index, rel_index = {}, {}
    for info in infos:
        if info.is_dir() or info.filename.endswith(("/", "\\")):
            continue
        if _is_root_dsx(info, "manifest.dsx") or _is_root_dsx(info, "supplement.dsx"):
            continue
        parts = _zip_safe_parts(_zip_fix_name(info))
        if not parts:
            continue
        rel_parts = _zip_content_relative_parts(parts)
        if len(rel_parts) < 2:
            continue
        rel = "/".join(rel_parts)
        raw_index.setdefault("/".join(parts).casefold(), []).append((info, rel))
        rel_index.setdefault(rel.casefold(), []).append((info, rel))

    out, selected, installed_paths = [], set(), set()
    for original_value, value_parts in file_records:
        candidates = raw_index.get("/".join(value_parts).casefold())
        if not candidates:
            key = "/".join(_zip_content_relative_parts(value_parts)).casefold()
            candidates = rel_index.get(key, [])
        if not candidates:
            raise PackageManifestError(
                f"Manifest.dsx referencia {original_value!r}, pero ese archivo no existe "
                "en el ZIP o no puede resolverse dentro de la biblioteca."
            )
        if len(candidates) != 1:
            raise PackageManifestError(
                f"Manifest.dsx referencia {original_value!r}, pero coincide con varias entradas del ZIP."
            )
        info, rel = candidates[0]
        if rel.casefold() in installed_paths:
            raise PackageManifestError(
                f"Manifest.dsx referencia más de una vez el destino {rel!r}."
            )
        installed_paths.add(rel.casefold())
        selected.add(info.filename)
        out.append({"rel": rel, "entry": info.filename, "size": info.file_size, "crc": info.CRC})
    skipped = [info.filename for info in infos if not info.is_dir() and info.filename not in selected]
    return out, skipped


def zip_scan(zpath, include_unmapped=False):
    """Analiza ZIP DAZ; puede devolver carpetas ambiguas para asignación manual."""
    with zipfile.ZipFile(zpath) as z:
        infos = [
            info for info in z.infolist()
            if not info.is_dir() and not info.filename.endswith(("/", "\\"))
        ]
        supplement = _read_dsx_root(z, "Supplement.dsx", "ProductSupplement")
        _validate_supported_install_types(supplement)
        manifest = _read_dsx_root(z, "Manifest.dsx", "DAZInstallManifest")
        if manifest is not None:
            return _manifest_entries(z, infos, manifest)

    parsed = []
    has_library = has_content = False
    for info in infos:
        parts = _zip_safe_parts(_zip_fix_name(info))
        parsed.append((info, parts))
        if parts:
            has_library = has_library or any(p.casefold() == "my library" for p in parts)
            has_content = has_content or any(p.casefold() == "content" for p in parts[:2])

    out, skipped, destinations = [], [], set()
    for info, parts in parsed:
        if not parts:
            skipped.append(info.filename)
            continue
        if has_library and not any(p.casefold() == "my library" for p in parts):
            skipped.append(info.filename)
            continue
        if not has_library and has_content and not any(
            p.casefold() == "content" for p in parts[:2]
        ):
            skipped.append(info.filename)
            continue
        rel_parts = _zip_content_relative_parts(parts)
        if len(rel_parts) < 2:
            skipped.append(info.filename)
            continue
        rel = "/".join(rel_parts)
        key = rel.casefold()
        if key in destinations:
            raise PackageManifestError(
                f"El ZIP contiene varias entradas que apuntan al mismo destino: {rel!r}."
            )
        destinations.add(key)
        out.append({"rel": rel, "entry": info.filename, "size": info.file_size, "crc": info.CRC})

    # Si no existe una raíz DAZ reconocible, se devuelven candidatos para que
    # la GUI asigne el destino final de cada carpeta. Los archivos sueltos
    # directamente dentro del envoltorio (por ejemplo, una portada JPG) se omiten.
    if include_unmapped and not has_library and not has_content:
        mapped_entries = {item["entry"] for item in out}
        for info, parts in parsed:
            if not parts or info.filename in mapped_entries or len(parts) < 3:
                continue
            root = parts[0]
            if root.casefold() in DAZ_LIBRARY_ROOTS:
                continue
            remaining = parts[1:]
            if len(remaining) < 2:
                continue
            rel = "/".join(parts)
            key = rel.casefold()
            if key in destinations:
                raise PackageManifestError(
                    f"El ZIP contiene varias entradas que apuntan al mismo destino ambiguo: {rel!r}."
                )
            destinations.add(key)
            out.append({
                "rel": rel,
                "entry": info.filename,
                "size": info.file_size,
                "crc": info.CRC,
                "needs_mapping": True,
                "mapping_root": root,
                "mapping_rel": "/".join(remaining),
            })
    return out, skipped


def zip_entries(zpath, include_unmapped=False):
    return zip_scan(zpath, include_unmapped=include_unmapped)[0]


def leftovers(lib, rels, products, exclude=()):
    """De los archivos de un producto: cuáles siguen en la librería y por qué."""
    ok, shared = split_shared(rels, products, exclude)
    return {"quedan": [r for r in ok if exists_rel(lib, r)],
            "compartidos": {r: o for r, o in shared.items() if exists_rel(lib, r)}}


def search_files(lib, text, limit=5000):
    """Archivos de la librería cuya ruta contiene el texto (sin distinguir mayúsculas)."""
    t, out, top = text.lower().strip(), [], str(lib)
    for root, _d, files in os.walk(top):
        for f in files:
            if f.lower() in IGNORE_NAMES:
                continue
            rel = os.path.relpath(os.path.join(root, f), top).replace("\\", "/")
            if t in rel.lower():
                out.append(rel)
                if len(out) >= limit:
                    return sorted(out)
    return sorted(out)


def daz_running():
    """True si Daz Studio parece estar abierto (solo se comprueba en Windows)."""
    if not IS_WIN:
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq DAZStudio.exe", "/NH"],
                             capture_output=True, text=True, timeout=6,
                             creationflags=0x08000000).stdout
        return "dazstudio.exe" in out.lower()
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------- metadatos y ruta en Daz Studio
def zip_meta(zpath):
    """Metadatos de los DSX de control ubicados en la raíz del ZIP."""
    name = Path(zpath).name
    meta = {
        "zip": str(zpath),
        "zip_nombre": name,
        "nombre": None,
        "global_id": None,
        "producto_id": None,
        "parte": None,
        "product_store_idx": None,
        "product_file_guid": None,
        "product_tags": [],
        "install_types": [],
        "user_order_date": None,
        "installer_date": None,
        "manifest_present": False,
        "supplement_present": False,
    }
    match = re.search(r"IM0*([0-9]+)-([0-9]+)", name, re.I)
    if match:
        meta["producto_id"], meta["parte"] = match.group(1), int(match.group(2))

    with zipfile.ZipFile(zpath) as z:
        manifest = _read_dsx_root(z, "Manifest.dsx", "DAZInstallManifest")
        supplement = _read_dsx_root(z, "Supplement.dsx", "ProductSupplement")
        meta["manifest_present"] = manifest is not None
        meta["supplement_present"] = supplement is not None
        if manifest is not None:
            meta["global_id"] = _dsx_value(manifest, "GlobalID")
        if supplement is not None:
            meta["nombre"] = _dsx_value(supplement, "ProductName")
            meta["product_store_idx"] = _dsx_value(supplement, "ProductStoreIDX")
            meta["product_file_guid"] = _dsx_value(supplement, "ProductFileGuid")
            meta["product_tags"] = _dsx_csv(supplement, "ProductTags")
            meta["install_types"] = _dsx_csv(supplement, "InstallTypes")
            meta["user_order_date"] = _dsx_value(supplement, "UserOrderDate")
            meta["installer_date"] = _dsx_value(supplement, "InstallerDate")

        # Supplement.dsx de la raíz tiene prioridad. Si falta ProductName,
        # se intenta recuperar el nombre comercial de Runtime/Support/*.dsx.
        if not meta["nombre"]:
            support_files = []
            for info in z.infolist():
                if info.is_dir() or not info.filename.casefold().endswith(".dsx"):
                    continue
                if info.file_size > MAX_DSX_BYTES:
                    continue
                parts = _zip_safe_parts(_zip_fix_name(info))
                if not parts:
                    continue
                try:
                    parts = _zip_content_relative_parts(parts)
                except PackageManifestError:
                    continue
                if (
                    len(parts) >= 3
                    and parts[0].casefold() == "runtime"
                    and parts[1].casefold() == "support"
                ):
                    support_files.append((info, "/".join(parts)))

            for info, relative_name in sorted(
                support_files, key=lambda item: item[1].casefold()
            ):
                candidate = dsx_product_name(z.read(info), relative_name)
                if candidate:
                    meta["nombre"] = candidate
                    break
    return meta

DAZ_ITEMS = {".duf", ".dsa", ".dse", ".dsb"}          # lo que lista el Content Library
SUPPORT_TOP = {"data", "runtime", "documentation"}     # soporte: no salen como ítems


def daz_view(rels, per_dir=8):
    """Qué verás en el Content Library de Daz Studio:
    [{"ruta": [carpetas], "items": [nombres], "mas": n, "subs": [subcarpetas]}]"""
    dirs = {}
    for r in rels:
        parts = r.split("/")
        if len(parts) < 2 or parts[0].lower() in SUPPORT_TOP:
            continue
        stem, ext = os.path.splitext(parts[-1])
        if ext.lower() in DAZ_ITEMS:
            dirs.setdefault(tuple(parts[:-1]), set()).add(stem)
    shown = []
    for d in sorted(dirs, key=lambda x: (len(x), x)):
        if not any(d[:len(s)] == s for s in shown):
            shown.append(d)
    out = []
    for d in shown:
        items = sorted(dirs[d], key=str.lower)
        subs = sorted({o[len(d)] for o in dirs if len(o) > len(d) and o[:len(d)] == d})
        out.append({"ruta": list(d), "items": items[:per_dir],
                    "mas": max(0, len(items) - per_dir), "subs": subs})
    return out


def daz_path(lib_name, parts):
    return " > ".join(["Daz Studio Formats", lib_name, *parts])


# ------------------------------------------------------- estado «en prueba»
def update_product(name, **fields):
    d = load_products().get(name)
    if not d:
        return False
    path = d.pop("_path")
    d.update(fields)
    _atomic_write_json(path, d)
    return True


def days_since(text):
    try:
        return (datetime.now() - datetime.strptime(text, "%Y-%m-%d %H:%M")).days
    except (ValueError, TypeError):
        return 0


# ----------------------------------------------------------------- cuarentena
def quarantine_age(p):
    try:
        return (datetime.now() - datetime.strptime(p.name[:15], "%Y%m%d_%H%M%S")).days
    except ValueError:
        return int((time.time() - p.stat().st_mtime) // 86400)


def quarantine_info():
    out = []
    if QUARANTINE.exists():
        for p in sorted(QUARANTINE.iterdir()):
            if p.is_dir():
                count, size = dir_stats(p)
                out.append({"nombre": p.name, "ruta": p, "archivos": count,
                            "tam": size, "dias": quarantine_age(p)})
    return out


def purge_quarantine(days):
    n = freed = 0
    for q in quarantine_info():
        if q["dias"] >= days:
            shutil.rmtree(lp(q["ruta"]), ignore_errors=True)
            n, freed = n + 1, freed + q["tam"]
    return n, freed


# ------------------------------------------------------------------- texturas
TEX_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def have_pillow():
    try:
        import PIL.Image  # noqa: F401
        return True
    except ImportError:
        return False


def is_texture(rel):
    low = rel.lower()
    return low.startswith("runtime/textures/") and os.path.splitext(low)[1] in TEX_EXT


def image_size(data):
    """(ancho, alto) leyendo solo la cabecera; None si no se puede."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 24 and data[24] == 16:
        return None                                  # 16 bits: nunca se reducen
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as im:
            if im.mode in ("I", "I;16", "I;16B", "I;16L", "F"):
                return None
            return im.size
    except Exception:  # noqa: BLE001
        return None


def reduce_image(data, ext, max_side, quality=90):
    """Reduce una imagen (bytes) para que su lado mayor sea max_side.
    -> (bytes, (w, h), (nw, nh)) o None si no hay que tocarla (o no se puede)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 400_000_000
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 24 and data[24] == 16:
        return None                                  # PNG de 16 bits: no se toca
    with Image.open(io.BytesIO(data)) as im:
        w, h = im.size
        if max(w, h) <= max_side or im.mode in ("I", "I;16", "I;16B", "I;16L", "F"):
            return None
        k = max_side / max(w, h)
        nw, nh = max(1, round(w * k)), max(1, round(h * k))
        icc = im.info.get("icc_profile")
        if im.format == "JPEG":
            im.draft(im.mode, (nw, nh))              # decodificación más rápida
        if im.mode == "P":
            im = im.convert("RGBA" if "transparency" in im.info else "RGB")
        small = im.resize((nw, nh), Image.LANCZOS)
    buf, e = io.BytesIO(), ext.lower()
    if e in (".jpg", ".jpeg"):
        if small.mode not in ("RGB", "L"):
            small = small.convert("RGB")
        small.save(buf, "JPEG", quality=quality, optimize=True, icc_profile=icc)
    elif e == ".png":
        small.save(buf, "PNG", optimize=True, icc_profile=icc)
    else:
        small.save(buf, "TIFF", compression="tiff_lzw", icc_profile=icc)
    return buf.getvalue(), (w, h), (nw, nh)


def extract_entry(z, entry, dst, rel, max_side=None):
    """Extrae una entrada del ZIP; si es una textura mayor que max_side, la reduce.
    -> {"tam": bytes escritos, "orig": bytes originales, "red": (w, h, nw, nh) o None}"""
    info = z.getinfo(entry)
    data, red = None, None
    if max_side and is_texture(rel) and have_pillow():
        data = z.read(entry)
        try:
            r = reduce_image(data, os.path.splitext(rel)[1], max_side)
        except Exception:  # noqa: BLE001
            r = None
        if r and len(r[0]) < len(data):
            data, red = r[0], (*r[1], *r[2])        # si no mejora, se queda el original
    os.makedirs(lp(dst.parent), exist_ok=True)
    tmp = str(dst) + ".dazmgr.tmp"
    try:
        with open(lp(tmp), "wb") as o:
            if data is not None:
                o.write(data)
            else:
                with z.open(entry) as s:
                    shutil.copyfileobj(s, o, 1024 * 1024)
        os.replace(lp(tmp), lp(dst))
    except OSError:
        try:
            os.remove(lp(tmp))
        except OSError:
            pass
        raise
    return {"tam": os.path.getsize(lp(dst)), "orig": info.file_size, "red": red}


class InstallationTransactionError(RuntimeError):
    """La instalación falló; indica si la reversión pudo completarse."""


def _installation_manifest_path(installation_id):
    try:
        normalized = uuid.UUID(str(installation_id)).hex
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Identificador de instalación no válido.") from exc
    return INSTALLATIONS / normalized / "manifest.json"


def _load_installation_manifest(installation_id):
    path = _installation_manifest_path(installation_id)
    if not path.is_file():
        raise FileNotFoundError(f"No se encontró el manifiesto de instalación: {installation_id}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or data.get("id") != path.parent.name:
        raise ValueError("El manifiesto de instalación tiene una versión o identidad no válida.")
    return path, data


def _save_installation_manifest(path, data):
    data["updated_at"] = datetime.now().isoformat(timespec="seconds")
    _atomic_write_json(path, data)


# --------------------------------------------------------- base de assets interna
def _asset_record_dir(installation_id):
    try:
        normalized = uuid.UUID(str(installation_id)).hex
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Identificador de asset no válido.") from exc
    return ASSET_DATABASE / normalized


def _load_asset_records():
    """Lee los registros centrales; exige ambos DSX y metadata.json válidos."""
    records = {}
    if not ASSET_DATABASE.is_dir():
        return records
    for folder in ASSET_DATABASE.iterdir():
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        try:
            data = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
            if (data.get("schema") == 1
                    and data.get("installation_id") == folder.name
                    and (folder / "Manifest.dsx").is_file()
                    and (folder / "Supplement.dsx").is_file()):
                records[folder.name] = data
        except (OSError, ValueError, TypeError):
            continue
    return records


def _write_asset_record(installation_id, manifest, source_metadata=None):
    """Crea un registro propio por asset; los DSX son internos, no metadatos DIM oficiales."""
    ensure_dirs()
    destination = _asset_record_dir(installation_id)
    if destination.exists():
        raise FileExistsError(f"Ya existe el registro interno del asset {installation_id}.")
    temporary = ASSET_DATABASE / ("." + destination.name + ".tmp")
    if temporary.exists():
        shutil.rmtree(lp(temporary), ignore_errors=True)
    temporary.mkdir(parents=True, exist_ok=False)

    source = source_metadata or manifest.get("metadata") or {}
    product_name = (
        source.get("nombre_comercial")
        or manifest.get("product_name")
        or "Asset sin nombre"
    )
    global_id, file_guid = str(uuid.uuid4()), str(uuid.uuid4())
    file_records = []
    dsx_manifest = ET.Element("DAZInstallManifest", {"VERSION": "0.1"})
    ET.SubElement(dsx_manifest, "GlobalID", {"VALUE": global_id})
    for item in manifest.get("files", []):
        state = item.get("status")
        if state not in ("installed", "replaced", "identical", "omitted"):
            continue
        rel = item.get("rel")
        if not rel:
            continue
        original = item.get("original") or {}
        backup_rel = original.get("backup")
        file_records.append({
            "rel": rel, "status": state,
            "owned": state in ("installed", "replaced"),
            "source_size": item.get("source_size"),
            "source_sha256": item.get("source_sha256"),
            "installed_size": (
                item.get("installed_size")
                if item.get("installed_size") is not None else item.get("current_size")
            ),
            "installed_sha256": (
                item.get("installed_sha256")
                if item.get("installed_sha256") is not None else item.get("current_sha256")
            ),
            "backup": f"instalaciones/{installation_id}/backups/{backup_rel}" if backup_rel else None,
            "original": original or None,
            "reduction": item.get("reduction"),
        })
        if state in ("installed", "replaced", "identical"):
            ET.SubElement(dsx_manifest, "File", {
                "TARGET": "Content", "ACTION": "Install", "VALUE": "Content/" + rel
            })

    dsx_supplement = ET.Element("ProductSupplement", {"VERSION": "0.1"})
    ET.SubElement(dsx_supplement, "ProductName", {"VALUE": product_name})
    if source.get("product_store_idx"):
        ET.SubElement(dsx_supplement, "ProductStoreIDX", {
            "VALUE": str(source["product_store_idx"])
        })
    ET.SubElement(dsx_supplement, "ProductFileGuid", {"VALUE": file_guid})
    ET.SubElement(dsx_supplement, "InstallTypes", {"VALUE": "Content"})
    tags = list(source.get("product_tags") or [])
    if "DazManager" not in tags:
        tags.append("DazManager")
    ET.SubElement(dsx_supplement, "ProductTags", {"VALUE": ",".join(tags)})

    try:
        ET.indent(dsx_manifest, space="  ")
        ET.indent(dsx_supplement, space="  ")
        ET.ElementTree(dsx_manifest).write(
            str(temporary / "Manifest.dsx"), encoding="utf-8", xml_declaration=True
        )
        ET.ElementTree(dsx_supplement).write(
            str(temporary / "Supplement.dsx"), encoding="utf-8", xml_declaration=True
        )
        data = {
            "schema": 1, "generated_by": "Daz-Manager",
            "installation_id": installation_id, "global_id": global_id,
            "product_file_guid": file_guid, "product_name": product_name,
            "status": manifest.get("status", "prueba"),
            "created_at": manifest.get("created_at"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "zip_name": manifest.get("zip_nombre"), "zip_sha256": manifest.get("zip_sha256"),
            "source_metadata": source, "files": file_records,
        }
        _atomic_write_json(temporary / "metadata.json", data)
        os.replace(lp(temporary), lp(destination))
    except Exception:
        shutil.rmtree(lp(temporary), ignore_errors=True)
        raise
    return destination


def register_manual_asset(lib, product_name, files, origin="instalación detectada", extra=None):
    """Registra un asset detectado manualmente con el mismo modelo central que un ZIP."""
    ensure_dirs()
    known = registered_asset_path_owners()
    duplicates = sorted({
        str(rel) for rel in files if str(rel).casefold() in known
    }, key=str.casefold)
    if duplicates:
        raise InstallationTransactionError(
            "No se registrará de nuevo contenido que ya pertenece a assets registrados: "
            + ", ".join(duplicates[:5])
        )
    installation_id = uuid.uuid4().hex
    transaction_dir = INSTALLATIONS / installation_id
    transaction_dir.mkdir(parents=True, exist_ok=False)
    now = datetime.now().isoformat(timespec="seconds")
    file_records, owned, hashes = [], [], {}
    saved_name = None
    try:
        for rel in sorted(set(files), key=str.casefold):
            normalized, dst = _validated_install_target(lib, rel)
            if not dst.is_file():
                continue
            size, digest = _sha256_file(dst)
            file_records.append({
                "rel": normalized,
                "entry": None,
                "planned": "manual",
                "status": "installed",
                "source_size": None,
                "source_sha256": None,
                "original": None,
                "installed_size": size,
                "installed_sha256": digest,
                "reduction": None,
            })
            owned.append(normalized)
            hashes[normalized] = {"sha256": digest, "tamano": size}
        if not owned:
            raise InstallationTransactionError(
                "No hay archivos presentes que puedan registrarse para este asset."
            )
        manifest = {
            "schema": 1,
            "id": installation_id,
            "created_at": now,
            "updated_at": now,
            "status": "conservado",
            "zip": None,
            "zip_nombre": None,
            "zip_sha256": None,
            "product_name": product_name,
            "origin": origin,
            "metadata": extra or {},
            "files": file_records,
            "created_dirs": [],
        }
        manifest_path = transaction_dir / "manifest.json"
        _save_installation_manifest(manifest_path, manifest)
        result_extra = dict(extra or {})
        result_extra.update({
            "instalacion_id": installation_id,
            "asset_record_id": installation_id,
            "estado": "conservado",
            "archivo_hashes": hashes,
        })
        saved_name = save_product(product_name, owned, origin, result_extra)
        manifest["product_name"] = saved_name
        _save_installation_manifest(manifest_path, manifest)
        _write_asset_record(installation_id, manifest, result_extra)
        update_product(saved_name, asset_record_id=installation_id)
        return saved_name
    except Exception:
        if saved_name:
            saved = load_products().get(saved_name)
            if saved and saved.get("instalacion_id") == installation_id:
                path = saved.get("_path")
                if path and path.is_file():
                    path.unlink()
        _delete_asset_record(installation_id)
        shutil.rmtree(lp(transaction_dir), ignore_errors=True)
        raise


def _update_asset_record_status(installation_id, status, **fields):
    path = _asset_record_dir(installation_id) / "metadata.json"
    if not path.is_file():
        return False
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(fields)
    data["status"] = status
    data["updated_at"] = datetime.now().isoformat(timespec="seconds")
    _atomic_write_json(path, data)
    return True

def _sync_asset_file_record(installation_id, item):
    """Sincroniza el estado de un archivo en el registro central del asset."""
    path = _asset_record_dir(installation_id) / "metadata.json"
    if not path.is_file():
        return False
    data = json.loads(path.read_text(encoding="utf-8"))
    rel = item.get("rel")
    target = next(
        (entry for entry in data.get("files", [])
         if entry.get("rel", "").casefold() == str(rel).casefold()),
        None,
    )
    if target is None:
        return False
    for key in (
        "status", "installed_size", "installed_sha256", "original",
        "shared_with", "ownership_transferred", "rollback_error",
        "quarantine_path", "quarantine_size", "quarantine_sha256",
    ):
        if key in item:
            target[key] = item[key]
    target["owned"] = target.get("status") in ("installed", "replaced")
    original = target.get("original") or {}
    backup_rel = original.get("backup")
    if backup_rel:
        backup_id = original.get("backup_installation_id") or installation_id
        target["backup"] = f"instalaciones/{backup_id}/backups/{backup_rel}"
    data["updated_at"] = datetime.now().isoformat(timespec="seconds")
    _atomic_write_json(path, data)
    return True


def _asset_record_for_installation(installation_id):
    return _load_asset_records().get(str(installation_id))


def _delete_asset_record(installation_id):
    folder = _asset_record_dir(installation_id)
    if folder.is_dir():
        shutil.rmtree(lp(folder))
        return True
    return False


def _transfer_shared_asset_ownership(source_installation_id, source_item, asset_records):
    """Transfiere la propiedad a un consumidor; tolera reintentos tras escrituras parciales."""
    rel = source_item.get("rel")
    if not rel:
        return False
    for target_id, target_record in sorted(asset_records.items()):
        if target_id == source_installation_id or target_record.get("status") not in (
            "prueba", "conservado", "rollback_incomplete"
        ):
            continue
        target_file = next(
            (
                item for item in target_record.get("files", [])
                if item.get("rel", "").casefold() == rel.casefold()
                and (
                    item.get("status") == "identical"
                    or (
                        item.get("adopted_from") == source_installation_id
                        and item.get("status") in ("installed", "replaced")
                    )
                )
            ),
            None,
        )
        if target_file is None:
            continue

        original = dict(source_item.get("original") or {})
        if original:
            original["backup_installation_id"] = source_installation_id
        new_state = "replaced" if original else "installed"
        installed_size = source_item.get("installed_size")
        installed_hash = source_item.get("installed_sha256")
        target_file.update({
            "status": new_state,
            "owned": True,
            "installed_size": installed_size,
            "installed_sha256": installed_hash,
            "original": original or None,
            "backup": (
                f"instalaciones/{source_installation_id}/backups/{original['backup']}"
                if original.get("backup") else None
            ),
            "adopted_from": source_installation_id,
        })

        journal_path, journal = _load_installation_manifest(target_id)
        journal_item = next(
            (
                item for item in journal.get("files", [])
                if item.get("rel", "").casefold() == rel.casefold()
                and (
                    item.get("status") == "identical"
                    or (
                        item.get("adopted_from") == source_installation_id
                        and item.get("status") in ("installed", "replaced")
                    )
                )
            ),
            None,
        )
        if journal_item is None:
            raise InstallationTransactionError(
                f"No se pudo sincronizar la propiedad compartida de {rel!r}."
            )
        journal_item.update({
            "status": new_state,
            "installed_size": installed_size,
            "installed_sha256": installed_hash,
            "original": original or None,
            "adopted_from": source_installation_id,
        })
        # La operación es idempotente: si una de las dos escrituras falla,
        # un nuevo intento reconoce el adopted_from y termina de sincronizar.
        _save_installation_manifest(journal_path, journal)
        metadata_path = _asset_record_dir(target_id) / "metadata.json"
        target_record["updated_at"] = datetime.now().isoformat(timespec="seconds")
        _atomic_write_json(metadata_path, target_record)
        return True
    return False

def _validated_install_target(lib, rel):
    parts = _zip_safe_parts(rel)
    if not parts or len(parts) < 2:
        raise InstallationTransactionError(
            f"La ruta de destino debe contener al menos una carpeta y un archivo: {rel!r}."
        )
    normalized = "/".join(parts)
    dst = target(lib, normalized)
    if dst is None:
        raise InstallationTransactionError(f"La ruta sale de la biblioteca: {rel!r}.")

    root = Path(lib).resolve()
    current = root
    for part in parts:
        current = current / part
        junction_check = getattr(current, "is_junction", None)
        if current.is_symlink() or (junction_check and junction_check()):
            raise InstallationTransactionError(
                f"La ruta contiene un enlace o punto de reanálisis y no se modificará: {rel!r}."
            )
    return normalized, dst


def _zip_member_sha256(archive, info):
    digest = hashlib.sha256()
    size = 0
    with archive.open(info, "r") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
    if size != info.file_size:
        raise InstallationTransactionError(
            f"El tamaño leído de {info.filename!r} no coincide con el índice ZIP."
        )
    return size, digest.hexdigest()


def _commit_install_temp(tmp, dst):
    """Publica un archivo temporal en su destino mediante sustitución atómica."""
    os.replace(lp(tmp), lp(dst))

def _write_zip_member_temp(archive, info, dst, rel, max_side, installation_id, source_size, source_hash):
    """Escribe y verifica un temporal junto al destino; todavía no lo publica."""
    tmp = dst.with_name(dst.name + ".dazmgr-" + installation_id + ".tmp")
    data, reduction = None, None
    if max_side and is_texture(rel) and have_pillow():
        try:
            original = archive.read(info)
            if len(original) != source_size or hashlib.sha256(original).hexdigest() != source_hash:
                raise InstallationTransactionError(
                    f"El contenido de origen cambió durante la instalación: {rel!r}."
                )
            reduced = reduce_image(original, os.path.splitext(rel)[1], max_side)
            if reduced and len(reduced[0]) < len(original):
                data, reduction = reduced[0], (*reduced[1], *reduced[2])
        except InstallationTransactionError:
            raise
        except Exception:  # noqa: BLE001
            data, reduction = None, None

    try:
        with open(lp(tmp), "xb") as output:
            if data is not None:
                output.write(data)
            else:
                with archive.open(info, "r") as source:
                    shutil.copyfileobj(source, output, 1024 * 1024)
            output.flush()
            os.fsync(output.fileno())
        installed_size, installed_hash = _sha256_file(tmp)
        if reduction is None and (installed_size, installed_hash) != (source_size, source_hash):
            raise InstallationTransactionError(
                f"La copia temporal no coincide con el archivo ZIP: {rel!r}."
            )
        return tmp, installed_size, installed_hash, info.file_size, reduction
    except Exception:
        try:
            os.remove(lp(tmp))
        except OSError:
            pass
        raise


def _remove_product_record_for_installation(installation_id):
    removed_name = None
    for name, data in load_products().items():
        if data.get("instalacion_id") != installation_id:
            continue
        path = data.get("_path")
        if path and path.is_file():
            current = json.loads(path.read_text(encoding="utf-8"))
            if current.get("instalacion_id") == installation_id:
                path.unlink()
        removed_name = name
        break
    _delete_asset_record(installation_id)
    return removed_name


def _rollback_installation_data(
    lib,
    manifest_path,
    manifest,
    remove_product_record=False,
    quarantine_new_files=False,
):
    """Revierte solo escrituras que todavía coinciden con el hash registrado."""
    products = load_products()
    current_install_id = manifest["id"]
    current_product = next(
        (name for name, data in products.items()
         if data.get("instalacion_id") == current_install_id),
        None,
    )
    current_product_data = products.get(current_product) if current_product else None
    asset_record = _asset_record_for_installation(current_install_id)
    accepted_product = (
        asset_record.get("status") == "conservado"
        if asset_record is not None
        else bool(current_product_data and current_product_data.get("estado") == "conservado")
    )
    if quarantine_new_files and not remove_product_record:
        raise InstallationTransactionError(
            "La cuarentena solo se permite como parte de una desinstalación que retire el registro del producto."
        )
    if (
        current_product_data
        and current_product_data.get("asset_record_id") == current_install_id
        and asset_record is None
    ):
        raise InstallationTransactionError(
            "Falta el registro central AssetDatabase de este asset; no se utilizará "
            "el diario antiguo para decidir qué archivos borrar."
        )
    shared_owners = {}
    asset_records = _load_asset_records()
    registered = set(asset_records)
    for name, data in products.items():
        if name == current_product or data.get("instalacion_id") in registered:
            continue
        for rel in data.get("archivos", []):
            shared_owners.setdefault(rel.casefold(), []).append(name)
    for asset_id, record in asset_records.items():
        if asset_id == current_install_id or record.get("status") not in (
            "prueba", "conservado", "rollback_incomplete"
        ):
            continue
        owner_name = record.get("product_name") or asset_id
        for item in record.get("files", []):
            if item.get("status") in ("installed", "replaced", "identical") and item.get("rel"):
                shared_owners.setdefault(item["rel"].casefold(), []).append(owner_name)

    result = {
        "restaurados": [], "eliminados": [], "cuarentena": [],
        "compartidos": [], "conflictos": [],
    }
    if asset_record is not None:
        journal_by_rel = {
            item.get("rel", "").casefold(): item for item in manifest.get("files", [])
        }
        entries = []
        for registered_file in asset_record.get("files", []):
            merged = journal_by_rel.get(registered_file.get("rel", "").casefold())
            if merged is None:
                merged = {}
            merged.update(registered_file)
            entries.append(merged)
    else:
        entries = manifest.get("files", [])
    for item in reversed(entries):
        state = item.get("status")
        if state == "quarantined":
            rel = item.get("rel")
            quarantine_rel = item.get("quarantine_path")
            try:
                parts = _zip_safe_parts(quarantine_rel)
                if not parts:
                    raise InstallationTransactionError("Falta la ruta registrada en cuarentena.")
                quarantined_path = QUARANTINE.joinpath(*parts)
                if quarantined_path.is_symlink():
                    raise InstallationTransactionError("El archivo de cuarentena es un enlace y no se verificará.")
                quarantined_path.resolve().relative_to(QUARANTINE.resolve())
                size, digest = _sha256_file(quarantined_path)
                if (
                    size != item.get("quarantine_size")
                    or digest != item.get("quarantine_sha256")
                ):
                    raise InstallationTransactionError("El archivo en cuarentena no supera la verificación.")
                result["cuarentena"].append(rel)
            except Exception as exc:  # noqa: BLE001
                result["conflictos"].append(
                    f"{rel}: no se pudo verificar el archivo ya enviado a cuarentena: {exc}"
                )
            continue
        if state not in ("committing", "installed", "replaced"):
            continue

        rel = item.get("rel")
        if not rel:
            result["conflictos"].append("(entrada sin ruta)")
            continue
        owners = shared_owners.get(rel.casefold(), [])
        if owners:
            try:
                transferred = _transfer_shared_asset_ownership(
                    current_install_id, item, asset_records
                )
            except Exception as transfer_error:  # noqa: BLE001
                transferred = False
                item["rollback_error"] = (
                    "No se pudo completar la transferencia de propiedad compartida: "
                    f"{type(transfer_error).__name__}: {transfer_error}"
                )
            if not transferred:
                # No se retira la propiedad del registro actual si el receptor no
                # pudo confirmar journal + AssetDatabase. El rollback queda pendiente.
                result["conflictos"].append(
                    f"{rel}: no se pudo transferir la propiedad al asset dependiente; "
                    "el archivo y su respaldo se conservaron."
                )
                _sync_asset_file_record(current_install_id, item)
                _save_installation_manifest(manifest_path, manifest)
                continue
            item["status"] = "shared_preserved"
            item["shared_with"] = sorted(owners)
            item["ownership_transferred"] = True
            item["owned"] = False
            _sync_asset_file_record(current_install_id, item)
            result["compartidos"].append((rel, sorted(owners)))
            _save_installation_manifest(manifest_path, manifest)
            continue

        try:
            _normal_rel, dst = _validated_install_target(lib, rel)
            installed_hash = item.get("installed_sha256")
            original = item.get("original") or {}
            backup_rel = original.get("backup")
            backup = None
            if backup_rel:
                safe_backup_parts = _zip_safe_parts(backup_rel)
                if not safe_backup_parts:
                    raise InstallationTransactionError(
                        f"Ruta de respaldo inválida para {rel!r}."
                    )
                backup_installation_id = original.get("backup_installation_id") or current_install_id
                backup = INSTALLATIONS / backup_installation_id / "backups"
                backup = backup.joinpath(*safe_backup_parts)
                if not backup.is_file():
                    raise InstallationTransactionError(
                        f"No se encuentra el respaldo original de {rel!r}."
                    )
                backup_size, backup_hash = _sha256_file(backup)
                if (
                    backup_size != original.get("size")
                    or backup_hash != original.get("sha256")
                ):
                    raise InstallationTransactionError(
                        f"El respaldo de {rel!r} no supera la verificación de integridad."
                    )

            exists = dst.exists()
            current_hash = None
            if exists:
                if not dst.is_file():
                    raise InstallationTransactionError(
                        f"El destino dejó de ser un archivo regular: {rel!r}."
                    )
                current_size, current_hash = _sha256_file(dst)

            if state == "committing" and backup and current_hash == original.get("sha256"):
                item["status"] = "rolled_back"
                _save_installation_manifest(manifest_path, manifest)
                continue

            if exists and current_hash != installed_hash:
                raise InstallationTransactionError(
                    f"{rel}: el archivo fue modificado externamente; se conservó sin cambios."
                )

            if quarantine_new_files and not backup:
                quarantine_root = _rollback_quarantine_root(
                    manifest_path, manifest, manifest.get("product_name") or current_product or "asset"
                )
                quarantine_dst = _rollback_quarantine_destination(quarantine_root, rel)
                quarantine_rel = quarantine_dst.relative_to(QUARANTINE).as_posix()
                if quarantine_dst.exists():
                    if quarantine_dst.is_symlink():
                        raise InstallationTransactionError(
                            f"El destino de cuarentena de {rel!r} es un enlace."
                        )
                    quarantine_size, quarantine_hash = _sha256_file(quarantine_dst)
                    expected_quarantine_size = (
                        current_size if exists
                        else item.get("quarantine_size", item.get("installed_size"))
                    )
                    if (
                        (expected_quarantine_size is not None and quarantine_size != expected_quarantine_size)
                        or quarantine_hash != installed_hash
                    ):
                        raise InstallationTransactionError(
                            f"Ya existe una copia no verificable en cuarentena para {rel!r}."
                        )
                    if exists:
                        if current_hash != installed_hash:
                            raise InstallationTransactionError(
                                f"{rel}: el archivo fue modificado externamente; se conservó sin cambios."
                            )
                        _remove(dst)
                elif exists:
                    quarantine_size, quarantine_hash = _move_rollback_file_to_quarantine(
                        dst, quarantine_dst, current_size, installed_hash
                    )
                else:
                    quarantine_size, quarantine_hash = None, None

                if quarantine_size is not None:
                    item["status"] = "quarantined"
                    item["owned"] = False
                    item["quarantine_path"] = quarantine_rel
                    item["quarantine_size"] = quarantine_size
                    item["quarantine_sha256"] = quarantine_hash
                    result["cuarentena"].append(rel)
                else:
                    item["status"] = "rolled_back"
                    item["owned"] = False
                    if state == "installed":
                        result["eliminados"].append(rel)
                _sync_asset_file_record(current_install_id, item)
                _save_installation_manifest(manifest_path, manifest)
                continue

            if backup:
                dst.parent.mkdir(parents=True, exist_ok=True)
                restore_tmp = dst.with_name(
                    dst.name + ".dazmgr-restore-" + current_install_id + ".tmp"
                )
                try:
                    shutil.copy2(lp(backup), lp(restore_tmp))
                    restore_size, restore_hash = _sha256_file(restore_tmp)
                    if (
                        restore_size != original.get("size")
                        or restore_hash != original.get("sha256")
                    ):
                        raise InstallationTransactionError(
                            f"No se pudo verificar la copia temporal de {rel!r}."
                        )
                    os.replace(lp(restore_tmp), lp(dst))
                finally:
                    try:
                        os.remove(lp(restore_tmp))
                    except OSError:
                        pass
                final_size, final_hash = _sha256_file(dst)
                if (
                    final_size != original.get("size")
                    or final_hash != original.get("sha256")
                ):
                    raise InstallationTransactionError(
                        f"La restauración de {rel!r} no superó la verificación final."
                    )
                result["restaurados"].append(rel)
            elif exists:
                os.remove(lp(dst))
                result["eliminados"].append(rel)
            else:
                # El archivo nuevo ya no existe; o el destino fue retirado antes de commit.
                if state == "installed":
                    result["eliminados"].append(rel)

            item["status"] = "rolled_back"
            item["owned"] = False
            _sync_asset_file_record(current_install_id, item)
            _save_installation_manifest(manifest_path, manifest)
        except Exception as exc:  # noqa: BLE001
            item["rollback_error"] = f"{type(exc).__name__}: {exc}"
            _sync_asset_file_record(current_install_id, item)
            result["conflictos"].append(f"{rel}: {type(exc).__name__}: {exc}")
            _save_installation_manifest(manifest_path, manifest)

    if result["cuarentena"]:
        prune_empty(lib, result["cuarentena"])
    elif manifest.get("quarantine_root"):
        empty_root = QUARANTINE / manifest["quarantine_root"]
        try:
            empty_root.rmdir()
        except OSError:
            pass
        else:
            manifest.pop("quarantine_root", None)
            _save_installation_manifest(manifest_path, manifest)

    # Solo se limpian directorios creados por esta operación y que sigan vacíos.
    for rel_dir in sorted(
        manifest.get("created_dirs", []),
        key=lambda value: value.count("/"),
        reverse=True,
    ):
        parts = _zip_safe_parts(rel_dir)
        if not parts:
            continue
        folder = Path(lib).resolve().joinpath(*parts)
        try:
            folder.rmdir()
        except OSError:
            pass

    if result["conflictos"]:
        manifest["status"] = "rollback_incomplete"
        _update_asset_record_status(current_install_id, "rollback_incomplete")
    else:
        # Si el usuario ya había conservado el producto, BASE debe reflejar
        # los originales restaurados y dejar de registrar los archivos nuevos.
        if remove_product_record and accepted_product:
            baseline = load_baseline()
            if baseline is not None:
                updated_baseline = dict(baseline)
                for item in entries:
                    state = item.get("status")
                    if state not in ("rolled_back", "quarantined"):
                        continue
                    rel = item["rel"]
                    original = item.get("original") or {}
                    if original.get("backup") and state == "rolled_back":
                        dst = target(lib, rel)
                        if dst and dst.is_file():
                            stat_result = os.stat(lp(dst))
                            updated_baseline[rel.casefold()] = (
                                rel, stat_result.st_size, stat_result.st_mtime_ns
                            )
                    else:
                        updated_baseline.pop(rel.casefold(), None)
                save_baseline(updated_baseline)
        manifest["status"] = "rolled_back"
        if remove_product_record:
            _remove_product_record_for_installation(current_install_id)
        else:
            _update_asset_record_status(current_install_id, "rolled_back")
    manifest["rollback"] = result
    _save_installation_manifest(manifest_path, manifest)
    return result


def pending_installation_recovery():
    """Lista diarios interrumpidos sin modificar nada en la biblioteca."""
    recoverable = {
        "preparing", "backing_up", "installing", "registering_asset",
        "rollback_incomplete",
    }
    manual_review = {"accepting"}
    pending = []
    if not INSTALLATIONS.is_dir():
        return pending
    for folder in sorted(INSTALLATIONS.iterdir(), key=lambda p: p.name):
        if not folder.is_dir():
            continue
        path = folder / "manifest.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("id") != folder.name or data.get("schema") != 1:
                continue
            status = data.get("status")
            if status not in recoverable | manual_review:
                continue
            pending.append({
                "installation_id": folder.name,
                "product_name": data.get("product_name") or data.get("zip_nombre") or folder.name,
                "status": status,
                "recoverable": status in recoverable,
                "file_count": len(data.get("files", [])),
            })
        except (OSError, ValueError, TypeError):
            continue
    return pending


def recover_incomplete_installations(lib, installation_ids):
    """Reintenta rollback de transacciones interrumpidas, con verificación de hashes."""
    output = []
    allowed = {
        item["installation_id"]: item
        for item in pending_installation_recovery()
        if item["recoverable"]
    }
    for installation_id in dict.fromkeys(installation_ids):
        if installation_id not in allowed:
            output.append({
                "installation_id": installation_id, "success": False,
                "error": "La transacción no está marcada como recuperable.",
            })
            continue
        try:
            result = rollback_installation(
                lib, installation_id, remove_product_record=True
            )
            output.append({
                "installation_id": installation_id, "success": not bool(result["conflictos"]),
                "result": result,
            })
        except Exception as exc:  # noqa: BLE001
            output.append({
                "installation_id": installation_id, "success": False,
                "error": f"{type(exc).__name__}: {exc}",
            })
    return output


def rollback_installation(
    lib,
    installation_id,
    remove_product_record=False,
    quarantine_new_files=False,
):
    """Restaura los originales y, para assets en prueba, puede enviar lo nuevo a cuarentena."""
    manifest_path, manifest = _load_installation_manifest(installation_id)
    if manifest.get("status") == "rolled_back":
        if remove_product_record:
            _remove_product_record_for_installation(manifest["id"])
        previous_result = dict(manifest.get("rollback") or {})
        previous_result.setdefault("restaurados", [])
        previous_result.setdefault("eliminados", [])
        previous_result.setdefault("cuarentena", [])
        previous_result.setdefault("compartidos", [])
        previous_result.setdefault("conflictos", [])
        return previous_result
    quarantine_new_files = bool(
        quarantine_new_files or manifest.get("rollback_quarantine_new_files")
    )
    if quarantine_new_files:
        manifest["rollback_quarantine_new_files"] = True
        _save_installation_manifest(manifest_path, manifest)
    return _rollback_installation_data(
        lib,
        manifest_path,
        manifest,
        remove_product_record=remove_product_record,
        quarantine_new_files=quarantine_new_files,
    )


def install_package_transaction(
    lib, zpath, items, product_name, origin, extra=None, overwrite=False, max_side=None
):
    """Instala un ZIP como operación reversible con respaldo selectivo y diario.

    items: iterable de (ruta_relativa, entrada_zip, estado_vista_previa).
    La BASE no se modifica aquí: solo se actualiza al aceptar el producto.
    """
    ensure_dirs()
    installation_id = uuid.uuid4().hex
    transaction_dir = INSTALLATIONS / installation_id
    manifest_path = transaction_dir / "manifest.json"
    transaction_dir.mkdir(parents=True, exist_ok=False)

    manifest = {
        "schema": 1,
        "id": installation_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "status": "preparing",
        "zip": str(Path(zpath).resolve()),
        "zip_nombre": Path(zpath).name,
        "zip_sha256": None,
        "product_name": product_name,
        "origin": origin,
        "metadata": extra or {},
        "files": [],
        "created_dirs": [],
    }

    saved_product_name = None
    try:
        manifest["zip_sha256"] = _sha256_file(zpath)[1]
        records, seen_rel, seen_entry = [], set(), set()
        with zipfile.ZipFile(zpath, "r") as archive:
            infos = archive.infolist()
            by_name = {}
            for info in infos:
                by_name.setdefault(info.filename, []).append(info)

            for raw_item in items:
                if isinstance(raw_item, dict):
                    rel, entry, planned = (
                        raw_item.get("rel"), raw_item.get("entry"), raw_item.get("state")
                    )
                else:
                    rel, entry, planned = raw_item
                normalized, dst = _validated_install_target(lib, rel)
                key = normalized.casefold()
                if key in seen_rel:
                    raise InstallationTransactionError(
                        f"El plan contiene destinos duplicados: {normalized!r}."
                    )
                seen_rel.add(key)
                if entry in seen_entry:
                    raise InstallationTransactionError(
                        f"El plan referencia dos veces la entrada ZIP {entry!r}."
                    )
                seen_entry.add(entry)
                if planned not in ("new", "diff", "same"):
                    raise InstallationTransactionError(
                        f"Estado de vista previa no válido para {normalized!r}: {planned!r}."
                    )
                matches = by_name.get(entry, [])
                if len(matches) != 1 or matches[0].is_dir():
                    raise InstallationTransactionError(
                        f"La entrada {entry!r} no existe de forma única en el ZIP."
                    )
                info = matches[0]
                _zip_parts = _zip_safe_parts(_zip_fix_name(info))
                if not _zip_parts:
                    raise InstallationTransactionError(
                        f"La ruta de origen dentro del ZIP no es segura: {entry!r}."
                    )
                source_size, source_hash = _zip_member_sha256(archive, info)
                record = {
                    "rel": normalized,
                    "entry": entry,
                    "planned": planned,
                    "status": "planned",
                    "source_size": source_size,
                    "source_sha256": source_hash,
                    "original": None,
                    "installed_size": None,
                    "installed_sha256": None,
                    "reduction": None,
                }

                exists = dst.exists()
                if exists and not dst.is_file():
                    raise InstallationTransactionError(
                        f"El destino existe pero no es un archivo regular: {normalized!r}."
                    )
                current = _sha256_file(dst) if exists else None

                # La vista previa solo orienta la decisión. La identidad real se
                # determina ahora con SHA-256 para no aceptar CRC/caché obsoletos.
                if exists and current == (source_size, source_hash):
                    record["status"] = "identical"
                    record["current_size"], record["current_sha256"] = current
                elif planned == "same":
                    raise InstallationTransactionError(
                        f"{normalized}: el archivo cambió o desapareció desde el análisis. "
                        "Vuelve a analizar el ZIP antes de instalar."
                    )
                elif planned == "diff" and not overwrite and exists:
                    record["status"] = "omitted"
                    record["current_size"], record["current_sha256"] = current
                elif exists and planned == "new":
                    raise InstallationTransactionError(
                        f"{normalized}: apareció un archivo después del análisis. "
                        "Vuelve a analizar el ZIP antes de instalar."
                    )
                elif exists:
                    if planned != "diff":
                        raise InstallationTransactionError(
                            f"{normalized}: el destino cambió desde el análisis y no fue autorizado "
                            "para sobrescritura."
                        )
                    record["status"] = "replacement_pending"
                    record["original"] = {
                        "size": current[0],
                        "sha256": current[1],
                        "backup": normalized,
                    }
                else:
                    record["status"] = "installed"
                records.append(record)

            manifest["files"] = records
            manifest["status"] = "backing_up"
            _save_installation_manifest(manifest_path, manifest)

            # Fase 1: todos los respaldos selectivos deben quedar verificados.
            for record in records:
                if record["status"] != "replacement_pending":
                    continue
                normalized, dst = _validated_install_target(lib, record["rel"])
                original = record["original"]
                backup = transaction_dir / "backups" / Path(*normalized.split("/"))
                backup.parent.mkdir(parents=True, exist_ok=True)
                before = _sha256_file(dst)
                if before != (original["size"], original["sha256"]):
                    raise InstallationTransactionError(
                        f"{normalized}: cambió antes de crear el respaldo."
                    )
                shutil.copy2(lp(dst), lp(backup))
                backup_size, backup_hash = _sha256_file(backup)
                after = _sha256_file(dst)
                if (
                    (backup_size, backup_hash) != before
                    or after != before
                ):
                    raise InstallationTransactionError(
                        f"No se pudo crear y verificar el respaldo de {normalized!r}."
                    )
                record["original"]["backup"] = normalized
                record["status"] = "backed_up"
                _save_installation_manifest(manifest_path, manifest)

            # No se escribe en la biblioteca hasta que todos los respaldos estén listos.
            manifest["status"] = "installing"
            _save_installation_manifest(manifest_path, manifest)
            for record in records:
                if record["status"] not in ("installed", "backed_up", "replaced"):
                    continue
                normalized, dst = _validated_install_target(lib, record["rel"])
                original = record.get("original") or {}
                if original:
                    if not dst.is_file() or _sha256_file(dst) != (
                        original.get("size"), original.get("sha256")
                    ):
                        raise InstallationTransactionError(
                            f"{normalized}: el original cambió después del respaldo; se aborta."
                        )
                elif dst.exists():
                    raise InstallationTransactionError(
                        f"{normalized}: apareció un destino nuevo durante la instalación."
                    )

                # Registrar las carpetas que esta operación tendría que crear.
                root = Path(lib).resolve()
                missing_dirs = []
                parent = dst.parent
                while parent != root and not parent.exists():
                    missing_dirs.append(parent)
                    parent = parent.parent
                for folder in reversed(missing_dirs):
                    relative_dir = folder.relative_to(root).as_posix()
                    if relative_dir not in manifest["created_dirs"]:
                        manifest["created_dirs"].append(relative_dir)
                if missing_dirs:
                    _save_installation_manifest(manifest_path, manifest)
                dst.parent.mkdir(parents=True, exist_ok=True)

                info = by_name[record["entry"]][0]
                tmp, installed_size, installed_hash, original_size, reduction = (
                    _write_zip_member_temp(
                        archive,
                        info,
                        dst,
                        normalized,
                        max_side,
                        installation_id,
                        record["source_size"],
                        record["source_sha256"],
                    )
                )
                was_replaced = bool(original)
                record["installed_size"] = installed_size
                record["installed_sha256"] = installed_hash
                record["reduction"] = list(reduction) if reduction else None
                record["status"] = "committing"
                _save_installation_manifest(manifest_path, manifest)
                try:
                    _commit_install_temp(tmp, dst)
                finally:
                    try:
                        os.remove(lp(tmp))
                    except OSError:
                        pass
                if _sha256_file(dst) != (installed_size, installed_hash):
                    raise InstallationTransactionError(
                        f"La verificación del archivo instalado falló: {normalized!r}."
                    )
                record["status"] = "replaced" if was_replaced else "installed"
                _save_installation_manifest(manifest_path, manifest)

        owned = [
            record["rel"] for record in records
            if record["status"] in ("installed", "replaced")
        ]
        identical = [
            record["rel"] for record in records if record["status"] == "identical"
        ]
        omitted = [
            record["rel"] for record in records if record["status"] == "omitted"
        ]
        written_records = [
            record for record in records if record["status"] in ("installed", "replaced")
        ]
        if not owned:
            manifest["status"] = "no_changes"
            _save_installation_manifest(manifest_path, manifest)
            return {
                "instalacion_id": installation_id,
                "nombre": None,
                "escritos": [],
                "identicos": identical,
                "omitidos": omitted,
                "reemplazados": [],
                "errores": [],
                "reducidas": 0,
                "ahorro": 0,
                "tam": 0,
                "manifest": str(manifest_path),
            }

        reduced_records = [record for record in written_records if record.get("reduction")]
        original_bytes = sum(record["source_size"] for record in reduced_records)
        installed_bytes = sum(record["installed_size"] for record in reduced_records)
        saved_bytes = max(0, original_bytes - installed_bytes)
        result_extra = dict(extra or {})
        result_extra.update({
            "instalacion_id": installation_id,
            "identicos": identical,
            "omitidos": omitted,
            "estado": "prueba",
            "tamano": sum(record["installed_size"] for record in written_records),
            "archivo_hashes": {
                record["rel"]: {
                    "sha256": record["installed_sha256"],
                    "tamano": record["installed_size"],
                }
                for record in written_records
            },
        })
        if reduced_records:
            result_extra["texturas"] = {
                "max": max_side,
                "reducidas": len(reduced_records),
                "ahorro": saved_bytes,
            }
        manifest["product_name"] = product_name
        # El diario permanece en estado recuperable hasta que existan tanto el
        # registro central como su vínculo desde el índice de Productos.
        manifest["status"] = "registering_asset"
        _save_installation_manifest(manifest_path, manifest)
        saved_product_name = save_product(product_name, owned, origin, result_extra)
        manifest["product_name"] = saved_product_name
        _save_installation_manifest(manifest_path, manifest)
        asset_record_dir = _write_asset_record(installation_id, manifest, result_extra)
        update_product(saved_product_name, asset_record_id=installation_id)
        if not _update_asset_record_status(installation_id, "prueba"):
            raise InstallationTransactionError(
                "No se pudo activar el registro central del asset."
            )
        manifest["status"] = "prueba"
        _save_installation_manifest(manifest_path, manifest)

        return {
            "instalacion_id": installation_id,
            "nombre": saved_product_name,
            "escritos": owned,
            "identicos": identical,
            "omitidos": omitted,
            "reemplazados": [
                record["rel"] for record in written_records if record["status"] == "replaced"
            ],
            "errores": [],
            "reducidas": len(reduced_records),
            "ahorro": saved_bytes,
            "tam": sum(record["installed_size"] for record in written_records),
            "manifest": str(manifest_path),
            "asset_record": str(asset_record_dir),
        }
    except Exception as exc:  # noqa: BLE001
        rollback_note = ""
        try:
            if manifest_path.is_file():
                path, saved_manifest = _load_installation_manifest(installation_id)
                rollback = _rollback_installation_data(
                    lib, path, saved_manifest, remove_product_record=True
                )
                if rollback["conflictos"]:
                    rollback_note = (
                        " La reversión no pudo completarse en todos los archivos; "
                        "se conservaron los que tenían cambios externos: "
                        + "; ".join(rollback["conflictos"][:3])
                    )
                else:
                    rollback_note = " Los cambios de esta operación fueron revertidos."
            else:
                shutil.rmtree(lp(transaction_dir), ignore_errors=True)
        except Exception as rollback_exc:  # noqa: BLE001
            rollback_note = (
                " No se pudo completar la reversión automática: "
                f"{type(rollback_exc).__name__}: {rollback_exc}"
            )
        raise InstallationTransactionError(
            f"{type(exc).__name__}: {exc}.{rollback_note} "
            f"Identificador de operación: {installation_id}."
        ) from exc


def accept_product(lib, product_name):
    """Confirma un producto en prueba y solo entonces actualiza BASE."""
    products = load_products()
    data = products.get(product_name)
    if data is None:
        raise KeyError(f"No existe el producto registrado: {product_name}")
    installation_id = data.get("instalacion_id")
    asset_record = _asset_record_for_installation(installation_id) if installation_id else None
    if asset_record is not None and asset_record.get("status") == "conservado":
        return False
    if asset_record is None and data.get("estado") == "conservado":
        return False
    manifest_path, manifest = (None, None)
    if installation_id:
        manifest_path, manifest = _load_installation_manifest(installation_id)
        if manifest.get("status") not in ("prueba", "accepting", "conservado"):
            raise InstallationTransactionError(
                f"El estado de la instalación no permite conservar el producto: "
                f"{manifest.get('status')}."
            )
        manifest["status"] = "accepting"
        _save_installation_manifest(manifest_path, manifest)

    asset_record = _asset_record_for_installation(installation_id) if installation_id else None
    if data.get("asset_record_id") == installation_id and asset_record is None:
        raise InstallationTransactionError(
            "Falta el registro central AssetDatabase; no se puede conservar este asset."
        )
    accepted_files = (
        [
            item["rel"] for item in asset_record.get("files", [])
            if item.get("owned") and item.get("status") in ("installed", "replaced")
        ]
        if asset_record is not None else data.get("archivos", [])
    )
    baseline = load_baseline()
    if baseline is not None:
        updated = dict(baseline)
        for rel in accepted_files:
            dst = target(lib, rel)
            if not dst or not dst.is_file():
                continue
            stat_result = os.stat(lp(dst))
            updated[rel.casefold()] = (rel, stat_result.st_size, stat_result.st_mtime_ns)
        save_baseline(updated)

    accepted_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    update_product(product_name, estado="conservado", conservado=accepted_at)
    if manifest_path is not None:
        manifest["status"] = "conservado"
        manifest["conservado"] = accepted_at
        _save_installation_manifest(manifest_path, manifest)
        _update_asset_record_status(installation_id, "conservado", conservado=accepted_at)
    return True


def zip_texture_dims(zpath, entries):
    """[(rel, ancho, alto, tamaño)] de las texturas de un ZIP (solo lee cabeceras)."""
    out = []
    if not have_pillow():
        return out
    with zipfile.ZipFile(zpath) as z:
        for e in entries:
            if not is_texture(e["rel"]):
                continue
            try:
                with z.open(e["entry"]) as s:
                    # La mayoría de los formatos revela sus dimensiones al inicio.
                    # Leemos primero 64 KiB y solo ampliamos hasta 256 KiB si hace falta.
                    head = s.read(65536)
                    sz = image_size(head)
                    if sz is None:
                        head += s.read(196608)
                        sz = image_size(head)
            except Exception:  # noqa: BLE001
                continue
            if sz:
                out.append((e["rel"], sz[0], sz[1], e["size"]))
    return out


def estimate_reduction(dims, max_side):
    """-> (n_texturas_a_reducir, bytes_actuales_de_esas, bytes_estimados_después)"""
    n = old = new = 0
    for _r, w, h, tam in dims:
        if max(w, h) > max_side:
            k = max_side / max(w, h)
            n, old = n + 1, old + tam
            new += int(tam * (round(w * k) * round(h * k)) / (w * h))
    return n, old, new


def scan_textures(lib, max_side, only=None):
    """Texturas de Runtime/Textures (o de la lista `only`) que superan max_side.
    -> {"total": n, "grandes": [{rel, w, h, tam, nuevo}] de mayor a menor}"""
    top = str(lib)
    if only is None:
        rels = []
        for root, _d, files in os.walk(os.path.join(top, "Runtime", "Textures")):
            for f in files:
                rels.append(os.path.relpath(os.path.join(root, f), top).replace("\\", "/"))
    else:
        rels = list(only)
    rels = [r for r in rels if is_texture(r)]
    big = []
    for n, rel in enumerate(rels, 1):
        if n % 500 == 0:
            print(f"Escaneando texturas: {n}/{len(rels)}")
        p = target(lib, rel)
        try:
            with open(lp(p), "rb") as f:
                sz = image_size(f.read(262144))
            tam = os.path.getsize(lp(p))
        except OSError:
            continue
        if sz and max(sz) > max_side:
            _n, _o, nuevo = estimate_reduction([(rel, sz[0], sz[1], tam)], max_side)
            big.append({"rel": rel, "w": sz[0], "h": sz[1], "tam": tam, "nuevo": nuevo})
    big.sort(key=lambda b: -b["tam"])
    return {"total": len(rels), "grandes": big}


def sync_installation_hashes(lib, rels):
    """Registra transformaciones hechas por la propia aplicación en el diario."""
    wanted = {str(rel).casefold() for rel in rels}
    if not wanted:
        return

    for name, product in load_products().items():
        installation_id = product.get("instalacion_id")
        if not installation_id:
            continue
        try:
            manifest_path, manifest = _load_installation_manifest(installation_id)
        except (OSError, ValueError, json.JSONDecodeError):
            continue

        changed = False
        hashes = dict(product.get("archivo_hashes") or {})
        for item in manifest.get("files", []):
            rel = item.get("rel")
            if not rel or rel.casefold() not in wanted:
                continue
            if item.get("status") not in ("installed", "replaced"):
                continue
            dst = target(lib, rel)
            if not dst or not dst.is_file():
                continue
            size, digest = _sha256_file(dst)
            item["installed_size"] = size
            item["installed_sha256"] = digest
            _sync_asset_file_record(installation_id, item)
            hashes[rel] = {"sha256": digest, "tamano": size}
            changed = True

        if changed:
            _save_installation_manifest(manifest_path, manifest)
            update_product(name, archivo_hashes=hashes)


def refresh_baseline(lib, rels):
    """Actualiza BASE solo para productos que ya fueron aceptados."""
    base = load_baseline()
    if base is None:
        return
    accepted = set()
    asset_records = _load_asset_records()
    registered = set(asset_records)
    for product in load_products().values():
        if product.get("instalacion_id") in registered:
            continue
        if product.get("estado") == "prueba":
            continue
        accepted.update(rel.casefold() for rel in product.get("archivos", []))
    for record in asset_records.values():
        if record.get("status") != "conservado":
            continue
        accepted.update(
            item["rel"].casefold()
            for item in record.get("files", [])
            if item.get("owned") and item.get("rel")
        )

    changed = False
    for rel in rels:
        if str(rel).casefold() not in accepted:
            continue
        try:
            st = os.stat(lp(target(lib, rel)))
        except (OSError, TypeError):
            continue
        base[rel.casefold()] = (rel, st.st_size, st.st_mtime_ns)
        changed = True
    if changed:
        save_baseline(base)

def compress_textures(lib, rels, max_side, cancel=None, workers=3):
    """Reduce esas texturas en su sitio (sin respaldo).
    -> {"hechas", "ahorro", "cambios": {rel: bytes_ahorrados}, "errores", "cancelado"}"""
    out = {"hechas": 0, "ahorro": 0, "cambios": {}, "errores": [], "cancelado": False}

    def job(rel):
        if cancel is not None and cancel.is_set():
            return rel, None, "cancelado"
        p = target(lib, rel)
        tmp = str(p) + ".dazmgr.tmp"
        try:
            with open(lp(p), "rb") as f:
                data = f.read()
            r = reduce_image(data, os.path.splitext(rel)[1], max_side)
            if not r or len(r[0]) >= len(data):
                return rel, 0, None
            with open(lp(tmp), "wb") as o:
                o.write(r[0])
            os.replace(lp(tmp), lp(p))
            return rel, len(data) - len(r[0]), None
        except Exception as e:  # noqa: BLE001
            try:
                os.remove(lp(tmp))
            except OSError:
                pass
            return rel, None, f"{type(e).__name__}: {e}"

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for n, (rel, saved, err) in enumerate(ex.map(job, rels), 1):
            if n % 10 == 0:
                print(f"Reduciendo texturas: {n}/{len(rels)}")
            if err == "cancelado":
                out["cancelado"] = True
            elif err:
                out["errores"].append((rel, err))
            elif saved:
                out["hechas"] += 1
                out["ahorro"] += saved
                out["cambios"][rel] = saved
    sync_installation_hashes(lib, list(out["cambios"]))
    refresh_baseline(lib, list(out["cambios"]))
    mark_textures(out["cambios"], max_side)
    return out


def mark_textures(cambios, max_side):
    """Anota en cada producto cuántas texturas suyas se redujeron y cuánto se ahorró."""
    for name, d in load_products().items():
        own = {f.lower() for f in d["archivos"]}
        mine = [s for r, s in cambios.items() if r.lower() in own]
        if mine:
            old = d.get("texturas") or {}
            update_product(name, texturas={"max": max_side,
                                           "reducidas": old.get("reducidas", 0) + len(mine),
                                           "ahorro": old.get("ahorro", 0) + sum(mine)})


def restore_textures(lib, product):
    """Vuelve a extraer del ZIP original las texturas de un producto.
    -> None si el ZIP ya no está; si no, (restauradas, errores)"""
    zp = product.get("zip")
    if not zp or not os.path.isfile(zp):
        return None
    own = {f.lower() for f in product["archivos"]}
    done, errs = [], []
    with zipfile.ZipFile(zp) as z:
        for e in zip_entries(zp):
            rel = e["rel"]
            if rel.lower() in own and is_texture(rel):
                try:
                    extract_entry(z, e["entry"], target(lib, rel), rel, None)
                    done.append(rel)
                except Exception as ex:  # noqa: BLE001
                    errs.append((rel, str(ex)))
    sync_installation_hashes(lib, done)
    refresh_baseline(lib, done)
    update_product(product["nombre"], texturas=None)
    return len(done), errs


