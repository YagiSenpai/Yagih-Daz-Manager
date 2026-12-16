"""Lectura y análisis de archivos DSON (.duf/.dsf) sin depender de DAZ Studio.

Identifica el contenedor, lee su JSON, localiza miniaturas laterales, resuelve
dependencias dentro de la biblioteca y calcula el impacto de enviar archivos de
un producto a cuarentena.
"""
from __future__ import annotations

from collections import deque
import gzip
import json
import re
import urllib.parse
import zlib
from pathlib import Path, PurePosixPath
from typing import Any

MAX_DSON_BYTES = 128 * 1024 * 1024
PROTECTED_DAZ_ROOTS = ("data", "runtime")
_DSON_SUFFIXES = {".duf", ".dsf"}
_EXTERNAL_SCHEME_RE = re.compile(r"^(?:https?|ftp|file|mailto|data):", re.IGNORECASE)
_DRIVE_LETTER_RE = re.compile(r"^[a-zA-Z]:[\\/]")
_DSON_NODE_PREFIX_RE = re.compile(r"^[^:/\\#?]+:(?=/|[^/\\])")


class DsonReadError(ValueError):
    """El archivo no se pudo interpretar como DSON."""


def decode_dson_bytes(raw: bytes) -> dict[str, Any]:
    """Decodifica DSON de texto o su variante comprimida con zlib."""
    if not raw:
        raise DsonReadError("El archivo está vacío.")

    candidates = [raw]
    try:
        candidates.append(zlib.decompress(raw))
    except zlib.error:
        pass
    try:
        candidates.append(gzip.decompress(raw))
    except (OSError, EOFError):
        pass

    last_error: Exception | None = None
    for candidate in candidates:
        try:
            text = candidate.decode("utf-8-sig")
            value = json.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            last_error = exc
            continue
        if not isinstance(value, dict):
            raise DsonReadError("La raíz DSON no es un objeto JSON.")
        if "asset_info" not in value and "scene" not in value and not any(key.endswith("_library") for key in value):
            raise DsonReadError("El JSON no contiene una estructura DSON reconocible.")
        return value

    raise DsonReadError(f"No se pudo descomprimir o interpretar el archivo DSON: {last_error}")


def read_dson(path: str | Path, max_bytes: int = MAX_DSON_BYTES) -> dict[str, Any]:
    """Lee un DUF/DSF, aplicando un límite para evitar cargas desproporcionadas."""
    source = Path(path)
    if source.suffix.casefold() not in {".duf", ".dsf"}:
        raise DsonReadError("Solo se admiten archivos .duf y .dsf.")
    try:
        size = source.stat().st_size
        if size > max_bytes:
            raise DsonReadError(
                f"El archivo ocupa {size:,} bytes y supera el límite de lectura "
                f"de {max_bytes:,} bytes."
            )
        return decode_dson_bytes(source.read_bytes())
    except OSError as exc:
        raise DsonReadError(f"No se pudo leer el archivo: {exc}") from exc


def thumbnail_candidates(path: str | Path) -> tuple[Path, ...]:
    """Devuelve los nombres de miniatura lateral documentados por DAZ.

    DAZ permite el sufijo discreto (.duf.png/.dsf.png) y el inclusivo (.png).
    """
    source = Path(path)
    if source.suffix.casefold() not in {".duf", ".dsf"}:
        return ()
    return (
        source.with_name(source.name + ".png"),
        source.with_suffix(".png"),
    )


def sidecar_thumbnail_paths(path: str | Path) -> tuple[Path, ...]:
    """Devuelve las miniaturas laterales existentes asociadas a un DUF/DSF.

    Incluye las variantes principales (.duf.png, .png) y las de tooltip
    (.duf.tip.png, .tip.png) empleadas por DAZ Studio.
    """
    source = Path(path)
    if source.suffix.casefold() not in _DSON_SUFFIXES:
        return ()
    candidates = (
        source.with_name(source.name + ".png"),
        source.with_suffix(".png"),
        source.with_name(source.name + ".tip.png"),
        source.with_suffix(".tip.png"),
    )
    existing: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate).casefold()
        if key in seen:
            continue
        seen.add(key)
        if candidate.is_file() and not candidate.is_symlink():
            existing.append(candidate)
    return tuple(existing)


def find_thumbnail(path: str | Path) -> Path | None:
    """Encuentra la primera miniatura lateral existente."""
    return next((candidate for candidate in thumbnail_candidates(path) if candidate.is_file()), None)


def dson_presentation(data: dict[str, Any]) -> dict[str, Any]:
    """Extrae metadatos visuales (Property Card, colores) y nombres de modificador de un DSON."""
    modifier_names: list[str] = []
    icon_large = ""
    icon_small = ""
    colors: list[tuple[int, int, int]] = []
    label = ""

    def _extract_pres(pres: Any) -> None:
        nonlocal icon_large, icon_small, label
        if not isinstance(pres, dict):
            return
        if not icon_large and isinstance(pres.get("icon_large"), str):
            icon_large = pres["icon_large"].strip()
        if not icon_small and isinstance(pres.get("icon_small"), str):
            icon_small = pres["icon_small"].strip()
        if not label and isinstance(pres.get("label"), str) and pres["label"].strip():
            label = pres["label"].strip()
        if not colors and isinstance(pres.get("colors"), list):
            for rgb in pres["colors"]:
                if (
                    isinstance(rgb, (list, tuple))
                    and len(rgb) >= 3
                    and all(isinstance(c, (int, float)) for c in rgb[:3])
                ):
                    colors.append(tuple(max(0, min(255, int(round(float(c) * 255)))) for c in rgb[:3]))

    modifiers = data.get("modifier_library")
    if isinstance(modifiers, list):
        for entry in modifiers:
            if not isinstance(entry, dict):
                continue
            for key in ("name", "id"):
                val = entry.get(key)
                if isinstance(val, str) and val.strip() and val.strip() not in modifier_names:
                    modifier_names.append(val.strip())
            if not label and isinstance(entry.get("label"), str) and entry["label"].strip():
                label = entry["label"].strip()
            _extract_pres(entry.get("presentation"))
            channel = entry.get("channel")
            if isinstance(channel, dict):
                if not label and isinstance(channel.get("label"), str) and channel["label"].strip():
                    label = channel["label"].strip()
                _extract_pres(channel.get("presentation"))

    return {
        "modifier_names": modifier_names,
        "label": label,
        "icon_large": icon_large,
        "icon_small": icon_small,
        "colors": colors,
    }


def find_dson_preview_image(
    path: str | Path,
    library: str | Path | None = None,
    *,
    extra_roots: tuple[str | Path, ...] = (),
    data: dict[str, Any] | None = None,
) -> Path | None:
    """Devuelve la miniatura lateral (.duf.png/.png) o el Property Card del morph (.dsf)."""
    sidecar = find_thumbnail(path)
    if sidecar is not None:
        return sidecar

    source = Path(path)
    if source.suffix.casefold() not in _DSON_SUFFIXES:
        return None

    parsed = data
    if parsed is None:
        try:
            parsed = read_dson(source)
        except (DsonReadError, OSError, ValueError, TypeError):
            return None

    pres = dson_presentation(parsed)
    roots: list[Path] = []
    for root in (*extra_roots, library):
        if root is not None:
            try:
                resolved_root = Path(root).expanduser().resolve()
                if resolved_root.is_dir() and resolved_root not in roots:
                    roots.append(resolved_root)
            except OSError:
                continue

    for icon_ref in (pres["icon_large"], pres["icon_small"]):
        if not icon_ref:
            continue
        relative = normalize_dson_reference(icon_ref)
        if not relative:
            continue
        for root in roots:
            resolved = _resolve_library_file(root, relative)
            if resolved is not None:
                return resolved
    return None


def dson_summary(data: dict[str, Any]) -> dict[str, Any]:
    """Extrae información descriptiva y referencias sin interpretar geometría."""
    info = data.get("asset_info")
    info = info if isinstance(info, dict) else {}
    references: set[str] = set()

    def visit(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for child_key, child in value.items():
                visit(child, str(child_key))
        elif isinstance(value, list):
            for child in value:
                visit(child, key)
        elif isinstance(value, str) and key.casefold() in {
            "url", "file", "filename", "image", "geometry", "uv_set",
            "output", "parent", "icon_large", "icon_small",
        }:
            if value and ("/" in value or "\\" in value or "#" in value):
                references.add(value)

    visit(data)
    return {
        "id": info.get("id", ""),
        "type": info.get("type", ""),
        "contributor": info.get("contributor", ""),
        "revision": info.get("revision", ""),
        "modified": info.get("modified", ""),
        "created": info.get("created", ""),
        "description": info.get("description", ""),
        "references": sorted(references, key=str.casefold),
        "root_keys": sorted(data.keys(), key=str.casefold),
    }


def is_protected_daz_path(relative_path: str | Path) -> bool:
    """Indica si una ruta pertenece a las raíces fijas de DAZ (`data/` o `Runtime/`)."""
    normalized = str(relative_path).replace("\\", "/").lstrip("/")
    parts = PurePosixPath(normalized).parts
    return bool(parts) and parts[0].casefold() in PROTECTED_DAZ_ROOTS


def is_daz_morph_path(relative_path: str | Path) -> bool:
    """Indica si una ruta corresponde a un morph `.dsf` o carpeta `Morphs/` bajo `data/`."""
    normalized = str(relative_path).replace("\\", "/").lstrip("/")
    parts = PurePosixPath(normalized).parts
    if len(parts) < 2 or parts[0].casefold() != "data":
        return False
    lowered = [part.casefold() for part in parts]
    if "morphs" not in lowered[1:]:
        return False
    last = parts[-1]
    if "." in last:
        return PurePosixPath(last).suffix.casefold() == ".dsf"
    return True


def is_quarantinable_daz_path(relative_path: str | Path) -> bool:
    """Indica si una ruta puede seleccionarse para cuarentena en Personalizar.

    Permite contenido de usuario modificable (fuera de `data/` y `Runtime/`) y
    morphs `.dsf` bajo `data/.../Morphs/...`.
    """
    return not is_protected_daz_path(relative_path) or is_daz_morph_path(relative_path)


def normalize_dson_reference(reference: str) -> str | None:
    """Convierte una URL/ruta DSON en ruta relativa segura dentro de la biblioteca.

    Admite prefijos de nodo DSON en fórmulas ERC (`Genesis8Female:/data/...#morph?value`)
    y devuelve `None` para referencias internas (`#nodo`), esquemas externos o rutas
    inseguras (absolutas de sistema o con `..`).
    """
    raw = str(reference).strip()
    if not raw or raw.startswith("#"):
        return None
    url_part = raw.split("#", 1)[0].strip()
    if not url_part:
        return None
    if "://" in url_part or _EXTERNAL_SCHEME_RE.match(url_part) or _DRIVE_LETTER_RE.match(url_part):
        return None
    if _DSON_NODE_PREFIX_RE.match(url_part):
        prefix, remainder = url_part.split(":", 1)
        if not remainder or not ("/" in remainder or "\\" in remainder):
            return None
        if len(prefix) == 1 and prefix.isalpha():
            return None
        url_part = remainder
    decoded = urllib.parse.unquote(url_part).replace("\\", "/")
    if decoded.startswith("//"):
        return None
    stripped = decoded.lstrip("/")
    if not stripped:
        return None
    pure = PurePosixPath(stripped)
    if (
        pure.is_absolute()
        or not pure.parts
        or any(part in ("", ".", "..") for part in pure.parts)
        or ":" in pure.parts[0]
    ):
        return None
    return pure.as_posix()


def resolve_dson_references(
    library: str | Path,
    references: list[str] | tuple[str, ...],
) -> list[dict[str, Any]]:
    """Resuelve referencias DSON a rutas físicas de la biblioteca y su estado."""
    library_root = Path(library).expanduser().resolve()
    resolved_items: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for ref in references:
        raw = str(ref).strip()
        if not raw or raw.startswith("#"):
            continue
        relative = normalize_dson_reference(raw)
        if relative is None:
            key = ("external", raw.casefold())
            if key in seen:
                continue
            seen.add(key)
            resolved_items.append({
                "raw": raw,
                "relative": None,
                "status": "external",
                "protected": False,
            })
            continue

        candidate = library_root.joinpath(*PurePosixPath(relative).parts)
        status = "missing"
        try:
            if candidate.is_symlink():
                resolved_path = candidate.resolve(strict=True)
                resolved_path.relative_to(library_root)
                status = "exists" if resolved_path.is_file() else "missing"
            elif candidate.is_file():
                resolved_path = candidate.resolve(strict=True)
                resolved_path.relative_to(library_root)
                status = "exists"
        except (OSError, ValueError):
            status = "external"

        key = (relative.casefold(), status)
        if key in seen:
            continue
        seen.add(key)
        resolved_items.append({
            "raw": raw,
            "relative": relative if status != "external" else None,
            "status": status,
            "protected": is_protected_daz_path(relative) if status != "external" else False,
        })

    resolved_items.sort(
        key=lambda item: (
            (item["relative"] or item["raw"]).casefold(),
            item["status"],
        )
    )
    return resolved_items


def build_product_dependency_graph(
    library: str | Path,
    relative_paths: list[str] | tuple[str, ...],
) -> dict[str, dict[str, Any]]:
    """Construye el mapa de dependencias salientes y entrantes de los DUF/DSF dados."""
    library_root = Path(library).expanduser().resolve()
    graph: dict[str, dict[str, Any]] = {}
    canonical_by_fold: dict[str, str] = {}

    for raw_rel in relative_paths:
        normalized = normalize_dson_reference(str(raw_rel))
        if not normalized or Path(normalized).suffix.casefold() not in _DSON_SUFFIXES:
            continue
        fold = normalized.casefold()
        if fold in canonical_by_fold:
            continue
        candidate = library_root.joinpath(*PurePosixPath(normalized).parts)
        try:
            if candidate.is_symlink() or not candidate.is_file():
                continue
            resolved_path = candidate.resolve(strict=True)
            resolved_path.relative_to(library_root)
        except (OSError, ValueError):
            continue
        canonical_by_fold[fold] = normalized
        graph[normalized] = {
            "protected": is_protected_daz_path(normalized),
            "outgoing": [],
            "incoming": [],
            "error": None,
        }
        try:
            data = read_dson(resolved_path)
            summary = dson_summary(data)
            graph[normalized]["outgoing"] = resolve_dson_references(
                library_root, summary["references"]
            )
        except (DsonReadError, OSError, ValueError, TypeError) as exc:
            graph[normalized]["error"] = str(exc)

    for source_rel, node in graph.items():
        for ref in node["outgoing"]:
            target_rel = ref.get("relative")
            if not target_rel:
                continue
            target_canonical = canonical_by_fold.get(target_rel.casefold())
            if target_canonical and target_canonical != source_rel:
                incoming = graph[target_canonical]["incoming"]
                if source_rel not in incoming:
                    incoming.append(source_rel)

    for node in graph.values():
        node["incoming"].sort(key=str.casefold)

    return graph


def _resolve_library_file(library_root: Path, relative: str) -> Path | None:
    """Resuelve una ruta relativa segura dentro de `library_root` si existe como archivo."""
    candidate = library_root.joinpath(*PurePosixPath(relative).parts)
    try:
        if candidate.is_symlink() or not candidate.is_file():
            return None
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(library_root)
        return resolved
    except (OSError, ValueError):
        return None


def plan_product_quarantine(
    library: str | Path,
    target_product_key: str,
    selected_relatives: list[str] | tuple[str, ...],
    all_products: list[dict[str, Any]],
) -> dict[str, Any]:
    """Calcula qué archivos de un producto pueden enviarse a cuarentena de forma segura.

    Cruza las referencias de todos los archivos `.duf`/`.dsf` registrados en
    `all_products` para:
    - Bloquear la eliminación directa de rutas protegidas (`data/` y `Runtime/`).
    - Bloquear archivos compartidos con otros productos registrados.
    - Bloquear archivos referenciados por cualquier `.duf`/`.dsf` que permanezca en
      este producto o en cualquier otro producto registrado.
    - Incluir automáticamente las miniaturas laterales exclusivas del producto.
    - Detectar en cadena los recursos exclusivos del producto (incluidos `data/` y
      `Runtime/`) que quedarían huérfanos para ofrecerlos como opción reversible.
    """
    library_root = Path(library).expanduser().resolve()
    target_product = next(
        (prod for prod in all_products if str(prod.get("key")) == str(target_product_key)),
        None,
    )
    target_name = str(target_product.get("name", target_product_key)) if target_product else str(target_product_key)
    empty_plan = {
        "product_key": str(target_product_key),
        "product_name": target_name,
        "primary_files": [],
        "sidecar_files": [],
        "orphan_resources": [],
        "blocked": [],
        "scanned_dson_count": 0,
        "read_errors": 0,
    }
    if target_product is None:
        return empty_plan

    owners_by_fold: dict[str, list[tuple[str, str]]] = {}
    canonical_by_fold: dict[str, str] = {}
    resolved_by_fold: dict[str, Path] = {}
    target_folds: set[str] = set()
    all_dson_folds: dict[str, tuple[str, str]] = {}

    for product in all_products:
        prod_key = str(product.get("key", ""))
        prod_name = str(product.get("name", prod_key))
        raw_files = product.get("files")
        if raw_files is None and "rows" in product:
            raw_files = [row[0] for row in product.get("rows", [])]
        for raw_rel in raw_files or ():
            normalized = normalize_dson_reference(str(raw_rel))
            if not normalized:
                continue
            fold = normalized.casefold()
            if fold not in canonical_by_fold:
                resolved = _resolve_library_file(library_root, normalized)
                if resolved is None:
                    continue
                canonical_by_fold[fold] = normalized
                resolved_by_fold[fold] = resolved
            owners = owners_by_fold.setdefault(fold, [])
            if not any(existing_key == prod_key for existing_key, _ in owners):
                owners.append((prod_key, prod_name))
            if prod_key == str(target_product_key):
                target_folds.add(fold)
            if Path(normalized).suffix.casefold() in _DSON_SUFFIXES and fold not in all_dson_folds:
                all_dson_folds[fold] = (prod_key, prod_name)

    selected_folds: list[str] = []
    seen_selected: set[str] = set()
    for raw_rel in selected_relatives:
        normalized = normalize_dson_reference(str(raw_rel))
        if not normalized:
            continue
        fold = normalized.casefold()
        if fold in seen_selected or fold not in target_folds:
            continue
        seen_selected.add(fold)
        selected_folds.append(fold)

    if not selected_folds:
        return empty_plan

    blocked: list[dict[str, str]] = []
    accepted_folds: set[str] = set()

    for fold in selected_folds:
        rel = canonical_by_fold[fold]
        other_owners = [
            name for key, name in owners_by_fold.get(fold, ()) if key != str(target_product_key)
        ]
        if other_owners:
            blocked.append({
                "rel": rel,
                "reason": "shared",
                "details": "Compartido con: " + ", ".join(other_owners),
            })
            continue
        if not is_quarantinable_daz_path(rel):
            blocked.append({
                "rel": rel,
                "reason": "protected",
                "details": (
                    "Ruta protegida (data/ o Runtime/); solo se retira si es un morph en "
                    "data/.../Morphs/ o si queda huérfana al eliminar los .duf que la usan."
                ),
            })
            continue
        accepted_folds.add(fold)

    if not accepted_folds:
        blocked.sort(key=lambda item: item["rel"].casefold())
        empty_plan["blocked"] = blocked
        return empty_plan

    outgoing_by_fold: dict[str, set[str]] = {}
    incoming_by_fold: dict[str, set[str]] = {}
    read_errors = 0

    for dson_fold in all_dson_folds:
        resolved = resolved_by_fold[dson_fold]
        try:
            data = read_dson(resolved)
            summary = dson_summary(data)
            refs = resolve_dson_references(library_root, summary["references"])
        except (DsonReadError, OSError, ValueError, TypeError):
            read_errors += 1
            outgoing_by_fold[dson_fold] = set()
            continue
        targets: set[str] = set()
        for ref in refs:
            rel_target = ref.get("relative")
            if not rel_target:
                continue
            target_fold = rel_target.casefold()
            if target_fold != dson_fold:
                targets.add(target_fold)
                incoming_by_fold.setdefault(target_fold, set()).add(dson_fold)
        outgoing_by_fold[dson_fold] = targets

    # Punto fijo: si un archivo candidato es referenciado por cualquier DSON restante
    # (de este producto o de otro producto registrado), queda protegido y pasa a formar
    # parte de los archivos restantes.
    changed = True
    while changed and accepted_folds:
        changed = False
        for fold in sorted(accepted_folds, key=lambda key: canonical_by_fold[key].casefold()):
            referrers = [
                src for src in incoming_by_fold.get(fold, ())
                if src not in accepted_folds
            ]
            if not referrers:
                continue
            accepted_folds.remove(fold)
            changed = True
            formatted_refs: list[str] = []
            for src in sorted(referrers, key=lambda key: canonical_by_fold[key].casefold())[:4]:
                _src_key, src_prod_name = all_dson_folds[src]
                formatted_refs.append(f"{src_prod_name} → {canonical_by_fold[src]}")
            extra = f" (+{len(referrers) - 4} más)" if len(referrers) > 4 else ""
            blocked.append({
                "rel": canonical_by_fold[fold],
                "reason": "referenced",
                "details": "Referenciado por: " + "; ".join(formatted_refs) + extra,
            })

    def _is_exclusive_to_target(fold: str) -> bool:
        owners = owners_by_fold.get(fold, ())
        return bool(owners) and all(key == str(target_product_key) for key, _ in owners)

    def _file_size(fold: str) -> int:
        try:
            return resolved_by_fold[fold].stat().st_size
        except OSError:
            return 0

    def _collect_sidecars(dson_fold: str, excluded: set[str]) -> list[str]:
        found: list[str] = []
        for thumb in sidecar_thumbnail_paths(resolved_by_fold[dson_fold]):
            try:
                rel_thumb = thumb.resolve(strict=True).relative_to(library_root).as_posix()
            except (OSError, ValueError):
                continue
            thumb_fold = rel_thumb.casefold()
            if thumb_fold in excluded or not _is_exclusive_to_target(thumb_fold):
                continue
            if any(src not in excluded for src in incoming_by_fold.get(thumb_fold, ())):
                continue
            found.append(thumb_fold)
        return found

    sidecar_folds: set[str] = set()
    for fold in accepted_folds:
        for thumb_fold in _collect_sidecars(fold, accepted_folds | sidecar_folds):
            sidecar_folds.add(thumb_fold)

    # Recursos exclusivos del producto que quedarían huérfanos (siguiendo cadenas
    # DUF -> data/*.dsf -> Runtime/Textures/*).
    removed_with_orphans: set[str] = set(accepted_folds) | set(sidecar_folds)
    orphan_folds: set[str] = set()
    queue: deque[str] = deque(accepted_folds)
    visited_sources: set[str] = set(accepted_folds)

    while queue:
        src_fold = queue.popleft()
        for target_fold in outgoing_by_fold.get(src_fold, ()):
            if target_fold in removed_with_orphans or target_fold not in canonical_by_fold:
                continue
            if not _is_exclusive_to_target(target_fold):
                continue
            referrers = incoming_by_fold.get(target_fold, ())
            if any(ref_src not in removed_with_orphans for ref_src in referrers):
                continue
            orphan_folds.add(target_fold)
            removed_with_orphans.add(target_fold)
            if target_fold in all_dson_folds and target_fold not in visited_sources:
                visited_sources.add(target_fold)
                queue.append(target_fold)
                for thumb_fold in _collect_sidecars(target_fold, removed_with_orphans):
                    orphan_folds.add(thumb_fold)
                    removed_with_orphans.add(thumb_fold)

    primary_files = [
        {"rel": canonical_by_fold[fold], "size": _file_size(fold)}
        for fold in sorted(accepted_folds, key=lambda key: canonical_by_fold[key].casefold())
    ]
    sidecar_files = [
        {"rel": canonical_by_fold[fold], "size": _file_size(fold)}
        for fold in sorted(sidecar_folds, key=lambda key: canonical_by_fold[key].casefold())
    ]
    orphan_resources = [
        {
            "rel": canonical_by_fold[fold],
            "size": _file_size(fold),
            "protected": is_protected_daz_path(canonical_by_fold[fold]),
        }
        for fold in sorted(orphan_folds, key=lambda key: canonical_by_fold[key].casefold())
    ]
    blocked.sort(key=lambda item: item["rel"].casefold())

    return {
        "product_key": str(target_product_key),
        "product_name": target_name,
        "primary_files": primary_files,
        "sidecar_files": sidecar_files,
        "orphan_resources": orphan_resources,
        "blocked": blocked,
        "scanned_dson_count": len(all_dson_folds),
        "read_errors": read_errors,
    }
