"""Lectura de archivos DSON (.duf/.dsf) sin depender de DAZ Studio.

La primera versión es deliberadamente de solo lectura: identifica el contenedor,
lee su JSON y localiza miniaturas laterales. No modifica ni elimina contenido.
"""
from __future__ import annotations

import gzip
import json
import zlib
from pathlib import Path
from typing import Any

MAX_DSON_BYTES = 128 * 1024 * 1024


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


def find_thumbnail(path: str | Path) -> Path | None:
    """Encuentra la primera miniatura lateral existente."""
    return next((candidate for candidate in thumbnail_candidates(path) if candidate.is_file()), None)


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
            "url", "file", "filename", "image", "geometry", "uv_set"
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
