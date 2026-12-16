#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Interfaz PySide6 de Yagih Daz Manager.

Migración de la GUI Tkinter original. Conserva los cinco flujos principales:
instalación ZIP, detección manual, productos, cuarentena y texturas.
La lógica de archivos sigue en core.manager.
"""
from __future__ import annotations

import html
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import traceback
import uuid
import zlib
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Optional

from PySide6.QtCore import QByteArray, QEvent, QObject, QRunnable, QThreadPool, Qt, QTimer, Signal, QSize, QPoint, QRect, QRectF, QUrl, QPropertyAnimation, QParallelAnimationGroup, QEasingCurve, Property
from PySide6.QtGui import QColor, QFont, QBrush, QImage, QImageReader, QIcon, QPainter, QPixmap, QPixmapCache, QDesktopServices
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QListWidget,
    QStackedWidget,
    QSpinBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QStyleFactory,
)

from core import manager as dm
from ui.asset_customization import (
    AssetCustomizationWidget,
    PersonalizarRestoreDialog,
    _group_restore_entries,
)
from ui.widgets import InteractiveButton


# Paleta Catppuccin Mocha.
BG = "#1e1e2e"
DARK = "#181825"
LINE = "#313244"
FG = "#cdd6f4"
COMMENT = "#a6adc8"
CYAN = "#89dceb"
GREEN = "#a6e3a1"
ORANGE = "#fab387"
PINK = "#f5c2e7"
PURPLE = "#cba6f7"
RED = "#f38ba8"
YELLOW = "#f9e2af"
FONT_FAMILY = "Consolas"

# Iconos Lucide Outline embebidos: no requieren descargas ni archivos externos.
LUCIDE_TAB_ICONS = {
    "Instalar ZIP": "package-open",
    "Detección manual": "scan-search",
    "Productos": "boxes",
    "Cuarentena": "archive",
    "Texturas": "image",
    "Personalizar": "layers",
}
LUCIDE_ICON_PATHS = {
    "package-open": (
        '<path d="M12 22v-9" />'
        '<path d="M15.17 2.21a1.67 1.67 0 0 1 1.63 0L21 4.57a1.93 1.93 0 0 1 0 3.36L8.82 14.79a1.66 1.66 0 0 1-1.64 0L3 12.43a1.93 1.93 0 0 1 0-3.36z" />'
        '<path d="M20 13v3.87a2.06 2.06 0 0 1-1.11 1.83l-6 3.08a1.93 1.93 0 0 1-1.78 0l-6-3.08A2.06 2.06 0 0 1 4 16.87V13" />'
        '<path d="M21 12.43a1.93 1.93 0 0 0 0-3.36L8.83 2.2a1.64 1.64 0 0 0-1.63 0L3 4.57a1.93 1.93 0 0 0 0 3.36l12.18 6.86a1.64 1.64 0 0 0 1.63 0z" />'
    ),
    "scan-search": (
        '<path d="M3 7V5a2 2 0 0 1 2-2h2" />'
        '<path d="M17 3h2a2 2 0 0 1 2 2v2" />'
        '<path d="M21 17v2a2 2 0 0 1-2 2h-2" />'
        '<path d="M7 21H5a2 2 0 0 1-2-2v-2" />'
        '<circle cx="12" cy="12" r="3" />'
        '<path d="m16 16-1.9-1.9" />'
    ),
    "boxes": (
        '<path d="M2.97 12.92A2 2 0 0 0 2 14.63v3.24a2 2 0 0 0 .97 1.71l3 1.8a2 2 0 0 0 2.06 0L12 19v-5.5l-5-3z" />'
        '<path d="m7 16.5-4.74-2.85" />'
        '<path d="m7 16.5 5-3" />'
        '<path d="M7 16.5v5.17" />'
        '<path d="M12 13.5V19l3.97 2.38a2 2 0 0 0 2.06 0l3-1.8a2 2 0 0 0 .97-1.71v-3.24a2 2 0 0 0-.97-1.71L17 10.5z" />'
        '<path d="m17 16.5-5-3" />'
        '<path d="m17 16.5 4.74-2.85" />'
        '<path d="M17 16.5v5.17" />'
        '<path d="M7.97 4.42A2 2 0 0 0 7 6.13v4.37l5 3 5-3V6.13a2 2 0 0 0-.97-1.71l-3-1.8a2 2 0 0 0-2.06 0z" />'
        '<path d="M12 8 7.26 5.15" />'
        '<path d="m12 8 4.74-2.85" />'
        '<path d="M12 13.5V8" />'
    ),
    "archive": (
        '<rect width="20" height="5" x="2" y="3" rx="1" />'
        '<path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8" />'
        '<path d="M10 12h4" />'
    ),
    "image": (
        '<rect width="18" height="18" x="3" y="3" rx="2" ry="2" />'
        '<circle cx="9" cy="9" r="2" />'
        '<path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21" />'
    ),
    "layers": (
        '<path d="m12 2 8 4.5-8 4.5-8-4.5 8-4.5Z" />'
        '<path d="m4 12 8 4.5 8-4.5" />'
        '<path d="m4 16.5 8 4.5 8-4.5" />'
    ),
    # Geometría oficial de Lucide `settings` (lucide-static 1.91.0, licencia ISC).
    "settings": (
        '<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915" />'
        '<circle cx="12" cy="12" r="3" />'
    ),
}
_LUCIDE_ICON_CACHE: dict[tuple[str, str, int], QIcon] = {}


def _lucide_markup(name: str, color: str, size: int) -> Optional[str]:
    """Devuelve el SVG de un icono Lucide embebido, o None si no existe."""
    paths = LUCIDE_ICON_PATHS.get(name)
    if paths is None:
        return None
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{paths}</svg>'
    )


def _lucide_pixmap(name: str, color: str, size: int, rotation: float = 0.0, scale: int = 4) -> QPixmap:
    """Renderiza un icono Lucide nítido y, opcionalmente, rotado sobre su centro.

    El lienzo conserva siempre el mismo tamaño (`size` px lógicos): el icono gira
    dentro de él en vez de ampliar el pixmap, de modo que no se encoge ni se
    deforma durante la animación. Se dibuja a `scale` veces la resolución y se
    marca con devicePixelRatio para que Qt lo reduzca con suavizado.
    """
    markup = _lucide_markup(name, color, size)
    if markup is None:
        return QPixmap()
    renderer = QSvgRenderer(QByteArray(markup.encode("utf-8")))
    if not renderer.isValid():
        return QPixmap()
    side = size * scale
    pixmap = QPixmap(side, side)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.translate(side / 2, side / 2)
    painter.rotate(rotation)
    painter.translate(-side / 2, -side / 2)
    renderer.render(painter, QRectF(0, 0, side, side))
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def _lucide_icon(name: str, color: str, size: int = 20) -> QIcon:
    """Renderiza un icono Lucide monocromo a QIcon para las pestañas."""
    key = (name, color, size)
    cached = _LUCIDE_ICON_CACHE.get(key)
    if cached is not None:
        return cached

    markup = _lucide_markup(name, color, size)
    if markup is None:
        return QIcon()
    renderer = QSvgRenderer(QByteArray(markup.encode("utf-8")))
    if not renderer.isValid():
        return QIcon()
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    icon = QIcon(pixmap)
    _LUCIDE_ICON_CACHE[key] = icon
    return icon

MAX_TREE_FILES = 3000
DEFAULT_LIBRARY = Path(r"C:\Users\Public\Documents\My DAZ 3D Library")

STATE_TEXT = {
    "new": "nuevo",
    "same": "ya existe (igual)",
    "diff": "existe (distinto)",
    "present": "",
    "missing": "no está en la librería",
    "reducir": "se reducirá",
}
STATE_COLORS = {
    "product": CYAN,
    "prueba": YELLOW,
    "dir": PURPLE,
    "new": GREEN,
    "same": COMMENT,
    "diff": ORANGE,
    "missing": RED,
    "present": FG,
    "reducir": ORANGE,
}


def crc32_file(path: Path | str) -> int:
    crc = 0
    with open(dm.lp(path), "rb") as stream:
        while True:
            chunk = stream.read(1 << 20)
            if not chunk:
                break
            crc = zlib.crc32(chunk, crc)
    return crc & 0xFFFFFFFF


def _file_signature(file_stat: os.stat_result) -> tuple[int, int, int, int, int]:
    """Firma de archivo para invalidar el CRC cache cuando cambia el archivo."""
    return (
        int(file_stat.st_size),
        int(file_stat.st_mtime_ns),
        int(getattr(file_stat, "st_ctime_ns", 0)),
        int(getattr(file_stat, "st_dev", 0)),
        int(getattr(file_stat, "st_ino", 0)),
    )


def _load_crc_cache() -> dict[str, list[int]]:
    """Carga CRC previamente calculados; los datos se validan contra stat antes de usarlos."""
    path = dm.DATA_DIR / "crc_cache.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        entries = data.get("files", {}) if isinstance(data, dict) else {}
        return {
            str(key): [int(value) for value in record]
            for key, record in entries.items()
            if isinstance(record, list) and len(record) == 6
        }
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _cached_crc32_file(
    path: Path | str,
    file_stat: os.stat_result,
    cache: dict[str, list[int]],
    dirty: set[str],
) -> int:
    """Reutiliza el CRC si identidad, tamaño y marcas temporales no han cambiado."""
    normalized = os.path.normcase(os.path.abspath(str(dm.lp(path))))
    signature = _file_signature(file_stat)
    cached = cache.get(normalized)
    if cached is not None and tuple(cached[:5]) == signature:
        return cached[5]

    crc = crc32_file(path)
    try:
        current_stat = os.stat(dm.lp(path))
    except OSError:
        return crc
    if _file_signature(current_stat) == signature:
        cache[normalized] = [*signature, crc]
        dirty.add(normalized)
    return crc


def _save_crc_cache(cache: dict[str, list[int]]) -> None:
    """Guarda la caché de forma atómica; un fallo aquí no interrumpe el análisis."""
    path = dm.DATA_DIR / "crc_cache.json"
    temporary = path.with_name(path.name + ".tmp")
    try:
        dm.ensure_dirs()
        temporary.write_text(
            json.dumps({"version": 1, "files": cache}, separators=(",", ":")),
            encoding="utf-8",
        )
        os.replace(dm.lp(temporary), dm.lp(path))
    except OSError:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def guess_name(rels: list[str], library: Optional[Path] = None) -> Optional[str]:
    """Obtiene el nombre comercial desde Runtime/Support/*.dsx cuando existe."""
    for rel in sorted(rels, key=str.casefold):
        parts = rel.replace("\\", "/").split("/")
        if (
            len(parts) < 3
            or parts[0].casefold() != "runtime"
            or parts[1].casefold() != "support"
            or not parts[-1].casefold().endswith(".dsx")
        ):
            continue
        raw = b""
        if library is not None:
            path = Path(library).joinpath(*parts)
            try:
                if path.is_file() and path.stat().st_size <= dm.MAX_DSX_BYTES:
                    raw = path.read_bytes()
            except OSError:
                pass
        name = dm.dsx_product_name(raw, parts[-1])
        if name:
            return name
    return None


def _new_unregistered_paths(
    current: dict[str, tuple[str, int, int]],
    baseline: dict[str, tuple[str, int, int]],
    registered_owners: dict[str, list[str]],
) -> list[str]:
    """Nuevos respecto a BASE que todavía no están registrados por ningún asset."""
    return sorted(
        value[0]
        for key, value in current.items()
        if key.casefold() not in baseline
        and key.casefold() not in registered_owners
    )


def _changed_unregistered_paths(
    current: dict[str, tuple[str, int, int]],
    baseline: dict[str, tuple[str, int, int]],
    registered_owners: dict[str, list[str]],
) -> list[str]:
    """Detecta sobrescrituras manuales sin mezclar cambios de assets gestionados."""
    return sorted(
        value[0]
        for key, value in current.items()
        if key.casefold() in baseline
        and key.casefold() not in registered_owners
        and (baseline[key.casefold()][1], baseline[key.casefold()][2])
        != (value[1], value[2])
    )


def _zip_destination_conflicts(
    plan: list[dict[str, Any]],
) -> list[tuple[str, list[str]]]:
    """Encuentra destinos duplicados entre paquetes, incluso si comparten nombre comercial."""
    destinations: dict[str, dict[str, str]] = {}
    for product in plan:
        package_id = str(product.get("path") or product["name"])
        display = f"{product['name']} [{Path(package_id).name}]" if product.get("path") else product["name"]
        for row in product["rows"]:
            destinations.setdefault(row[0].casefold(), {})[package_id] = display
    return [
        (path, sorted(packages.values(), key=str.casefold))
        for path, packages in sorted(destinations.items())
        if len(packages) > 1
    ]



POSER_CONTENT_EXTENSIONS = {
    ".cr2", ".crz", ".pz2", ".pz3", ".pp2", ".ppz", ".hr2", ".hd2",
    ".mc6", ".mt5", ".lt2", ".fc2", ".fcz", ".cm2",
}


def _library_relative_parts(value: str) -> Optional[list[str]]:
    """Normaliza una ruta relativa de la biblioteca y rechaza traversal/absolutas."""
    raw = str(value).replace("\\", "/")
    if not raw or raw.startswith("/") or (len(raw) > 1 and raw[1] == ":"):
        return None
    parts = raw.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    return parts


def _library_candidate(library: Path | str, parts: list[str]) -> Optional[Path]:
    root = Path(library).resolve()
    candidate = root.joinpath(*parts)
    try:
        candidate.resolve().relative_to(root)
    except (OSError, ValueError):
        return None
    return candidate


def _content_library_target(
    library: Path | str,
    rels: tuple[str, ...] | list[str] = (),
    selected_rel: Optional[str] = None,
    selected_is_directory: bool = False,
) -> Optional[tuple[str, str]]:
    """Devuelve (native|poser, ruta relativa) de una carpeta visible en Content Library."""
    base = Path(library)
    if not base.is_dir():
        return None

    if selected_rel and selected_is_directory:
        parts = _library_relative_parts(selected_rel)
        candidate = _library_candidate(base, parts) if parts else None
        if candidate is not None and candidate.is_dir():
            if (
                len(parts) >= 2
                and parts[0].casefold() == "runtime"
                and parts[1].casefold() == "libraries"
            ):
                return "poser", "/".join(parts[2:])
            if parts[0].casefold() not in dm.SUPPORT_TOP:
                return "native", "/".join(parts)

    def target_for_file(rel: str) -> Optional[tuple[str, str]]:
        parts = _library_relative_parts(rel)
        candidate = _library_candidate(base, parts) if parts else None
        if candidate is None or not candidate.is_file():
            return None

        extension = candidate.suffix.casefold()
        is_poser_library = (
            len(parts) >= 3
            and parts[0].casefold() == "runtime"
            and parts[1].casefold() == "libraries"
        )
        if is_poser_library and (
            extension in POSER_CONTENT_EXTENSIONS or extension in dm.DAZ_ITEMS
        ):
            return "poser", "/".join(parts[2:-1])

        if parts[0].casefold() in dm.SUPPORT_TOP:
            return None
        if extension in dm.DAZ_ITEMS:
            return "native", "/".join(parts[:-1])
        return None

    if selected_rel and not selected_is_directory:
        target = target_for_file(selected_rel)
        if target:
            return target

    for rel in rels:
        target = target_for_file(rel)
        if target:
            return target
    return None


def _content_library_label(library_name: str, target: tuple[str, str]) -> str:
    mode, relative_path = target
    if mode == "native":
        parts = [part for part in relative_path.split("/") if part]
        return dm.daz_path(library_name, parts)
    parts = ["Poser Formats", library_name, "Libraries"]
    parts.extend(part for part in relative_path.split("/") if part)
    return " > ".join(parts)


def _build_daz_content_library_script(
    mode: str,
    relative_path: str,
    library_root: str,
) -> str:
    """Crea un DAZ Script que navega a la raíz mapeada exacta y su carpeta."""
    if mode not in ("native", "poser"):
        raise ValueError("Tipo de carpeta de Content Library no compatible.")
    folder = str(relative_path).replace("\\", "/").strip("/")
    if folder and (
        folder.startswith("/")
        or (len(folder) > 1 and folder[1] == ":")
        or any(part in ("", ".", "..") for part in folder.split("/"))
    ):
        raise ValueError("La ruta de Content Library debe ser relativa y segura.")
    root = str(Path(library_root).resolve()).replace("\\", "/").rstrip("/")
    if not root:
        raise ValueError("La raíz de biblioteca no es válida.")

    encoded_path = json.dumps(folder, ensure_ascii=False)
    encoded_root = json.dumps(root, ensure_ascii=False)
    is_native = "true" if mode == "native" else "false"
    relative_prefix = "" if mode == "native" else "Runtime/Libraries/"
    script = r'''(function() {
    var oPaneMgr = MainWindow.getPaneMgr();
    var oPane = oPaneMgr ? oPaneMgr.findPane("DzContentLibraryPane") : null;
    if (!oPane) {
        MessageBox.critical(
            "No se encontró el panel Content Library. Actívalo desde Window > Panes (Tabs).",
            "Daz-Manager",
            "&OK"
        );
        return;
    }

    try {
        var oContentMgr = App.getContentMgr();
        var oAssetMgr = App.getAssetMgr();
        if (!oContentMgr || !oAssetMgr) throw "No se pudo acceder al administrador de contenido.";
        oContentMgr.refresh(false);

        var bNative = __IS_NATIVE__;
        var sLibraryRoot = __LIBRARY_ROOT__;
        var sExpectedRoot = String(sLibraryRoot).replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();
        var nCount = bNative
            ? oContentMgr.getNumContentDirectories()
            : oContentMgr.getNumPoserDirectories();
        var sMappedRoot = "";

        for (var n = 0; n < nCount; n += 1) {
            var sCandidate = bNative
                ? oContentMgr.getContentDirectoryPath(n)
                : oContentMgr.getPoserDirectoryPath(n);
            var sNormalized = String(sCandidate).replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();
            if (sNormalized === sExpectedRoot) {
                sMappedRoot = String(sCandidate).replace(/\\/g, "/").replace(/\/+$/, "");
                break;
            }
        }

        if (!sMappedRoot) {
            var sFormat = bNative ? "DAZ Studio Formats" : "Poser Formats";
            MessageBox.warning(
                "La biblioteca configurada en Daz-Manager no está registrada en DAZ Studio como " +
                sFormat + ". Comprueba Window > Content Directory Manager.",
                "Daz-Manager",
                "&OK"
            );
            return;
        }

        var sBase = bNative ? sMappedRoot : sMappedRoot + "/Runtime/Libraries";
        var sRelative = __RELATIVE_PREFIX__ + __RELATIVE_PATH__;
        var aRelativeParts = sRelative ? sRelative.split("/") : [];
        var oRootId = bNative ? oAssetMgr.getStudioDirID() : oAssetMgr.getPoserDirID();
        var aIdPath = [oRootId, sBase];

        for (var i = 0; i < aRelativeParts.length; i += 1) {
            aIdPath.push(
                String("%1/%2").arg(sBase).arg(aRelativeParts.slice(0, i + 1).join("/"))
            );
        }

        oPaneMgr.showPane(oPane);
        oPane.setVisible(true);
        oPane.browseToIDPath(aIdPath);
        oPane.updateContainer(aIdPath);
    } catch (e) {
        MessageBox.critical(
            "No se pudo navegar en Content Library: " + e,
            "Daz-Manager",
            "&OK"
        );
    }
})();'''
    return (
        script
        .replace("__IS_NATIVE__", is_native)
        .replace("__LIBRARY_ROOT__", encoded_root)
        .replace("__RELATIVE_PREFIX__", json.dumps(relative_prefix, ensure_ascii=False))
        .replace("__RELATIVE_PATH__", encoded_path)
    )



def _extract_daz_content_folders(
    library_root: Path | str,
    relative_paths: list[str] | tuple[str, ...],
) -> list[tuple[str, str]]:
    """Devuelve pares únicos `(modo, carpeta_relativa)` visibles en Content Library.

    Omite `data/` y rutas de `Runtime/` fuera de `Runtime/Libraries/`. Si la carpeta
    exacta fue podada por quedar vacía, sube al ancestro existente dentro de la biblioteca.
    """
    root = Path(library_root).expanduser().resolve()
    folders: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for raw in relative_paths:
        normalized = str(raw).replace("\\", "/").strip("/")
        parts = PurePosixPath(normalized).parts
        if len(parts) < 2 or any(part in ("", ".", "..") for part in parts):
            continue
        first = parts[0].casefold()
        if first == "data":
            continue
        if first == "runtime":
            if len(parts) < 3 or parts[1].casefold() != "libraries":
                continue
            mode = "poser"
            dir_parts = list(parts[2:-1])
            base_prefix = root / "Runtime" / "Libraries"
        else:
            mode = "native"
            dir_parts = list(parts[:-1])
            base_prefix = root

        while dir_parts and not base_prefix.joinpath(*dir_parts).is_dir():
            dir_parts.pop()
        rel_folder = "/".join(dir_parts)
        key = (mode, rel_folder.casefold())
        if key in seen:
            continue
        seen.add(key)
        folders.append((mode, rel_folder))
    folders.sort(key=lambda item: (item[0], item[1].casefold()))
    return folders


def _build_daz_content_library_refresh_script(
    library_root: Path | str | None = None,
    target_folders: list[tuple[str, str]] | tuple[tuple[str, str], ...] | None = None,
) -> str:
    """Crea un DAZ Script que refresca Content Library (solo carpetas afectadas si se indican)."""
    if library_root is not None and target_folders:
        root = str(Path(library_root).resolve()).replace("\\", "/").rstrip("/")
        if root:
            targets_payload = [
                {"native": mode == "native", "folder": folder}
                for mode, folder in target_folders
            ]
            script = r'''(function() {
    try {
        var oPaneMgr = MainWindow.getPaneMgr();
        var oPane = oPaneMgr ? oPaneMgr.findPane("DzContentLibraryPane") : null;
        var oContentMgr = App.getContentMgr();
        var oAssetMgr = App.getAssetMgr();
        if (!oContentMgr) throw "No se pudo acceder al administrador de contenido.";
        if (!oPane || !oAssetMgr) {
            oContentMgr.refresh(false);
            if (oAssetMgr) oAssetMgr.updateFolderBasedContainers();
            return;
        }

        var sExpectedRoot = String(__LIBRARY_ROOT__).replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();
        var findMappedRoot = function(bNative) {
            var nCount = bNative
                ? oContentMgr.getNumContentDirectories()
                : oContentMgr.getNumPoserDirectories();
            for (var n = 0; n < nCount; n += 1) {
                var sCandidate = bNative
                    ? oContentMgr.getContentDirectoryPath(n)
                    : oContentMgr.getPoserDirectoryPath(n);
                var sNorm = String(sCandidate).replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();
                if (sNorm === sExpectedRoot) {
                    return String(sCandidate).replace(/\\/g, "/").replace(/\/+$/, "");
                }
            }
            return "";
        };

        var aTargets = __TARGET_FOLDERS__;
        var bUpdatedAny = false;
        for (var t = 0; t < aTargets.length; t += 1) {
            var bNative = Boolean(aTargets[t].native);
            var sMappedRoot = findMappedRoot(bNative);
            if (!sMappedRoot) continue;
            var sBase = bNative ? sMappedRoot : sMappedRoot + "/Runtime/Libraries";
            var sRel = String(aTargets[t].folder || "").replace(/^\/+|\/+$/g, "");
            var aParts = sRel ? sRel.split("/") : [];
            var oRootId = bNative ? oAssetMgr.getStudioDirID() : oAssetMgr.getPoserDirID();
            var aIdPath = [oRootId, sBase];
            for (var i = 0; i < aParts.length; i += 1) {
                aIdPath.push(
                    String("%1/%2").arg(sBase).arg(aParts.slice(0, i + 1).join("/"))
                );
            }
            oPane.updateContainer(aIdPath);
            bUpdatedAny = true;
        }
        if (!bUpdatedAny) {
            oContentMgr.refresh(false);
            oAssetMgr.updateFolderBasedContainers();
        }
    } catch (e) {
        MessageBox.critical(
            "No se pudo actualizar Content Library: " + e,
            "Daz-Manager",
            "&OK"
        );
    }
})();'''
            return (
                script
                .replace("__LIBRARY_ROOT__", json.dumps(root, ensure_ascii=False))
                .replace("__TARGET_FOLDERS__", json.dumps(targets_payload, ensure_ascii=False))
            )

    return r'''(function() {
    try {
        var oContentMgr = App.getContentMgr();
        var oAssetMgr = App.getAssetMgr();
        if (!oContentMgr) throw "No se pudo acceder al administrador de contenido.";
        oContentMgr.refresh(false);
        if (oAssetMgr) oAssetMgr.updateFolderBasedContainers();
    } catch (e) {
        MessageBox.critical(
            "No se pudo actualizar Content Library: " + e,
            "Daz-Manager",
            "&OK"
        );
    }
})();'''


def _daz_instance_args(command_line: str) -> list[str]:
    """Reutiliza el nombre de instancia de DAZ Studio cuando ya está ejecutándose."""
    match = re.search(
        r"""(?:^|\s)-instanceName\s+(?:"([^"]+)"|'([^']+)'|(\S+))""",
        str(command_line),
        flags=re.IGNORECASE,
    )
    if not match:
        return []
    name = next((value for value in match.groups() if value), "")
    return ["-instanceName", name] if name else []


def _registered_daz_studio_executable() -> Optional[Path]:
    """Localiza DAZ Studio sin asumir una carpeta de instalación fija."""
    try:
        import winreg
    except ImportError:
        return None

    registry_locations = (
        (winreg.HKEY_CURRENT_USER, r"Software\DAZ\Studio4\InstallPath-64", ""),
        (winreg.HKEY_CURRENT_USER, r"Software\DAZ\Studio4", "InstallPath-64"),
        (winreg.HKEY_CURRENT_USER, r"Software\DAZ\Studio4", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\DAZ\Studio4\InstallPath-64", ""),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\DAZ\Studio4", "InstallPath-64"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\DAZ\Studio4", "InstallPath"),
    )
    for hive, key_path, value_name in registry_locations:
        try:
            with winreg.OpenKey(hive, key_path) as key:
                value, _ = winreg.QueryValueEx(key, value_name)
            if not value:
                continue
            candidate = Path(str(value).strip().strip('"'))
            if candidate.is_dir():
                candidate = candidate / "DAZStudio.exe"
            if candidate.is_file():
                return candidate
        except (OSError, TypeError, ValueError):
            continue

    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        root = os.environ.get(variable)
        if root:
            candidate = Path(root) / "DAZ 3D" / "DAZStudio4" / "DAZStudio.exe"
            if candidate.is_file():
                return candidate
    return None


def _find_daz_studio_launch_target(
    allow_launch_when_closed: bool = True,
) -> tuple[Optional[Path], list[str], str]:
    """Obtiene ejecutable e instancia; puede exigir que DAZ Studio ya esté abierto."""
    if os.name != "nt":
        return None, [], "La navegación automática a Content Library solo está disponible en Windows."

    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return None, [], "No se pudo consultar la instancia abierta de DAZ Studio (PowerShell no está disponible)."

    query = (
        "$items = @(Get-CimInstance -ClassName Win32_Process "
        "-Filter \"Name = 'DAZStudio.exe'\" | "
        "Select-Object -Property ExecutablePath,CommandLine); "
        "if ($items.Count -gt 0) { $items | ConvertTo-Json -Compress }"
    )
    try:
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", query],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, [], f"No se pudo consultar DAZ Studio: {exc}"

    if result.returncode != 0:
        return None, [], "No se pudo consultar la instancia abierta de DAZ Studio."

    raw = result.stdout.strip()
    processes: list[dict[str, str]] = []
    if raw:
        try:
            data = json.loads(raw)
            processes = data if isinstance(data, list) else [data]
        except json.JSONDecodeError:
            return None, [], "DAZ Studio respondió con información de proceso no válida."

    if processes:
        candidates: list[tuple[Path, list[str]]] = []
        for process in processes:
            executable = process.get("ExecutablePath")
            if executable:
                candidates.append((
                    Path(executable),
                    _daz_instance_args(process.get("CommandLine", "")),
                ))
        if not candidates:
            return None, [], "No se pudo identificar la ruta de la instancia abierta de DAZ Studio."

        unique = {
            (str(executable).casefold(), tuple(arguments))
            for executable, arguments in candidates
        }
        if len(unique) > 1:
            default_instances = [item for item in candidates if not item[1]]
            if len(default_instances) == 1:
                return default_instances[0][0], default_instances[0][1], ""
            return None, [], (
                "Hay varias instancias de DAZ Studio abiertas. Deja abierta una sola "
                "instancia para elegir con seguridad dónde mostrar el asset."
            )
        return candidates[0][0], candidates[0][1], ""

    if not allow_launch_when_closed:
        return None, [], ""
    executable = _registered_daz_studio_executable()
    if executable:
        return executable, [], ""
    return None, [], (
        "No se encontró DAZStudio.exe. Abre DAZ Studio o verifica su instalación "
        "en el registro de Windows."
    )


def _show_in_content_library(
    library: Path | str,
    target: Optional[tuple[str, str]],
) -> tuple[bool, str]:
    """Envía a DAZ Studio la navegación a la carpeta que contiene el asset."""
    if not target:
        return False, "Este producto no contiene un asset visible en Content Library."
    mode, relative_path = target
    if mode not in ("native", "poser"):
        return False, "El tipo de carpeta de Content Library no es válido."

    parts = _library_relative_parts(relative_path) if relative_path else []
    if relative_path and parts is None:
        return False, "La ruta de Content Library no es válida."
    folder_parts = parts or []
    if mode == "poser":
        folder_parts = ["Runtime", "Libraries", *folder_parts]
    folder = _library_candidate(library, folder_parts)
    if folder is None or not folder.is_dir():
        return False, "La carpeta del asset ya no existe en la biblioteca."

    executable, instance_args, error = _find_daz_studio_launch_target()
    if executable is None:
        return False, error

    script_path = Path(tempfile.gettempdir()) / (
        f"DazManager_ContentLibrary_{uuid.uuid4().hex}.dsa"
    )
    try:
        script_path.write_text(
            _build_daz_content_library_script(mode, relative_path, str(Path(library).resolve())),
            encoding="utf-8",
        )
        subprocess.Popen(
            [str(executable), *instance_args, str(script_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, ValueError) as exc:
        try:
            script_path.unlink(missing_ok=True)
        except OSError:
            pass
        return False, f"No se pudo enviar la navegación a DAZ Studio: {exc}"
    return True, ""


def _cleanup_old_daz_temp_scripts(max_age_seconds: float = 600.0) -> int:
    """Elimina scripts temporales DazManager_*.dsa antiguos en %TEMP% para evitar acumulación."""
    removed = 0
    temp_dir = Path(tempfile.gettempdir())
    cutoff = datetime.now().timestamp() - max(0.0, float(max_age_seconds))
    try:
        candidates = list(temp_dir.glob("DazManager_*.dsa"))
    except OSError:
        return 0
    for path in candidates:
        try:
            if path.is_file() and path.stat().st_mtime <= cutoff:
                path.unlink(missing_ok=True)
                removed += 1
        except OSError:
            continue
    return removed


def _personalizar_restore_count(entries: list[dict[str, Any]] | None = None) -> int:
    """Devuelve el número de productos con archivos restaurables en Personalizar."""
    source = dm.list_personalizar_quarantines() if entries is None else entries
    return len(_group_restore_entries(source))


def _refresh_daz_content_library(
    library: Path | str,
    relative_paths: list[str] | tuple[str, ...] | None = None,
) -> tuple[str, str]:
    """Actualiza Content Library en una instancia abierta; nunca inicia DAZ solo para refrescar."""
    if not Path(library).is_dir():
        return "error", "La biblioteca configurada ya no está disponible."

    executable, instance_args, error = _find_daz_studio_launch_target(
        allow_launch_when_closed=False
    )
    if executable is None:
        return ("error", error) if error else ("closed", "")

    target_folders: list[tuple[str, str]] | None = None
    if relative_paths is not None:
        target_folders = _extract_daz_content_folders(library, relative_paths)
        if not target_folders:
            return "data_only", ""

    _cleanup_old_daz_temp_scripts()
    script_path = Path(tempfile.gettempdir()) / (
        f"DazManager_ContentLibraryRefresh_{uuid.uuid4().hex}.dsa"
    )
    try:
        script_path.write_text(
            _build_daz_content_library_refresh_script(
                library_root=library if target_folders else None,
                target_folders=target_folders,
            ),
            encoding="utf-8",
        )
        subprocess.Popen(
            [str(executable), *instance_args, str(script_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, ValueError) as exc:
        try:
            script_path.unlink(missing_ok=True)
        except OSError:
            pass
        return "error", f"No se pudo enviar la actualización a DAZ Studio: {exc}"
    if target_folders:
        return "refreshed_folders", str(len(target_folders))
    return "refreshed", ""


def _infer_daz_figure_hints(file_path: Path | str) -> list[str]:
    """Infiere pistas de generación de figura DAZ a partir de la ruta del archivo."""
    norm = str(file_path).replace("\\", "/").casefold()
    hints: list[str] = []
    patterns = (
        (("genesis 8/female", "genesis 8 female", "genesis8female", "g8f"), ["genesis 8 female", "genesis8female", "genesis 8"]),
        (("genesis 8/male", "genesis 8 male", "genesis8male", "g8m"), ["genesis 8 male", "genesis8male", "genesis 8"]),
        (("genesis 8.1/female", "genesis 8.1 female", "genesis8_1female"), ["genesis 8.1 female", "genesis 8 female", "genesis 8"]),
        (("genesis 8.1/male", "genesis 8.1 male", "genesis8_1male"), ["genesis 8.1 male", "genesis 8 male", "genesis 8"]),
        (("genesis 9", "genesis9", "/g9/"), ["genesis 9", "genesis9"]),
        (("genesis 3/female", "genesis 3 female", "genesis3female", "g3f"), ["genesis 3 female", "genesis3female", "genesis 3"]),
        (("genesis 3/male", "genesis 3 male", "genesis3male", "g3m"), ["genesis 3 male", "genesis3male", "genesis 3"]),
        (("genesis 2/female", "genesis 2 female", "genesis2female", "g2f"), ["genesis 2 female", "genesis2female", "genesis 2"]),
        (("genesis 2/male", "genesis 2 male", "genesis2male", "g2m"), ["genesis 2 male", "genesis2male", "genesis 2"]),
        (("genesis 8", "genesis8"), ["genesis 8", "genesis8"]),
    )
    for needles, targets in patterns:
        if any(needle in norm for needle in needles):
            for target in targets:
                if target not in hints:
                    hints.append(target)
    return hints


_DAZ_FIND_FIGURE_JS = r'''
        function isRootFigure(oCand) {
            if (!oCand || !oCand.inherits || !oCand.inherits("DzFigure")) return false;
            var oParent = oCand.getNodeParent ? oCand.getNodeParent() : null;
            return !(oParent && oParent.inherits && oParent.inherits("DzFigure"));
        }
        function nodeMatchesHint(oCand, sHint) {
            var sLabel = String(oCand.getLabel ? oCand.getLabel() : "").toLowerCase();
            var sName = String(oCand.name || "").toLowerCase();
            return sLabel.indexOf(sHint) >= 0 || sName.indexOf(sHint) >= 0;
        }
        function findMorphProperty(oFig, aTargets, aLower) {
            var oObj = oFig && oFig.getObject ? oFig.getObject() : null;
            if (oObj) {
                for (var m = 0; m < oObj.getNumModifiers(); m += 1) {
                    var oMod = oObj.getModifier(m);
                    if (!oMod) continue;
                    var sModName = String(oMod.name || "").toLowerCase();
                    var sModLabel = String(oMod.getLabel ? oMod.getLabel() : "").toLowerCase();
                    if (aLower.indexOf(sModName) >= 0 || (sModLabel && aLower.indexOf(sModLabel) >= 0)) {
                        if (oMod.getValueChannel) return oMod.getValueChannel();
                    }
                }
            }
            if (oFig && oFig.findProperty) {
                for (var j = 0; j < aTargets.length; j += 1) {
                    var oFound = oFig.findProperty(aTargets[j]);
                    if (oFound) return oFound;
                }
            }
            return null;
        }
        function selectBestFigure(aHints, aTargets, aLower) {
            var oSel = Scene.getPrimarySelection();
            if (oSel && oSel.inherits && oSel.inherits("DzBone")) {
                var oSkel = oSel.getSkeleton();
                if (oSkel) oSel = oSkel;
            }
            if (oSel && isRootFigure(oSel)) {
                if (!aTargets || findMorphProperty(oSel, aTargets, aLower)) {
                    return oSel;
                }
            }
            var aNodes = Scene.getNodeList();
            var aRoots = [];
            for (var i = 0; i < aNodes.length; i += 1) {
                if (isRootFigure(aNodes[i])) aRoots.push(aNodes[i]);
            }
            if (aTargets && aTargets.length) {
                for (var h = 0; h < aHints.length; h += 1) {
                    for (var r = 0; r < aRoots.length; r += 1) {
                        if (nodeMatchesHint(aRoots[r], aHints[h]) && findMorphProperty(aRoots[r], aTargets, aLower)) {
                            Scene.selectAllNodes(false);
                            aRoots[r].select(true);
                            return aRoots[r];
                        }
                    }
                }
                for (var r2 = 0; r2 < aRoots.length; r2 += 1) {
                    if (findMorphProperty(aRoots[r2], aTargets, aLower)) {
                        Scene.selectAllNodes(false);
                        aRoots[r2].select(true);
                        return aRoots[r2];
                    }
                }
            }
            for (var h2 = 0; h2 < aHints.length; h2 += 1) {
                for (var r3 = 0; r3 < aRoots.length; r3 += 1) {
                    if (nodeMatchesHint(aRoots[r3], aHints[h2])) {
                        Scene.selectAllNodes(false);
                        aRoots[r3].select(true);
                        return aRoots[r3];
                    }
                }
            }
            if (aRoots.length > 0) {
                Scene.selectAllNodes(false);
                aRoots[0].select(true);
                return aRoots[0];
            }
            return oSel;
        }
'''


def _build_daz_preview_script(
    file_path: Path | str,
    *,
    is_morph: bool = False,
    modifier_names: list[str] | tuple[str, ...] | None = None,
    desired_value: float | None = None,
) -> str:
    """Genera un DAZ Script que autoselecciona la figura compatible y prueba morph o .duf."""
    hints = _infer_daz_figure_hints(file_path)
    if is_morph:
        names = [str(n).strip() for n in (modifier_names or ()) if str(n).strip()]
        if not names:
            names = [Path(file_path).stem]
        script = r'''(function() {
    try {''' + _DAZ_FIND_FIGURE_JS + r'''
        var aHints = __FIGURE_HINTS__;
        var aTargets = __MORPH_NAMES__;
        var aLower = [];
        for (var i = 0; i < aTargets.length; i += 1) {
            aLower.push(String(aTargets[i]).toLowerCase());
        }
        var oNode = selectBestFigure(aHints, aTargets, aLower);
        if (!oNode) {
            MessageBox.information(
                "No se encontró ninguna figura abierta en DAZ Studio para probar este morph.",
                "Yagih Daz Manager",
                "&OK"
            );
            return;
        }
        var oProp = findMorphProperty(oNode, aTargets, aLower);
        if (!oProp) {
            MessageBox.information(
                "No se encontró este morph en la figura (" + oNode.getLabel() + ").\n" +
                "Comprueba que corresponda a esa generación de figura.",
                "Yagih Daz Manager",
                "&OK"
            );
            return;
        }
        var vDesired = __DESIRED_VALUE__;
        var nCurrent = oProp.getValue ? oProp.getValue() : 0.0;
        var nNext = (vDesired === null) ? (Math.abs(nCurrent) > 0.001 ? 0.0 : 1.0) : Number(vDesired);
        oProp.setValue(nNext);
    } catch (e) {
        MessageBox.critical("No se pudo probar el morph: " + e, "Yagih Daz Manager", "&OK");
    }
})();'''
        return (
            script
            .replace("__FIGURE_HINTS__", json.dumps(hints, ensure_ascii=False))
            .replace("__MORPH_NAMES__", json.dumps(names, ensure_ascii=False))
            .replace("__DESIRED_VALUE__", "null" if desired_value is None else json.dumps(float(desired_value)))
        )

    abs_path = str(Path(file_path).resolve()).replace("\\", "/")
    script = r'''(function() {
    try {''' + _DAZ_FIND_FIGURE_JS + r'''
        var aHints = __FIGURE_HINTS__;
        selectBestFigure(aHints, null, null);
        var oContentMgr = App.getContentMgr();
        if (!oContentMgr) throw "No se pudo acceder al administrador de contenido.";
        oContentMgr.openFile(__FILE_PATH__, true);
    } catch (e) {
        MessageBox.critical("No se pudo aplicar el archivo en DAZ Studio: " + e, "Yagih Daz Manager", "&OK");
    }
})();'''
    return (
        script
        .replace("__FIGURE_HINTS__", json.dumps(hints, ensure_ascii=False))
        .replace("__FILE_PATH__", json.dumps(abs_path, ensure_ascii=False))
    )


def _send_daz_script_to_running_instance(script_text: str, prefix: str) -> tuple[str, str]:
    executable, instance_args, error = _find_daz_studio_launch_target(
        allow_launch_when_closed=False
    )
    if executable is None:
        return ("error", error) if error else ("closed", "")
    _cleanup_old_daz_temp_scripts()
    script_path = Path(tempfile.gettempdir()) / f"{prefix}_{uuid.uuid4().hex}.dsa"
    try:
        script_path.write_text(script_text, encoding="utf-8")
        subprocess.Popen(
            [str(executable), *instance_args, str(script_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, ValueError) as exc:
        try:
            script_path.unlink(missing_ok=True)
        except OSError:
            pass
        return "error", f"No se pudo enviar el script a DAZ Studio: {exc}"
    return "sent", ""


def _content_library_refresh_note(result: tuple[str, str]) -> str:
    status, message = result
    if status == "refreshed_folders":
        return f"Se actualizó en DAZ Studio solo la carpeta afectada ({message})."
    if status == "data_only":
        return "Los cambios afectan a archivos internos en data/ (morphs/geometría): recarga la figura o escena en DAZ Studio para verlos en Shaping."
    if status == "refreshed":
        return "Content Library se actualizó en DAZ Studio."
    if status == "error":
        return "No se pudo actualizar Content Library automáticamente: " + (message or "error desconocido")
    return ""


class WorkerSignals(QObject):
    finished = Signal(object, object)


class Worker(QRunnable):
    """Ejecuta una tarea Python fuera del hilo de la interfaz."""

    def __init__(self, work: Callable[[], Any]) -> None:
        super().__init__()
        self.work = work
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            self.signals.finished.emit(self.work(), None)
        except Exception as exc:
            self.signals.finished.emit(None, (exc, traceback.format_exc()))


class DropZone(QFrame):
    """Zona de arrastrar/soltar ZIP con interacción visual sencilla."""

    files_dropped = Signal(list)
    clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(82)
        self.setObjectName("DropZone")
        self._active = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)
        self.title = QLabel("Arrastra aquí tus ZIP")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.subtitle = QLabel("o pulsa aquí para elegir uno o varios archivos")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle.setStyleSheet(f"color: {COMMENT}; font-size: 9pt;")
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)
        self._apply_style()

    def _apply_style(self) -> None:
        color = GREEN if self._active else PURPLE
        self.setStyleSheet(
            f"QFrame#DropZone {{ background: {DARK}; border: 2px dashed {color}; }}"
            f"QFrame#DropZone QLabel {{ color: {FG if not self._active else GREEN}; }}"
        )

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if any(url.isLocalFile() and url.toLocalFile().lower().endswith(".zip") for url in urls):
                self._active = True
                self._apply_style()
                event.acceptProposedAction()
                return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._active = False
        self._apply_style()
        event.accept()

    def dropEvent(self, event) -> None:
        self._active = False
        self._apply_style()
        paths = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.isLocalFile() and url.toLocalFile().lower().endswith(".zip")
        ]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class LocationsDialog(QDialog):
    """Resumen de instalación y rutas equivalentes en Content Library."""

    def __init__(
        self,
        parent: "DazManagerWindow",
        products: list[tuple[str, list[str], Optional[str]]],
        title: str = "Instalado",
        note: str = "",
    ) -> None:
        super().__init__(parent)
        self.app = parent
        self.first_content_target: Optional[tuple[str, str]] = None
        self.setWindowTitle(title)
        self.setMinimumSize(650, 420)
        self.resize(760, 540)
        self.setModal(True)

        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("DialogTitle")
        layout.addWidget(heading)
        if note:
            note_label = QLabel(note)
            note_label.setWordWrap(True)
            note_label.setStyleSheet(f"color: {YELLOW};")
            layout.addWidget(note_label)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setStyleSheet(
            f"QTextBrowser {{ background: {DARK}; color: {FG}; border: 0; padding: 10px; }}"
        )
        chunks = []
        lib_name = parent.lib.name if parent.lib else "My Library"
        for name, rels, extra in products:
            chunks.append(f'<p style="color:{CYAN};font-weight:bold;font-size:11pt;">{html.escape(name)}</p>')
            if extra:
                chunks.append(f'<p style="color:{YELLOW};">{html.escape(extra)}</p>')
            chunks.append(f'<p style="color:{COMMENT};">Búscalo en Daz Studio, pestaña Content Library:</p>')
            views = dm.daz_view(rels)
            for view in views[:6]:
                path_text = dm.daz_path(lib_name, view["ruta"])
                chunks.append(f'<p style="color:{GREEN};margin-left:12px;">{html.escape(path_text)}</p>')
                if view["items"]:
                    text = ", ".join(view["items"])
                    if view["mas"]:
                        text += f" (+{view['mas']} más)"
                    chunks.append(f'<p style="margin-left:12px;">Verás: {html.escape(text)}</p>')
                if view["subs"]:
                    chunks.append(
                        f'<p style="color:{COMMENT};margin-left:12px;">Subcarpetas: '
                        f'{html.escape(", ".join(view["subs"]))}</p>'
                    )
            if not views:
                chunks.append(
                    f'<p style="color:{YELLOW};">No aparece como ítem: son archivos de soporte '
                    '(por ejemplo morphs, que se usan desde Parameters).</p>'
                )
            if self.first_content_target is None and parent.lib is not None:
                self.first_content_target = _content_library_target(parent.lib, rels)
        browser.setHtml("".join(chunks))
        layout.addWidget(browser, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        open_button = InteractiveButton("Mostrar en Content Library")
        open_button.clicked.connect(self._open_first)
        open_button.setEnabled(self.first_content_target is not None)
        close_button = InteractiveButton("Cerrar")
        close_button.setObjectName("AccentButton")
        close_button.clicked.connect(self.accept)
        buttons.addWidget(open_button)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    def _open_first(self) -> None:
        if self.first_content_target is None or self.app.lib is None:
            return
        success, message = _show_in_content_library(self.app.lib, self.first_content_target)
        if not success:
            self.app.info("Content Library", message, "warn")


class SearchResultsDialog(QDialog):
    """Resultados de búsqueda y acción opcional de cuarentena."""

    def __init__(self, parent: "DazManagerWindow", keyword: str, rows: list[tuple]) -> None:
        super().__init__(parent)
        self.app = parent
        self.keyword = keyword
        self.rows = rows
        self.setWindowTitle(f"Resultados: {keyword}")
        self.resize(850, 560)
        layout = QVBoxLayout(self)
        label = QLabel(f"{len(rows)} archivos contienen «{keyword}» en su ruta.")
        label.setObjectName("InfoLabel")
        layout.addWidget(label)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["Archivo / ruta", "Archivos", "Tamaño", "Estado"])
        self.tree.setUniformRowHeights(True)
        self.tree.setAlternatingRowColors(True)
        root = QTreeWidgetItem([f"Resultados para «{keyword}»", str(len(rows)), "", ""])
        root.setData(0, Qt.ItemDataRole.UserRole, "search-results")
        self.tree.addTopLevelItem(root)
        for rel, size, state in rows[:MAX_TREE_FILES]:
            item = QTreeWidgetItem([rel, "", dm.human(size), STATE_TEXT.get(state, "")])
            item.setData(0, Qt.ItemDataRole.UserRole, {"kind": "file", "rel": rel})
            item.setForeground(0, QBrush(QColor(STATE_COLORS.get(state, FG))))
            root.addChild(item)
        root.setExpanded(True)
        layout.addWidget(self.tree, 1)

        footer = QHBoxLayout()
        move_button = InteractiveButton("Mover todo a cuarentena…")
        move_button.setObjectName("DangerButton")
        move_button.clicked.connect(self._move_all)
        close_button = InteractiveButton("Cerrar")
        close_button.clicked.connect(self.accept)
        footer.addWidget(move_button)
        footer.addStretch(1)
        footer.addWidget(close_button)
        layout.addLayout(footer)

    def _move_all(self) -> None:
        if not self.app.confirm(
            "Mover a cuarentena",
            f"Se moverán {len(self.rows)} archivos a cuarentena. Podrás restaurarlos después.",
            "Mover",
            "warn",
        ):
            return
        if not self.app.daz_ok():
            return
        rels = [row[0] for row in self.rows]
        self.accept()

        def work():
            _dest, moved, errors = dm.quarantine(
                self.app.lib, rels, "busqueda_" + self.keyword
            )
            dm.forget(moved)
            return moved, errors

        self.app.run_bg(work, self.app._report_move_result, "Moviendo archivos...")


class RotatingSettingsButton(InteractiveButton):
    """Botón de engranaje Lucide con rotación animable."""

    def __init__(self, *args, icon_name: str, color: str, size: int = 18, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._icon_name = icon_name
        self._icon_color = color
        self._icon_size = size
        self._rotation = 0.0
        self.setIconSize(QSize(size, size))
        self._refresh_icon()

    def _refresh_icon(self) -> None:
        pixmap = _lucide_pixmap(self._icon_name, self._icon_color, self._icon_size, self._rotation)
        if not pixmap.isNull():
            self.setIcon(QIcon(pixmap))

    def getRotation(self) -> float:
        return self._rotation

    def setRotation(self, value: float) -> None:
        self._rotation = float(value)
        self._refresh_icon()

    rotation = Property(float, getRotation, setRotation)


class SettingsDialog(QDialog):
    """Menú desplegable de configuración, anclado al engranaje."""

    def __init__(
        self,
        parent: QWidget,
        config: dict[str, Any],
        library: Optional[Path],
        on_change_library: Optional[Callable[[], None]] = None,
    ):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("SettingsPopover")
        self.setWindowTitle("Configuración de Yagih Daz Manager")
        self.resize(900, 650)
        self.setMinimumSize(420, 320)
        self.setModal(False)
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.reset_tab_order_requested = False
        self.library = library
        self._anchor_button = getattr(parent, "settings_button", None)
        self._change_library_callback = (
            on_change_library
            if on_change_library is not None
            else getattr(parent, "on_change_lib", None)
        )
        self._animation: Optional[QParallelAnimationGroup] = None
        self._event_filter_installed = False
        self._closing_animated = False
        self._pending_result = QDialog.DialogCode.Rejected
        self.setStyleSheet(
            f"""
            QDialog#SettingsPopover {{
                background: {BG}; border: 1px solid {LINE}; border-radius: 12px;
            }}
            QDialog#SettingsPopover, QDialog#SettingsPopover QWidget {{
                font-family: "{FONT_FAMILY}"; font-size: 10pt; color: {FG};
            }}
            QDialog#SettingsPopover QLabel#TitleLabel {{
                color: {PINK}; font-size: 12pt; font-weight: bold;
            }}
            QDialog#SettingsPopover QLabel#HintLabel {{ color: {COMMENT}; }}
            QDialog#SettingsPopover QLabel#PathLabel {{ color: {CYAN}; }}
            QDialog#SettingsPopover QListWidget {{
                background: {DARK}; color: {FG}; border: 1px solid {LINE};
                font-size: 10.5pt; outline: 0;
            }}
            QDialog#SettingsPopover QListWidget::item {{ padding: 7px 6px; }}
            QDialog#SettingsPopover QListWidget::item:selected {{
                background: {LINE}; color: {PURPLE};
            }}
            QDialog#SettingsPopover QPushButton#SettingsCloseButton {{
                color: {COMMENT}; background: {DARK}; border: 1px solid {LINE};
                border-radius: 7px; font-size: 18px; padding: 0;
                min-height: 32px; max-height: 32px;
            }}
            """
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)
        header = QHBoxLayout()
        self.close_button = InteractiveButton("×")
        self.close_button.setObjectName("SettingsCloseButton")
        self.close_button.setFixedSize(34, 34)
        self.close_button.setStyleSheet(
            f"QPushButton {{ color: {COMMENT}; background: {DARK}; border: 1px solid {LINE}; "
            f"border-radius: 7px; font-size: 18px; padding: 0; "
            f"min-height: 32px; max-height: 32px; }}"
            f"QPushButton:hover {{ color: {FG}; border-color: {PURPLE}; }}"
        )
        self.close_button.setToolTip("Cerrar configuración")
        self.close_button.clicked.connect(self.reject)
        header.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignLeft)
        heading = QLabel("Configuración")
        heading.setObjectName("TitleLabel")
        header.addWidget(heading)
        header.addStretch(1)
        root.addLayout(header)
        self.body_scroll_area = QScrollArea()
        self.body_scroll_area.setObjectName("SettingsBodyScrollArea")
        self.body_scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.body_scroll_area.setWidgetResizable(True)
        self.body_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.body_container = QWidget()
        body = QHBoxLayout(self.body_container)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        self.categories = QListWidget()
        self.categories.setFixedWidth(195)
        self.categories.addItems([
            "Biblioteca", "Interfaz", "Vistas previas",
            "Instalación", "Cuarentena", "Datos y mantenimiento",
        ])
        self.pages = QStackedWidget()
        body.addWidget(self.categories)
        body.addWidget(self.pages, 1)
        self.body_scroll_area.setWidget(self.body_container)
        root.addWidget(self.body_scroll_area, 1)
        self._library_page()
        self._interface_page(config)
        self._previews_page(config)
        self._install_page(config)
        self._quarantine_page(config)
        self._data_page()
        self.categories.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.categories.setCurrentRow(0)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        if buttons.button(QDialogButtonBox.StandardButton.Ok):
            buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Guardar")
        if buttons.button(QDialogButtonBox.StandardButton.Cancel):
            buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        root.addWidget(buttons)

    def _anchor_geometry(self) -> QRect:
        button = self._anchor_button
        if button is None:
            parent = self.parentWidget()
            origin = parent.mapToGlobal(QPoint(20, 20)) if parent else QPoint(20, 20)
            return QRect(origin, QSize(2, 2))
        center = button.mapToGlobal(button.rect().center())
        return QRect(center.x() - 1, center.y() - 1, 2, 2)

    def _target_geometry(self) -> QRect:
        parent = self.parentWidget()
        button = self._anchor_button

        if parent is not None:
            # La geometría del QWidget principal está en coordenadas de pantalla al
            # convertir su origen local. El panel nunca debe dimensionarse con el monitor.
            parent_origin = parent.mapToGlobal(QPoint(0, 0))
            window_rect = QRect(parent_origin, parent.size())
            anchor_center = (
                button.mapToGlobal(button.rect().center())
                if button is not None
                else window_rect.center()
            )
        else:
            window_rect = QRect()
            anchor_center = QPoint(0, 0)

        screen = QApplication.screenAt(anchor_center)
        if screen is None and parent is not None:
            screen = QApplication.screenAt(window_rect.center())
        screen = screen or QApplication.primaryScreen()
        available = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        # El margen de 50 px se mide desde la ventana de Yagih Daz Manager, no desde
        # los bordes del monitor. En una ventana menor que 100 px se reduce a 0
        # para no colocar el panel fuera de su contenedor.
        margin = 50
        if parent is None:
            bounds = available
        else:
            bounds = window_rect

        margin_x = margin if bounds.width() > margin * 2 else 0
        margin_y = margin if bounds.height() > margin * 2 else 0
        target = QRect(
            bounds.left() + margin_x,
            bounds.top() + margin_y,
            max(1, bounds.width() - margin_x * 2),
            max(1, bounds.height() - margin_y * 2),
        )

        # Si la ventana cruza el borde de un monitor, usamos solo la intersección
        # visible. Si está completamente fuera de pantalla no existe un rectángulo
        # que satisfaga ambas restricciones; mantenemos el panel dentro de la ventana.
        visible_target = target.intersected(available)
        if not visible_target.isEmpty():
            return visible_target
        return target

    def _prepare_target_geometry(self, target: QRect) -> None:
        # Mantiene 420 × 320 como tamaño mínimo de diseño. Si la ventana no ofrece
        # ese espacio, el mínimo temporal se adapta al rectángulo disponible.
        self.setMinimumSize(
            max(1, min(420, target.width())),
            max(1, min(320, target.height())),
        )
        # La barra lateral reduce su ancho en ventanas estrechas; el cuerpo central
        # puede desplazarse gracias al QScrollArea.
        category_width = max(128, min(195, target.width() // 3))
        self.categories.setFixedWidth(category_width)

    def _sync_to_parent(self) -> None:
        if not self.isVisible() or self._closing_animated:
            return
        target = self._target_geometry()
        self._prepare_target_geometry(target)
        self.setGeometry(target)

    def open_animated(self) -> None:
        self._closing_animated = False
        self._pending_result = QDialog.DialogCode.Rejected
        app = QApplication.instance()
        if app is not None and not self._event_filter_installed:
            app.installEventFilter(self)
            self._event_filter_installed = True
        start = self._anchor_geometry()
        target = self._target_geometry()
        self._prepare_target_geometry(target)
        self.setGeometry(start)
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        self._animate_popup(start, target, opening=True)

    def _animate_popup(self, start: QRect, end: QRect, opening: bool) -> None:
        if self._animation is not None:
            self._animation.stop()
        group = QParallelAnimationGroup(self)
        geometry = QPropertyAnimation(self, b"geometry", group)
        geometry.setDuration(230)
        geometry.setStartValue(start)
        geometry.setEndValue(end)
        geometry.setEasingCurve(QEasingCurve.Type.OutCubic if opening else QEasingCurve.Type.InCubic)
        opacity = QPropertyAnimation(self, b"windowOpacity", group)
        opacity.setDuration(190)
        opacity.setStartValue(0.0 if opening else self.windowOpacity())
        opacity.setEndValue(1.0 if opening else 0.0)
        opacity.setEasingCurve(QEasingCurve.Type.OutCubic if opening else QEasingCurve.Type.InCubic)
        group.addAnimation(geometry)
        group.addAnimation(opacity)
        if not opening:
            group.finished.connect(self._finish_animated_close)
        self._animation = group
        group.start()

    def _remove_outside_click_filter(self) -> None:
        app = QApplication.instance()
        if app is not None and self._event_filter_installed:
            app.removeEventFilter(self)
        self._event_filter_installed = False

    def _finish_animated_close(self) -> None:
        self._remove_outside_click_filter()
        super().done(int(self._pending_result))

    def accept(self) -> None:
        if self._closing_animated:
            return
        self._closing_animated = True
        self._pending_result = QDialog.DialogCode.Accepted
        self._animate_popup(self.geometry(), self._anchor_geometry(), opening=False)

    def reject(self) -> None:
        if self._closing_animated:
            return
        self._closing_animated = True
        self._pending_result = QDialog.DialogCode.Rejected
        self._animate_popup(self.geometry(), self._anchor_geometry(), opening=False)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress:
            # QApplication instala este filtro globalmente: el widget receptor puede
            # ser un hijo, un viewport o incluso un objeto Qt que no sea QWidget.
            # La geometría global del clic es la fuente fiable para distinguirlo.
            global_position = (
                event.globalPosition().toPoint()
                if hasattr(event, "globalPosition")
                else None
            )
            if global_position is not None:
                inside_panel = self.isVisible() and self.frameGeometry().contains(global_position)
                anchor = self._anchor_button
                inside_anchor = False
                if anchor is not None and anchor.isVisible():
                    anchor_rect = QRect(anchor.mapToGlobal(QPoint(0, 0)), anchor.size())
                    inside_anchor = anchor_rect.contains(global_position)
                if not inside_panel and not inside_anchor:
                    self.reject()
        elif event.type() == QEvent.Type.KeyPress and getattr(event, "key", lambda: None)() == Qt.Key.Key_Escape:
            self.reject()
        elif event.type() == QEvent.Type.ApplicationDeactivate:
            # También cerrar si el usuario cambia a otra aplicación fuera de la ventana.
            self.reject()
        elif (
            watched is self.parentWidget()
            and event.type() in (QEvent.Type.Move, QEvent.Type.Resize)
            and not self._closing_animated
        ):
            # El filtro recibe el evento antes de que termine de procesarse. Diferir
            # la lectura un ciclo permite usar la geometría global ya actualizada.
            QTimer.singleShot(0, self._sync_to_parent)
        return super().eventFilter(watched, event)

    def closeEvent(self, event) -> None:
        if not self.isVisible():
            self._remove_outside_click_filter()
            super().closeEvent(event)
            return
        if not self._closing_animated:
            event.ignore()
            self.reject()
            return
        self._remove_outside_click_filter()
        super().closeEvent(event)

    def _page(self, title: str, description: str) -> QVBoxLayout:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        label = QLabel(title)
        label.setObjectName("TitleLabel")
        layout.addWidget(label)
        note = QLabel(description)
        note.setWordWrap(True)
        note.setObjectName("HintLabel")
        layout.addWidget(note)
        self.pages.addWidget(widget)
        return layout

    def _library_page(self) -> None:
        layout = self._page(
            "Biblioteca",
            "Carpeta de la biblioteca DAZ que Yagih Daz Manager está administrando actualmente.",
        )
        layout.addWidget(QLabel("Ruta de la biblioteca:"))
        self.library_path_label = QLabel(
            str(self.library) if self.library else "Sin biblioteca seleccionada"
        )
        self.library_path_label.setObjectName("PathLabel")
        self.library_path_label.setWordWrap(True)
        self.library_path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.library_path_label)
        self.change_library_button = InteractiveButton("Cambiar…")
        self.change_library_button.setToolTip("Elegir otra carpeta de biblioteca DAZ")
        self.change_library_button.clicked.connect(self._request_library_change)
        layout.addWidget(self.change_library_button, 0, Qt.AlignmentFlag.AlignLeft)
        note = QLabel(
            "El cambio de biblioteca se aplica en el momento y conserva los registros "
            "de cada biblioteca por separado."
        )
        note.setObjectName("HintLabel")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)

    def set_library(self, library: Optional[Path]) -> None:
        self.library = library
        self.library_path_label.setText(
            str(library) if library else "Sin biblioteca seleccionada"
        )

    def _request_library_change(self) -> None:
        callback = self._change_library_callback
        if not callable(callback):
            return
        # El diálogo de selección y la confirmación son modales: se retira
        # temporalmente el filtro de clic exterior para no cerrar este panel.
        self._remove_outside_click_filter()
        try:
            callback()
        finally:
            if self.isVisible() and not self._closing_animated:
                app = QApplication.instance()
                if app is not None and not self._event_filter_installed:
                    app.installEventFilter(self)
                    self._event_filter_installed = True
        parent = self.parentWidget()
        current = getattr(parent, "lib", None)
        self.set_library(current if current is not None else self.library)

    def _interface_page(self, config: dict[str, Any]) -> None:
        layout = self._page("Interfaz", "Preferencias generales de la ventana.")
        self.lock_tabs = QCheckBox("Bloquear el movimiento de las pestañas")
        self.lock_tabs.setChecked(bool(config.get("lock_tabs", True)))
        layout.addWidget(self.lock_tabs)
        self.remember_geometry = QCheckBox("Recordar tamaño y posición de la ventana")
        self.remember_geometry.setChecked(bool(config.get("remember_window_geometry", True)))
        layout.addWidget(self.remember_geometry)
        reset = InteractiveButton("Restaurar orden predeterminado")
        reset.clicked.connect(self._reset_order)
        layout.addWidget(reset)
        self.reset_note = QLabel("El orden se restaurará cuando guardes la configuración.")
        self.reset_note.setObjectName("HintLabel")
        self.reset_note.setWordWrap(True)
        self.reset_note.hide()
        layout.addWidget(self.reset_note)
        layout.addStretch(1)

    def _reset_order(self) -> None:
        self.reset_tab_order_requested = True
        self.reset_note.show()

    def _previews_page(self, config: dict[str, Any]) -> None:
        layout = self._page("Vistas previas", "Las imágenes se asignan manualmente desde Productos. Los originales nunca se modifican.")
        self.preview_enabled = QCheckBox("Mostrar una vista previa al mantener el puntero sobre un producto")
        self.preview_enabled.setChecked(bool(config.get("preview_enabled", True)))
        layout.addWidget(self.preview_enabled)
        form = QFormLayout()
        self.preview_delay = QDoubleSpinBox()
        self.preview_delay.setRange(0.5, 5.0)
        self.preview_delay.setSingleStep(0.5)
        self.preview_delay.setDecimals(1)
        self.preview_delay.setSuffix(" s")
        try:
            delay = int(config.get("preview_delay_ms", 2000)) / 1000
        except (TypeError, ValueError):
            delay = 2.0
        self.preview_delay.setValue(max(0.5, min(5.0, delay)))
        form.addRow("Tiempo antes de mostrar", self.preview_delay)
        self.preview_size = QComboBox()
        self.preview_size.addItem("220 × 220 píxeles", 220)
        self.preview_size.addItem("280 × 280 píxeles", 280)
        self.preview_size.addItem("340 × 340 píxeles", 340)
        try:
            dimension = int(config.get("preview_size", 280))
        except (TypeError, ValueError):
            dimension = 280
        self.preview_size.setCurrentIndex(min(range(3), key=lambda i: abs([220, 280, 340][i] - dimension)))
        form.addRow("Tamaño en pantalla", self.preview_size)
        self.preview_resolution = QComboBox()
        for value in (384, 512, 768):
            self.preview_resolution.addItem(f"{value} × {value} píxeles", value)
        try:
            resolution = int(config.get("preview_resolution", 512))
        except (TypeError, ValueError):
            resolution = 512
        self.preview_resolution.setCurrentIndex(min(range(3), key=lambda i: abs([384, 512, 768][i] - resolution)))
        form.addRow("Resolución de la copia", self.preview_resolution)
        self.preview_quality = QSpinBox()
        self.preview_quality.setRange(55, 95)
        try:
            quality = int(config.get("preview_quality", 85))
        except (TypeError, ValueError):
            quality = 85
        self.preview_quality.setValue(max(55, min(95, quality)))
        self.preview_quality.setSuffix(" / 100")
        form.addRow("Calidad JPEG", self.preview_quality)
        self.preview_cache = QSpinBox()
        self.preview_cache.setRange(8, 128)
        try:
            cache = int(config.get("preview_cache_limit_mb", 32))
        except (TypeError, ValueError):
            cache = 32
        self.preview_cache.setValue(max(8, min(128, cache)))
        self.preview_cache.setSuffix(" MB")
        form.addRow("Caché en memoria", self.preview_cache)
        self.preview_switch_behavior = QComboBox()
        self.preview_switch_behavior.addItem("Mantener la imagen anterior durante la espera", "keep_previous")
        self.preview_switch_behavior.addItem("Ocultar la imagen mientras espera la siguiente", "hide_previous")
        behavior = str(config.get("preview_switch_behavior", "keep_previous"))
        index = self.preview_switch_behavior.findData(behavior)
        self.preview_switch_behavior.setCurrentIndex(index if index >= 0 else 0)
        form.addRow("Al cambiar de producto", self.preview_switch_behavior)
        layout.addLayout(form)
        clear = InteractiveButton("Vaciar caché en memoria")
        clear.clicked.connect(lambda _checked=False: QPixmapCache.clear())
        layout.addWidget(clear)
        note = QLabel("Vaciar la caché solo libera imágenes temporales de Qt. Las imágenes asignadas permanecen guardadas.")
        note.setWordWrap(True)
        note.setObjectName("HintLabel")
        layout.addWidget(note)
        layout.addStretch(1)

    def _install_page(self, config: dict[str, Any]) -> None:
        layout = self._page("Instalación", "Las protecciones de instalación no pueden desactivarse.")
        self.install_summary = QCheckBox("Mostrar el resumen al finalizar una instalación correcta")
        self.install_summary.setChecked(bool(config.get("show_install_summary", True)))
        layout.addWidget(self.install_summary)
        note = QLabel("La confirmación antes de sobrescribir y el respaldo verificado son obligatorios.")
        note.setWordWrap(True)
        note.setObjectName("HintLabel")
        layout.addWidget(note)
        layout.addStretch(1)

    def _quarantine_page(self, config: dict[str, Any]) -> None:
        layout = self._page("Cuarentena", "Solo se muestran avisos por antigüedad. No hay eliminación automática.")
        form = QFormLayout()
        self.quarantine_days = QSpinBox()
        self.quarantine_days.setRange(1, 365)
        self.quarantine_days.setSuffix(" días")
        try:
            days = int(config.get("dias_cuarentena", 30))
        except (TypeError, ValueError):
            days = 30
        self.quarantine_days.setValue(max(1, min(365, days)))
        form.addRow("Avisar cuando tenga al menos", self.quarantine_days)
        layout.addLayout(form)
        self.warn_quarantine = QCheckBox("Avisar al iniciar cuando haya elementos antiguos")
        self.warn_quarantine.setChecked(bool(config.get("warn_old_quarantine", True)))
        layout.addWidget(self.warn_quarantine)
        layout.addStretch(1)

    def _data_page(self) -> None:
        layout = self._page("Datos y mantenimiento", "Los datos locales se mantienen fuera del código del programa.")
        app_path = QLabel(str(dm.DATA_DIR))
        app_path.setWordWrap(True)
        app_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        app_path.setObjectName("PathLabel")
        layout.addWidget(QLabel("Datos globales:"))
        layout.addWidget(app_path)
        library_path = QLabel(str(dm.LIBRARY_DATA_DIR) if self.library else "Sin biblioteca seleccionada")
        library_path.setWordWrap(True)
        library_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        library_path.setObjectName("PathLabel")
        layout.addWidget(QLabel("Datos de la biblioteca actual:"))
        layout.addWidget(library_path)
        open_global = InteractiveButton("Abrir carpeta de datos")
        open_global.clicked.connect(lambda _checked=False: QDesktopServices.openUrl(QUrl.fromLocalFile(str(dm.DATA_DIR))))
        layout.addWidget(open_global)
        if self.library:
            open_local = InteractiveButton("Abrir datos de esta biblioteca")
            open_local.clicked.connect(lambda _checked=False: QDesktopServices.openUrl(QUrl.fromLocalFile(str(dm.LIBRARY_DATA_DIR))))
            layout.addWidget(open_local)
        layout.addStretch(1)

    def values(self) -> dict[str, Any]:
        return {
            "lock_tabs": self.lock_tabs.isChecked(),
            "remember_window_geometry": self.remember_geometry.isChecked(),
            "preview_enabled": self.preview_enabled.isChecked(),
            "preview_delay_ms": int(round(self.preview_delay.value() * 1000)),
            "preview_size": int(self.preview_size.currentData()),
            "preview_resolution": int(self.preview_resolution.currentData()),
            "preview_quality": self.preview_quality.value(),
            "preview_cache_limit_mb": self.preview_cache.value(),
            "preview_switch_behavior": str(self.preview_switch_behavior.currentData()),
            "show_install_summary": self.install_summary.isChecked(),
            "dias_cuarentena": self.quarantine_days.value(),
            "warn_old_quarantine": self.warn_quarantine.isChecked(),
        }


class DazManagerWindow(QMainWindow):
    """GUI Qt completa que conserva los cinco flujos de la versión Tkinter."""

    def __init__(
        self,
        library: Optional[str | Path] = None,
        persist_library: bool = True,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Yagih Daz Manager")
        self.resize(1140, 840)
        self.setMinimumSize(960, 680)

        self.lib: Optional[Path] = None
        self.busy = False
        self._products_refresh_pending = False
        self._products_rescan_pending = False
        self._products_rescan_pending_after = False
        self.pending: dict[str, Any] = {}
        self.zip_plan: list[dict[str, Any]] = []
        self.zip_paths: list[str] = []
        self.zip_conflicts: list[tuple[str, list[str]]] = []
        self.tex_found: Optional[dict[str, Any]] = None
        self.pillow = dm.have_pillow()
        self.cancel_ev: Optional[threading.Event] = None
        self._persist_library = persist_library
        self._settings_dialog: Optional[SettingsDialog] = None
        self._settings_button_animation: Optional[QPropertyAnimation] = None
        self.buttons: list[tuple[QPushButton, Optional[Callable[[], bool]]]] = []
        try:
            prefs = dm.load_config()
        except (OSError, ValueError, TypeError):
            prefs = {}
        self.lock_tabs = bool(prefs.get("lock_tabs", True))
        self.preview_enabled = bool(prefs.get("preview_enabled", True))
        try:
            self.preview_delay_ms = max(500, min(5000, int(prefs.get("preview_delay_ms", 2000))))
        except (TypeError, ValueError):
            self.preview_delay_ms = 2000
        try:
            self.preview_size = min((220, 280, 340), key=lambda value: abs(value - int(prefs.get("preview_size", 280))))
        except (TypeError, ValueError):
            self.preview_size = 280
        try:
            self.preview_resolution = min((384, 512, 768), key=lambda value: abs(value - int(prefs.get("preview_resolution", 512))))
        except (TypeError, ValueError):
            self.preview_resolution = 512
        try:
            self.preview_quality = max(55, min(95, int(prefs.get("preview_quality", 85))))
        except (TypeError, ValueError):
            self.preview_quality = 85
        try:
            self.preview_cache_limit_mb = max(8, min(128, int(prefs.get("preview_cache_limit_mb", 32))))
        except (TypeError, ValueError):
            self.preview_cache_limit_mb = 32
        self.preview_switch_behavior = str(prefs.get("preview_switch_behavior", "keep_previous"))
        if self.preview_switch_behavior not in ("keep_previous", "hide_previous"):
            self.preview_switch_behavior = "keep_previous"
        self.thread_pool = QThreadPool(self)
        self.thread_pool.setMaxThreadCount(1)
        self.thread_pool.setExpiryTimeout(30000)
        self._active_worker: Optional[Worker] = None
        self._active_done: Optional[Callable[[Any], None]] = None

        dm.ensure_dirs()
        self._apply_catppuccin_mocha()
        self._apply_preview_cache_limit()
        self._build_ui()
        self._restore_window_geometry()
        self._setup_product_preview_hover()
        self._bind_keys()

        selected = Path(library).expanduser() if library else self._configured_library()
        if selected is None and DEFAULT_LIBRARY.is_dir():
            selected = DEFAULT_LIBRARY
        if selected and selected.is_dir():
            self._set_library(selected, persist=persist_library)
            if persist_library:
                QTimer.singleShot(500, self._startup_checks)
        else:
            chosen = self._ask_library()
            if chosen:
                self._set_library(chosen, persist=True)
                QTimer.singleShot(500, self._startup_checks)
            else:
                QTimer.singleShot(0, self.close)

    # ------------------------------------------------------------- apariencia
    def _apply_catppuccin_mocha(self) -> None:
        app = QApplication.instance()
        if app is not None:
            app.setStyle(QStyleFactory.create("Fusion"))
            app.setFont(QFont(FONT_FAMILY, 10))

        self.setStyleSheet(
            f"""
            QMainWindow, QWidget {{
                background: {BG}; color: {FG};
                font-family: "{FONT_FAMILY}"; font-size: 9pt;
            }}
            QLabel {{ background: transparent; }}
            QLabel#PathLabel {{ color: {CYAN}; }}
            QLabel#TitleLabel {{ color: {PINK}; font-weight: bold; }}
            QLabel#InfoLabel {{ color: {YELLOW}; font-weight: bold; }}
            QLabel#HintLabel {{ color: {COMMENT}; }}
            QLabel#DialogTitle {{ color: {PURPLE}; font-size: 12pt; font-weight: bold; }}
            QTabWidget::pane {{
                border: 1px solid {LINE}; top: -1px; background: {BG};
            }}
            QTabBar::tab {{
                background: {DARK}; color: {COMMENT};
                border: 1px solid {LINE}; border-bottom: 0;
                padding: 9px 18px; margin-right: 2px;
            }}
            QTabBar::tab:selected {{
                background: {LINE}; color: {PURPLE};
            }}
            QTabBar::tab:hover:!selected {{ color: {CYAN}; }}
            QPushButton {{
                background: {LINE}; color: {FG};
                border: 1px solid {LINE}; border-radius: 2px;
                padding: 6px 12px; min-height: 20px;
            }}
            QPushButton:hover {{ background: {COMMENT}; color: {FG}; }}
            QPushButton:pressed {{ background: {PURPLE}; color: {DARK}; }}
            QPushButton:disabled {{
                background: {DARK}; color: {COMMENT}; border-color: {DARK};
            }}
            QPushButton#SettingsButton {{
                padding: 0; min-height: 38px; max-height: 38px;
            }}
            QPushButton#AccentButton {{
                background: {PURPLE}; color: {DARK}; font-weight: bold;
            }}
            QPushButton#AccentButton:hover {{ background: {PINK}; }}
            QPushButton#AccentButton:disabled {{
                background: {DARK}; color: {COMMENT}; border-color: {LINE};
            }}
            QPushButton#AccentButton:disabled:hover {{
                background: {DARK}; color: {COMMENT}; border-color: {LINE};
            }}
            QPushButton#DangerButton {{
                background: {RED}; color: {DARK}; font-weight: bold;
            }}
            QPushButton#DangerButton:hover {{ background: {ORANGE}; }}
            QLineEdit, QPlainTextEdit, QTextBrowser {{
                background: {DARK}; color: {FG};
                border: 1px solid {LINE}; padding: 6px;
                selection-background-color: {LINE};
            }}
            QTreeWidget {{
                background: {DARK}; alternate-background-color: {BG};
                color: {FG}; border: 1px solid {LINE};
                selection-background-color: {LINE}; selection-color: {FG};
                outline: 0; show-decoration-selected: 1;
            }}
            QTreeWidget::item {{ min-height: 25px; padding: 2px; }}
            QTreeWidget::item:selected {{ background: {LINE}; }}
            QHeaderView::section {{
                background: {LINE}; color: {CYAN};
                border: 0; border-right: 1px solid {BG};
                padding: 7px; font-weight: bold;
            }}
            QRadioButton {{ background: transparent; spacing: 6px; }}
            QRadioButton::indicator {{
                width: 12px; height: 12px;
                border: 1px solid {COMMENT}; border-radius: 7px;
                background: {DARK};
            }}
            QRadioButton::indicator:checked {{
                background: {PURPLE}; border: 2px solid {PURPLE};
            }}
            QSplitter::handle {{ background: {LINE}; width: 5px; }}
            QProgressBar {{
                background: {DARK}; border: 0; height: 10px;
                text-align: center; color: {FG};
            }}
            QProgressBar::chunk {{ background: {PURPLE}; }}
            QStatusBar {{
                background: {BG}; color: {COMMENT};
                border-top: 1px solid {LINE};
            }}
            QScrollBar:vertical {{
                background: {DARK}; width: 12px; margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {LINE}; min-height: 24px;
            }}
            QScrollBar::handle:vertical:hover {{ background: {COMMENT}; }}
            QScrollBar:horizontal {{
                background: {DARK}; height: 12px; margin: 0;
            }}
            QScrollBar::handle:horizontal {{ background: {LINE}; min-width: 24px; }}
            QGroupBox {{
                border: 1px solid {LINE}; margin-top: 8px; padding-top: 8px;
            }}
            QGroupBox::title {{ color: {PINK}; subcontrol-origin: margin; left: 8px; }}
            """
        )

    # --------------------------------------------------------- construcción UI
    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 10, 14, 8)
        root.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("Yagih Daz Manager")
        title.setObjectName("TitleLabel")
        header.addWidget(title)
        header.addStretch(1)
        self.settings_button = RotatingSettingsButton("", icon_name="settings", color=CYAN, size=24)
        self.settings_button.setObjectName("SettingsButton")
        self.settings_button.setFixedSize(42, 40)
        self.settings_button.setToolTip("Configuración")
        self.settings_button.clicked.connect(self.open_settings)
        header.addWidget(self.settings_button)
        root.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        self.tabs.setMovable(not self.lock_tabs)
        self.tabs.setIconSize(QSize(20, 20))
        self._tab_zip()
        self._tab_manual()
        self._tab_products()
        self._tab_quarantine()
        self._tab_textures()
        self._tab_customization()

        self._tab_widgets = {
            "Instalar ZIP": self.zip_tab,
            "Detección manual": self.manual_tab,
            "Productos": self.products_tab,
            "Cuarentena": self.quarantine_tab,
            "Texturas": self.textures_tab,
            "Personalizar": self.customization_tab,
        }
        self.tabs.currentChanged.connect(self._on_tab)
        self.tabs.currentChanged.connect(self._update_tab_icons)
        self._restore_tab_order()
        self._update_tab_icons()
        self.tabs.tabBar().tabMoved.connect(self._save_tab_order)
        root.addWidget(self.tabs, 1)
        self.setCentralWidget(central)
        self.status_label = QLabel("Listo.")
        self.status_label.setObjectName("HintLabel")
        self.statusBar().addWidget(self.status_label, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(150)
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.statusBar().addPermanentWidget(self.progress)
        self.cancel_button = InteractiveButton("Cancelar")
        self.cancel_button.setVisible(False)
        self.cancel_button.clicked.connect(self._cancel_tex)
        self.statusBar().addPermanentWidget(self.cancel_button)
        self.refresh_buttons()

    def _update_tab_icons(self, *_args: Any) -> None:
        """Aplica iconos Lucide y acentúa solo el de la pestaña activa."""
        active_widget = self.tabs.currentWidget()
        for index in range(self.tabs.count()):
            title = self.tabs.tabText(index)
            icon_name = LUCIDE_TAB_ICONS.get(title)
            color = PURPLE if self.tabs.widget(index) is active_widget else COMMENT
            self.tabs.setTabIcon(index, _lucide_icon(icon_name, color, 20))

    def _restore_tab_order(self) -> None:
        """Restaura el orden personalizado de pestañas guardado en config.json."""
        try:
            saved_order = dm.load_config().get("tab_order", [])
        except (OSError, ValueError, AttributeError):
            return
        if not isinstance(saved_order, list):
            return
        tab_bar = self.tabs.tabBar()
        # No bloquear las señales del QTabBar: QTabWidget escucha internamente
        # tabMoved para reordenar también las páginas del QStackedWidget.
        # La conexión de persistencia de Yagih Daz Manager se añade después de esta
        # restauración, así que no es necesario suprimir las señales.
        for target_index, title in enumerate(saved_order):
            widget = self._tab_widgets.get(title) if isinstance(title, str) else None
            if widget is None:
                continue
            current_index = self.tabs.indexOf(widget)
            if current_index >= 0 and current_index != target_index:
                tab_bar.moveTab(current_index, target_index)

    def _save_tab_order(self, *_args: Any) -> None:
        order = [self.tabs.tabText(i) for i in range(self.tabs.count())]
        self._save_cfg(tab_order=order)

    def _register_button(
        self,
        button: QPushButton,
        predicate: Optional[Callable[[], bool]] = None,
    ) -> QPushButton:
        self.buttons.append((button, predicate))
        return button

    def btn(
        self,
        parent: QWidget,
        text: str,
        callback: Callable[[], None],
        pred: Optional[Callable[[], bool]] = None,
        style: Optional[str] = None,
    ) -> QPushButton:
        button = InteractiveButton(text, parent)
        if style:
            button.setObjectName(style)
        # QPushButton.clicked emite un booleano (checked). Adaptamos la señal
        # para invocar los callbacks de la GUI sin argumentos.
        button.clicked.connect(lambda _checked=False, cb=callback: cb())
        return self._register_button(button, pred)

    def _add_steps(self, layout: QVBoxLayout, lines: list[str]) -> None:
        for index, text in enumerate(lines, 1):
            label = QLabel(f'<span style="color:{PINK};font-weight:bold;">{index}.</span> '
                           f'<span style="color:{COMMENT};">{html.escape(text)}</span>')
            label.setTextFormat(Qt.TextFormat.RichText)
            label.setWordWrap(True)
            layout.addWidget(label)

    def _tree_with_detail(self, parent_layout: QVBoxLayout) -> QTreeWidget:
        splitter = QSplitter(Qt.Orientation.Horizontal)
        tree = QTreeWidget()
        tree.setColumnCount(4)
        tree.setHeaderLabels(["Producto / archivos", "Archivos", "Tamaño", "Estado"])
        tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tree.setUniformRowHeights(True)
        tree.setAlternatingRowColors(True)
        tree.setRootIsDecorated(True)
        tree.setIconSize(QSize(28, 28))
        tree.header().setStretchLastSection(False)
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        tree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        tree.header().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        tree.setColumnWidth(0, 480)
        tree._rels = {}
        tree._meta = {}
        splitter.addWidget(tree)

        detail = QWidget()
        detail.setMinimumWidth(230)
        detail.setMaximumWidth(360)
        detail_layout = QVBoxLayout(detail)
        detail_layout.setContentsMargins(10, 10, 10, 10)
        detail_layout.setSpacing(8)
        heading_row = QHBoxLayout()
        heading = QLabel("Detalles")
        heading.setObjectName("TitleLabel")
        heading_row.addWidget(heading)
        heading_row.addStretch(1)
        hide_button = InteractiveButton("Ocultar")
        hide_button.setMaximumWidth(78)
        heading_row.addWidget(hide_button)
        detail_layout.addLayout(heading_row)

        preview = QLabel()
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setFixedSize(92, 92)
        preview.setStyleSheet(f"background:{DARK}; border:1px solid {LINE};")
        preview.hide()
        detail_layout.addWidget(preview, 0, Qt.AlignmentFlag.AlignHCenter)

        detail_text = QTextBrowser()
        detail_text.setOpenExternalLinks(False)
        detail_text.setStyleSheet(
            f"QTextBrowser {{ background:{DARK}; border:0; color:{FG}; padding:8px; }}"
        )
        detail_layout.addWidget(detail_text, 1)
        open_button = InteractiveButton("Mostrar en Content Library")
        open_button.setEnabled(False)
        detail_layout.addWidget(open_button)
        splitter.addWidget(detail)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([940, 0])
        detail.hide()

        tree._detail_panel = detail
        tree._detail_text = detail_text
        tree._detail_preview = preview
        tree._detail_thumb_item = None
        tree._detail_open = open_button
        tree._detail_target = None
        hide_button.clicked.connect(lambda _checked=False, t=tree: t._detail_panel.hide())
        open_button.clicked.connect(lambda _checked=False, t=tree: self._open_tree_target(t))
        tree.itemSelectionChanged.connect(lambda t=tree: self._update_tree_detail(t))
        tree.itemSelectionChanged.connect(self.refresh_buttons)
        parent_layout.addWidget(splitter, 1)
        return tree

    def _tab_zip(self) -> None:
        tab = QWidget()
        self.zip_tab = tab
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 12, 14, 12)
        self.tabs.addTab(tab, "Instalar ZIP")
        self._add_steps(layout, [
            "Arrastra uno o varios ZIP a la zona de abajo (o pulsa «Elegir ZIP…»).",
            "Revisa qué se instalará. Selecciona un producto para ver sus detalles.",
            "Elige qué hacer con las texturas y pulsa «Instalar». Quedará registrado para desinstalarlo luego.",
        ])
        self.zone = DropZone(tab)
        self.zone.files_dropped.connect(self.load_zips)
        self.zone.clicked.connect(self.on_pick_zip)
        layout.addWidget(self.zone)

        tex_row = QHBoxLayout()
        tex_title = QLabel("Texturas al instalar")
        tex_title.setObjectName("TitleLabel")
        tex_row.addWidget(tex_title)
        config = dm.load_config()
        initial = config.get("tex_max", 2048)
        if initial not in (0, 1024, 2048) or not self.pillow:
            initial = 2048 if self.pillow else 0
        self.tex_group = QButtonGroup(self)
        self.tex_radios = {}
        for label, value in (("Originales", 0), ("Máx. 2048 px", 2048), ("Máx. 1024 px", 1024)):
            radio = QRadioButton(label)
            radio.setChecked(value == initial)
            radio.setEnabled(self.pillow)
            self.tex_group.addButton(radio, value)
            self.tex_radios[value] = radio
            tex_row.addWidget(radio)
            radio.toggled.connect(lambda checked, v=value: checked and self._on_tex_choice(v))
        if not self.pillow:
            missing = QLabel("(Pillow no está instalado; se conservarán los originales)")
            missing.setObjectName("HintLabel")
            tex_row.addWidget(missing)
        tex_row.addStretch(1)
        layout.addLayout(tex_row)

        self.zip_info = QLabel("")
        self.zip_info.setObjectName("InfoLabel")
        self.zip_info.setWordWrap(True)
        layout.addWidget(self.zip_info)
        self.zip_tree = self._tree_with_detail(layout)

        # Construcción sencilla de la fila de acciones.
        self.install_button = self.btn(tab, "Instalar en la librería", self.on_install,
                                       lambda: any(p["counts"]["new"] or p["counts"]["diff"] for p in self.zip_plan),
                                       "AccentButton")
        self.remove_zip_button = self.btn(tab, "Quitar de la librería…", self.on_zip_remove,
                                          lambda: any(p["counts"]["same"] or p["counts"]["diff"] for p in self.zip_plan),
                                          "DangerButton")
        self.clear_zip_button = self.btn(tab, "Limpiar lista", self.on_zip_clear,
                                         lambda: bool(self.zip_plan))
        self.pick_zip_button = self.btn(tab, "Elegir ZIP…", self.on_pick_zip)
        buttons = QHBoxLayout()
        buttons.addWidget(self.install_button)
        buttons.addWidget(self.remove_zip_button)
        buttons.addStretch(1)
        buttons.addWidget(self.clear_zip_button)
        buttons.addWidget(self.pick_zip_button)
        layout.addLayout(buttons)

    def _tab_manual(self) -> None:
        tab = QWidget()
        self.manual_tab = tab
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 12, 14, 12)
        self.tabs.addTab(tab, "Detección manual")
        self._add_steps(layout, [
            "Con tu librería como la quieres, crea la base (una foto de sus archivos).",
            "Instala un asset a mano copiando su carpeta Content a la librería.",
            "Pulsa «Detectar»: los archivos nuevos se mostrarán aquí.",
            "Decide si quieres conservarlos como producto o enviarlos a recuperación.",
        ])
        row = QHBoxLayout()
        base_button = self.btn(tab, "1. Crear / actualizar base", self.on_base)
        detect_button = self.btn(tab, "2. Detectar instalación nueva", self.on_detect)
        row.addWidget(base_button)
        row.addWidget(detect_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.new_info = QLabel("")
        self.new_info.setObjectName("InfoLabel")
        self.new_info.setWordWrap(True)
        layout.addWidget(self.new_info)
        self.new_tree = self._tree_with_detail(layout)
        actions = QHBoxLayout()
        actions.addWidget(self.btn(tab, "Conservar como producto…", self.on_keep,
                                   lambda: bool(self.pending.get("new")), "AccentButton"))
        actions.addWidget(self.btn(tab, "Mandar a cuarentena…", self.on_discard,
                                   lambda: bool(self.pending.get("new")), "DangerButton"))
        actions.addStretch(1)
        layout.addLayout(actions)

    def _tab_products(self) -> None:
        tab = QWidget()
        self.products_tab = tab
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 12, 14, 12)
        self.tabs.addTab(tab, "Productos")
        self._add_steps(layout, [
            "Aquí están los productos que instalaste o conservaste. Los nuevos quedan «en prueba».",
            "Si te gusta, pulsa «Conservar»; si no, «Desinstalar». Los detalles muestran dónde encontrarlo en Daz Studio.",
        ])
        self.prod_tree = self._tree_with_detail(layout)

        row1 = QHBoxLayout()
        row1.addWidget(self.btn(tab, "Desinstalar…", self.on_prod_remove, style="DangerButton"))
        row1.addWidget(self.btn(tab, "Conservar", self.on_prod_keep, style="AccentButton"))
        row1.addWidget(self.btn(tab, "Dónde está…", self.on_prod_where))
        row1.addWidget(self.btn(
            tab, "Asignar vista previa…", self.on_prod_assign_preview,
            lambda: bool(self.root_of(self.prod_tree)),
        ))
        row1.addStretch(1)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(self.btn(
            tab, "Quitar vista previa", self.on_prod_remove_preview,
            self._selected_product_has_preview,
        ))
        row2.addWidget(self.btn(tab, "Verificar restos", self.on_prod_verify))
        row2.addWidget(self.btn(tab, "Buscar archivos…", self.on_search))
        row2.addWidget(self.btn(tab, "Carpetas vacías…", self.on_clean_empty))
        row2.addWidget(self.btn(tab, "Reducir texturas…", self.on_prod_reduce,
                                lambda: self.pillow))
        row2.addWidget(self.btn(tab, "Restaurar texturas…", self.on_prod_restore))
        row2.addStretch(1)
        layout.addLayout(row2)

    def _tab_quarantine(self) -> None:
        tab = QWidget()
        self.quarantine_tab = tab
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 12, 14, 12)
        self.tabs.addTab(tab, "Cuarentena")
        self._add_steps(layout, [
            "Aquí están los archivos retirados de la librería: nada se elimina al enviarlo aquí.",
            "Puedes restaurar una carpeta o eliminarla definitivamente cuando ya no la necesites.",
        ])
        self.q_info = QLabel("")
        self.q_info.setObjectName("InfoLabel")
        self.q_info.setWordWrap(True)
        layout.addWidget(self.q_info)
        self.q_tree = self._tree_with_detail(layout)
        row = QHBoxLayout()
        row.addWidget(self.btn(tab, "Restaurar a la librería", self.on_q_restore,
                               style="AccentButton"))
        row.addWidget(self.btn(tab, "Eliminar definitivamente…", self.on_q_delete,
                               style="DangerButton"))
        row.addWidget(self.btn(tab, "Vaciar antiguas…", self.on_q_purge))
        row.addStretch(1)
        layout.addLayout(row)

    def _tab_customization(self) -> None:
        self.customization_tab = AssetCustomizationWidget(self.lib)
        self.customization_tab.set_reload_callback(self._reload_customization)
        self.customization_tab.set_quarantine_callback(self._quarantine_customization_files)
        self.customization_tab.set_restore_callback(self._open_personalizar_restore)
        self.customization_tab.set_daz_preview_callback(self._preview_customization_in_daz)
        self.tabs.addTab(self.customization_tab, "Personalizar")

    def _tab_textures(self) -> None:
        tab = QWidget()
        self.textures_tab = tab
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 12, 14, 12)
        self.tabs.addTab(tab, "Texturas")
        self._add_steps(layout, [
            "Elige el tamaño máximo y pulsa «Escanear»: buscaremos texturas grandes en Runtime/Textures.",
            "Revisa cuántas hay y cuánto espacio podrías ahorrar.",
            "Pulsa «Reducir» para comprimirlas en su sitio, sin respaldo. Puedes restaurarlas desde el ZIP original.",
        ])
        row = QHBoxLayout()
        max_label = QLabel("Máximo")
        max_label.setObjectName("TitleLabel")
        row.addWidget(max_label)
        config = dm.load_config()
        initial = config.get("tex_scan", 2048)
        if initial not in (1024, 2048, 4096):
            initial = 2048
        self.scan_group = QButtonGroup(self)
        self.scan_radios = {}
        for value in (1024, 2048, 4096):
            radio = QRadioButton(f"{value} px")
            radio.setChecked(value == initial)
            self.scan_group.addButton(radio, value)
            self.scan_radios[value] = radio
            row.addWidget(radio)
            radio.toggled.connect(lambda checked, v=value: checked and self._tex_limit_changed(v))
        row.addWidget(self.btn(tab, "Escanear", self.on_tex_scan,
                               lambda: self.pillow, "AccentButton"))
        if not self.pillow:
            unavailable = QLabel("Falta Pillow: instala con python -m pip install Pillow")
            unavailable.setObjectName("HintLabel")
            row.addWidget(unavailable)
        row.addStretch(1)
        layout.addLayout(row)

        self.tex_info = QLabel("" if self.pillow else
                               "Pillow no está instalado. El escaneo y la reducción de imágenes están desactivados.")
        self.tex_info.setObjectName("InfoLabel")
        self.tex_info.setWordWrap(True)
        layout.addWidget(self.tex_info)
        self.tex_tree = self._tree_with_detail(layout)
        footer = QHBoxLayout()
        footer.addWidget(self.btn(tab, "Reducir texturas…", self.on_tex_reduce,
                                  lambda: bool(self.tex_found and self.tex_found.get("grandes")),
                                  "DangerButton"))
        footer.addStretch(1)
        layout.addLayout(footer)

    # --------------------------------------------------------- árbol y detalles
    @staticmethod
    def _clear(tree: QTreeWidget) -> None:
        tree.clear()
        tree._rels = {}
        tree._meta = {}

    @staticmethod
    def root_of(tree: QTreeWidget) -> Optional[str]:
        item = tree.currentItem()
        if item is None:
            return None
        while item.parent() is not None:
            item = item.parent()
        value = item.data(0, Qt.ItemDataRole.UserRole)
        return value if isinstance(value, str) else item.text(0)

    def _product_label(
        self,
        name: str,
        data: Optional[dict[str, Any]] = None,
    ) -> str:
        data = data if isinstance(data, dict) else {}
        explicit_name = data.get("nombre_comercial") or data.get("product_name")
        if explicit_name:
            return str(explicit_name)
        if self.lib is not None and data.get("archivos"):
            try:
                commercial_name = guess_name(data["archivos"], self.lib)
            except (OSError, TypeError, ValueError):
                commercial_name = None
            if commercial_name:
                return commercial_name
        return name

    def fill_tree(
        self,
        tree: QTreeWidget,
        products: list[dict[str, Any]],
        select_first: bool = False,
    ) -> None:
        if tree is getattr(self, "prod_tree", None):
            self._cancel_product_preview()
        self._clear(tree)
        tree.setUpdatesEnabled(False)
        budget = MAX_TREE_FILES
        for product in products:
            rows = sorted(product["rows"], key=lambda row: row[0].casefold())
            key = product["key"]
            tree._rels[key] = [row[0] for row in rows]
            total = sum(row[1] for row in rows)
            meta = dict(product.get("meta", {}))
            meta.setdefault("n", len(rows))
            meta.setdefault("tam", total)
            tree._meta[key] = meta

            root = QTreeWidgetItem([
                product["name"], str(len(rows)), dm.human(total), product.get("summary", "")
            ])
            root.setData(0, Qt.ItemDataRole.UserRole, key)
            root.setForeground(0, QBrush(QColor(STATE_COLORS.get(product.get("tag", "product"), CYAN))))
            root.setExpanded(False)
            tree.addTopLevelItem(root)

            aggregate: dict[str, list[int]] = {}
            for row in rows:
                parts = row[0].split("/")
                for depth in range(1, len(parts)):
                    path = "/".join(parts[:depth])
                    values = aggregate.setdefault(path, [0, 0])
                    values[0] += 1
                    values[1] += row[1]

            directories: dict[str, QTreeWidgetItem] = {}
            reduced = set(product.get("reduce") or ())
            extra = 0
            for row in rows:
                rel, size, state = row[:3]
                if budget <= 0:
                    extra += 1
                    continue
                parts = rel.split("/")
                parent = root
                for depth in range(1, len(parts)):
                    path = "/".join(parts[:depth])
                    node = directories.get(path)
                    if node is None:
                        count, directory_size = aggregate[path]
                        node = QTreeWidgetItem([
                            parts[depth - 1], str(count), dm.human(directory_size), ""
                        ])
                        node.setData(0, Qt.ItemDataRole.UserRole, {"kind": "dir", "rel": path})
                        node.setForeground(0, QBrush(QColor(PURPLE)))
                        parent.addChild(node)
                        directories[path] = node
                    parent = node

                state_text = STATE_TEXT.get(state, "")
                tag = state
                if rel in reduced:
                    state_text = (state_text + " · " if state_text else "") + "se reducirá"
                    tag = "reducir"
                if len(row) > 3 and row[3]:
                    state_text = row[3]
                item = QTreeWidgetItem([parts[-1], "", dm.human(size), state_text])
                item.setData(0, Qt.ItemDataRole.UserRole, {"kind": "file", "rel": rel})
                item.setForeground(0, QBrush(QColor(STATE_COLORS.get(tag, FG))))
                parent.addChild(item)
                budget -= 1

            if extra:
                more = QTreeWidgetItem([f"… y {extra} archivos más", "", "", ""])
                more.setForeground(0, QBrush(QColor(COMMENT)))
                root.addChild(more)

        tree.setUpdatesEnabled(True)
        if select_first and products:
            tree.setCurrentItem(tree.topLevelItem(0))
        # Los productos y directorios quedan contraídos; el usuario los abre a demanda.

    def _update_tree_detail(self, tree: QTreeWidget) -> None:
        item = tree.currentItem()
        panel = tree._detail_panel
        if item is None or self.lib is None:
            panel.hide()
            tree._detail_target = None
            tree._detail_open.setEnabled(False)
            return

        root = item
        parts: list[str] = []
        while root.parent() is not None:
            parts.insert(0, root.text(0))
            root = root.parent()

        key = root.data(0, Qt.ItemDataRole.UserRole)
        meta = tree._meta.get(key, {})
        rels = tree._rels.get(key, [])
        selected_data = item.data(0, Qt.ItemDataRole.UserRole)
        is_directory = isinstance(selected_data, dict) and selected_data.get("kind") == "dir"
        is_file = isinstance(selected_data, dict) and selected_data.get("kind") == "file"

        # Miniatura de apoyo: solo se lee la del archivo seleccionado.
        if tree._detail_thumb_item is not None:
            tree._detail_thumb_item.setIcon(0, QIcon())
            tree._detail_thumb_item = None
        tree._detail_preview.clear()
        tree._detail_preview.hide()
        if is_file and parts and parts[-1].casefold().endswith(".duf"):
            asset_path = self.lib.joinpath(*parts)
            preview_path = Path(str(asset_path) + ".png")
            if preview_path.is_file():
                reader = QImageReader(str(preview_path))
                reader.setAutoTransform(True)
                original_size = reader.size()
                if original_size.isValid():
                    reader.setScaledSize(
                        original_size.scaled(
                            QSize(88, 88),
                            Qt.AspectRatioMode.KeepAspectRatio,
                        )
                    )
                image = reader.read()
                if not image.isNull():
                    pixmap = QPixmap.fromImage(image)
                    item.setIcon(0, QIcon(pixmap.scaled(
                        28, 28, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation
                    )))
                    tree._detail_thumb_item = item
                    tree._detail_preview.setPixmap(pixmap)
                    tree._detail_preview.show()

        lines = [f"<h3 style='color:{CYAN};'>{html.escape(meta.get('nombre') or root.text(0))}</h3>"]
        for label, value in (
            ("ZIP", meta.get("zip")),
            ("Producto", meta.get("producto")),
            ("Fecha", meta.get("fecha")),
            ("Estado", meta.get("estado")),
        ):
            if value not in (None, ""):
                lines.append(
                    f"<p><span style='color:{COMMENT};'>{label}:</span> "
                    f"{html.escape(str(value))}</p>"
                )
        if meta.get("n"):
            size_label = f"{meta['n']} · {dm.human(meta.get('tam', 0))}"
            lines.append(
                f"<p><span style='color:{COMMENT};'>Archivos:</span> {html.escape(size_label)}</p>"
            )
        if meta.get("tex"):
            lines.append(f"<p style='color:{YELLOW};'>{html.escape(meta['tex'])}</p>")

        target: Optional[tuple[str, str]] = None
        if parts:
            selected_path = "/".join(parts)
            lines.append(
                f"<p><span style='color:{COMMENT};'>Selección:</span> "
                f"{html.escape(selected_path)}</p>"
            )
            target = _content_library_target(
                self.lib,
                rels,
                selected_rel=selected_path,
                selected_is_directory=is_directory,
            )
            if target:
                lines.append(
                    f"<p><span style='color:{COMMENT};'>Content Library:</span> "
                    f"<span style='color:{GREEN};'>"
                    f"{html.escape(_content_library_label(self.lib.name, target))}</span></p>"
                )
            elif parts[0].casefold() in dm.SUPPORT_TOP:
                lines.append(
                    f"<p style='color:{YELLOW};'>Archivos de soporte: no aparecen como ítems.</p>"
                )
        else:
            lines.append(f"<p style='color:{COMMENT};'>En Daz Studio, pestaña Content Library:</p>")
            views = dm.daz_view(rels)
            for view in views[:6]:
                lines.append(f"<p style='color:{GREEN};'>{html.escape(dm.daz_path(self.lib.name, view['ruta']))}</p>")
                if view["items"]:
                    item_text = ", ".join(view["items"])
                    if view["mas"]:
                        item_text += f" (+{view['mas']} más)"
                    lines.append(f"<p>Verás: {html.escape(item_text)}</p>")
                if view["subs"]:
                    lines.append(
                        f"<p style='color:{COMMENT};'>Subcarpetas: "
                        f"{html.escape(', '.join(view['subs']))}</p>"
                    )
            if not views and rels:
                lines.append(
                    f"<p style='color:{YELLOW};'>No aparece como ítem: son archivos de soporte "
                    "(por ejemplo morphs, que se usan desde Parameters).</p>"
                )
            target = _content_library_target(self.lib, rels)
            if target:
                lines.append(
                    f"<p><span style='color:{COMMENT};'>Content Library:</span> "
                    f"<span style='color:{GREEN};'>"
                    f"{html.escape(_content_library_label(self.lib.name, target))}</span></p>"
                )

        tree._detail_text.setHtml("".join(lines))
        tree._detail_target = target
        tree._detail_open.setEnabled(target is not None)
        panel.show()
        sizes = tree.parentWidget().sizes()
        if len(sizes) == 2 and sizes[1] < 20:
            tree.parentWidget().setSizes([max(650, sizes[0] - 280), 280])

    def _open_tree_target(self, tree: QTreeWidget) -> None:
        if not tree._detail_target or self.lib is None:
            return
        success, message = _show_in_content_library(self.lib, tree._detail_target)
        if not success:
            self.info("Content Library", message, "warn")

    def _report_move_result(self, result: Any) -> None:
        moved, errors = result
        self._report_move(moved, errors)

    # ------------------------------------------------------- botones y estado
    def refresh_buttons(self) -> None:
        for button, predicate in self.buttons:
            enabled = not self.busy
            if enabled and predicate is not None:
                try:
                    enabled = bool(predicate())
                except Exception:
                    enabled = False
            button.setEnabled(enabled)
        if getattr(self, "zip_conflicts", None) and hasattr(self, "install_button"):
            self.install_button.setEnabled(False)
        dialog = getattr(self, "_settings_dialog", None)
        if dialog is not None:
            dialog.change_library_button.setEnabled(not self.busy)

    def set_busy(self, busy: bool, message: str = "") -> None:
        self.busy = busy
        if busy:
            self.status_label.setText(message or "Trabajando…")
            self.progress.setRange(0, 0)
            self.cancel_button.setVisible(self.cancel_ev is not None)
        else:
            self.progress.setRange(0, 1)
            self.progress.setValue(0)
            self.cancel_button.setVisible(False)
            self.cancel_ev = None
            self.status_label.setText("Listo.")
        self.refresh_buttons()

    def run_bg(
        self,
        work: Callable[[], Any],
        done: Callable[[Any], None],
        message: str = "Trabajando…",
    ) -> None:
        if self.busy:
            self.info("Espera un momento", "Hay una tarea en curso. Espera a que termine.")
            return
        self.set_busy(True, message)
        worker = Worker(work)
        self._active_worker = worker
        self._active_done = done
        worker.signals.finished.connect(
            self._on_worker_finished,
            Qt.ConnectionType.QueuedConnection,
        )
        try:
            self.thread_pool.start(worker)
        except Exception:
            self._active_worker = None
            self._active_done = None
            self.set_busy(False)
            raise

    def _on_worker_finished(self, result: Any, error: Any) -> None:
        done, self._active_done = self._active_done, None
        self._active_worker = None
        if done is None:
            self.set_busy(False)
            return
        self._finish_bg(done, result, error)

    def _finish_bg(
        self,
        done: Callable[[Any], None],
        result: Any,
        error: Any,
    ) -> None:
        self.set_busy(False)
        try:
            if error is not None:
                exc, tb = error
                self._show_error(exc, tb)
                return
            done(result)
        except Exception as exc:
            self._show_error(exc, traceback.format_exc())
        finally:
            self._flush_pending_products_refresh()

    def _flush_pending_products_refresh(self) -> None:
        if self._products_refresh_pending and not self.busy:
            self._products_refresh_pending = False
            if self._products_rescan_pending:
                self._products_rescan_pending = False
                self._products_rescan_pending_after = True
            QTimer.singleShot(0, self.refresh_products)

    def _show_error(self, exc: Exception, trace: str) -> None:
        try:
            dm.ensure_dirs()
            with open(dm.DATA_DIR / "error.log", "a", encoding="utf-8") as stream:
                stream.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{trace}\n")
        except OSError:
            pass
        self.info(
            "Ocurrió un error",
            f"{type(exc).__name__}: {exc}\n\nDetalles guardados en:\n{dm.DATA_DIR / 'error.log'}",
            "error",
        )

    def info(self, title: str, message: str, kind: str = "info") -> None:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(message)
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.setIcon({
            "info": QMessageBox.Icon.Information,
            "ask": QMessageBox.Icon.Question,
            "warn": QMessageBox.Icon.Warning,
            "error": QMessageBox.Icon.Critical,
        }.get(kind, QMessageBox.Icon.Information))
        box.exec()

    def confirm(
        self,
        title: str,
        message: str,
        yes: str = "Continuar",
        kind: str = "ask",
    ) -> bool:
        return self.choose(title, message, [(yes, True), ("Cancelar", False)], kind, 0) is True

    def choose(
        self,
        title: str,
        message: str,
        buttons: list[tuple[str, Any]],
        kind: str = "warn",
        default: int = 0,
    ) -> Any:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(message)
        box.setIcon({
            "info": QMessageBox.Icon.Information,
            "ask": QMessageBox.Icon.Question,
            "warn": QMessageBox.Icon.Warning,
            "error": QMessageBox.Icon.Critical,
        }.get(kind, QMessageBox.Icon.Warning))
        qt_buttons = []
        for label, value in buttons:
            qt_button = box.addButton(label, QMessageBox.ButtonRole.ActionRole)
            qt_buttons.append((qt_button, value))
        if qt_buttons:
            box.setDefaultButton(qt_buttons[min(default, len(qt_buttons) - 1)][0])
            box.setEscapeButton(qt_buttons[-1][0])
        box.exec()
        clicked = box.clickedButton()
        for button, value in qt_buttons:
            if clicked is button:
                return value
        return buttons[-1][1] if buttons else None

    def ask_text(self, title: str, message: str, initial: str = "") -> Optional[str]:
        text, accepted = QInputDialog.getText(
            self,
            title,
            message,
            QLineEdit.EchoMode.Normal,
            initial,
        )
        return text if accepted else None

    def daz_ok(self) -> bool:
        if not dm.daz_running():
            return True
        return self.choose(
            "Daz Studio está abierto",
            "Daz Studio puede tener archivos en uso y algunos no se podrán mover.\n\n"
            "Lo mejor es cerrarlo antes de desinstalar.",
            [("Continuar igual", True), ("Cancelar", False)],
            "warn",
            1,
        ) is True

    # -------------------------------------------------------- biblioteca y config
    def _configured_library(self) -> Optional[Path]:
        try:
            value = dm.load_config().get("library")
        except (OSError, ValueError, TypeError):
            value = None
        if value and Path(value).is_dir():
            return Path(value)
        return None

    def _ask_library(self) -> Optional[Path]:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar biblioteca DAZ",
            str(DEFAULT_LIBRARY if DEFAULT_LIBRARY.is_dir() else Path.home()),
        )
        return Path(selected) if selected else None

    def _set_library(self, library: Path | str, persist: bool = True) -> None:
        path = Path(library).expanduser()
        if not path.is_dir():
            self.info("Librería", "La carpeta seleccionada no existe o no está disponible.", "error")
            return
        resolved = path.resolve()
        if resolved in [dm.APP_DIR, *dm.APP_DIR.parents]:
            self.info(
                "Yagih Daz Manager",
                "La aplicación está dentro de la librería seleccionada.\n"
                "Muévela a otra carpeta (por ejemplo, Documentos) y vuelve a abrirla.",
                "error",
            )
            self.close()
            return
        dm.set_library_context(path, migrate_legacy=persist)
        self.lib = path
        self._cancel_product_preview()
        if hasattr(self, "customization_tab"):
            self.customization_tab.set_library(path)
        dialog = getattr(self, "_settings_dialog", None)
        if dialog is not None:
            dialog.set_library(path)
        if persist:
            config = dm.load_config()
            config["library"] = str(path)
            dm.CONFIG.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
        self.pending = {}
        self.zip_plan = []
        self.zip_paths = []
        self.zip_conflicts = []
        self.tex_found = None
        self._clear(self.zip_tree)
        self._clear(self.new_tree)
        self._clear(self.prod_tree)
        self._clear(self.q_tree)
        self._clear(self.tex_tree)
        self.zip_info.clear()
        self.new_info.clear()
        self.q_info.clear()
        self.tex_info.setText(
            "" if self.pillow else
            "Pillow no está instalado. El escaneo y la reducción de imágenes están desactivados."
        )
        if not dm.BASELINE.exists():
            self.new_info.setText(
                "Aún no hay base. Si vas a instalar a mano, créala primero con tu librería como la quieres."
            )
        self.refresh_buttons()
        if hasattr(self, "tabs") and not self.busy:
            # La pestaña visible debe reflejar la biblioteca nueva sin exigir cambiar de pestaña.
            self._on_tab(self.tabs.currentIndex())

    def on_change_lib(self) -> None:
        if self.busy:
            return
        selected = self._ask_library()
        if not selected or self.lib is None or selected.resolve() == self.lib.resolve():
            return
        if not self.confirm(
            "Cambiar librería",
            "Cada biblioteca tiene su propia BASE, productos, respaldos, cuarentena "
            "y AssetDatabase. La biblioteca actual conservará sus registros; la nueva "
            "se abrirá con su propio espacio de datos.",
            "Cambiar",
            "warn",
        ):
            return
        self._set_library(selected, persist=True)

    def _save_cfg(self, **values: Any) -> None:
        try:
            config = dm.load_config()
            config.update(values)
            dm.CONFIG.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError):
            pass

    def _library_preferences(self) -> dict[str, Any]:
        path = Path(dm.LIBRARY_DATA_DIR) / "settings.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError, TypeError):
            pass
        try:
            config = dm.load_config()
        except (OSError, ValueError, TypeError):
            config = {}
        return {"dias_cuarentena": config.get("dias_cuarentena", 30),
                "warn_old_quarantine": config.get("warn_old_quarantine", True)}

    def _save_library_preferences(self, **values: Any) -> None:
        current = self._library_preferences()
        current.update(values)
        dm._atomic_write_json(Path(dm.LIBRARY_DATA_DIR) / "settings.json", current)

    def _library_pref_int(self, key: str, default: int) -> int:
        try:
            value = int(self._library_preferences().get(key, default))
            return value if value > 0 else default
        except (TypeError, ValueError):
            return default

    def _animate_settings_button(self, opening: bool) -> None:
        if self._settings_button_animation is not None:
            self._settings_button_animation.stop()
        animation = QPropertyAnimation(self.settings_button, b"rotation", self)
        animation.setDuration(260)
        animation.setStartValue(self.settings_button.rotation)
        # El engranaje oficial Lucide tiene seis dientes: un paso completo son 60°.
        # Al cerrar vuelve a 0° (secciones 16.27 y 16.30).
        animation.setEndValue(60.0 if opening else 0.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic if opening else QEasingCurve.Type.InOutCubic)
        self._settings_button_animation = animation
        animation.start()

    def open_settings(self) -> None:
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.reject()
            return
        try:
            config = dm.load_config()
        except (OSError, ValueError, TypeError):
            config = {}
        config.update(self._library_preferences())
        dialog = SettingsDialog(
            self, config, self.lib, on_change_library=self.on_change_lib
        )
        self._settings_dialog = dialog
        dialog.finished.connect(lambda result, current=dialog: self._finish_settings(current, result))
        self._animate_settings_button(True)
        dialog.open_animated()

    def _finish_settings(self, dialog: SettingsDialog, result: int) -> None:
        if self._settings_dialog is dialog:
            self._settings_dialog = None
        self._animate_settings_button(False)
        if result != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        library_values = {
            "dias_cuarentena": values.pop("dias_cuarentena"),
            "warn_old_quarantine": values.pop("warn_old_quarantine"),
        }
        self._save_cfg(**values)
        if self.lib is not None:
            try:
                self._save_library_preferences(**library_values)
            except OSError as exc:
                self.info("Configuración", f"No se pudieron guardar las preferencias de biblioteca: {exc}", "error")
                return
        self.lock_tabs = values["lock_tabs"]
        self.tabs.setMovable(not self.lock_tabs)
        self.preview_enabled = values["preview_enabled"]
        self.preview_delay_ms = values["preview_delay_ms"]
        self.preview_size = values["preview_size"]
        self.preview_resolution = values["preview_resolution"]
        self.preview_quality = values["preview_quality"]
        self.preview_cache_limit_mb = values["preview_cache_limit_mb"]
        self.preview_switch_behavior = values["preview_switch_behavior"]
        self._apply_preview_cache_limit()
        self._cancel_product_preview()
        if dialog.reset_tab_order_requested:
            self._restore_default_tab_order()
        self.status_label.setText("Configuración guardada.")

    def _restore_default_tab_order(self) -> None:
        order = [
            "Instalar ZIP",
            "Detección manual",
            "Productos",
            "Cuarentena",
            "Texturas",
            "Personalizar",
        ]
        bar = self.tabs.tabBar()
        for target_index, title in enumerate(order):
            widget = self._tab_widgets.get(title)
            if widget is None:
                continue
            current_index = self.tabs.indexOf(widget)
            if current_index >= 0 and current_index != target_index:
                bar.moveTab(current_index, target_index)
        self._save_tab_order()
        self._update_tab_icons()

    def _restore_window_geometry(self) -> None:
        try:
            config = dm.load_config()
            encoded = config.get("window_geometry")
            if not config.get("remember_window_geometry", True) or not isinstance(encoded, str):
                return
            geometry = QByteArray.fromBase64(encoded.encode("ascii"))
            if not geometry.isEmpty():
                self.restoreGeometry(geometry)
        except (OSError, ValueError, TypeError):
            pass

    def _apply_preview_cache_limit(self) -> None:
        QPixmapCache.setCacheLimit(self.preview_cache_limit_mb * 1024)

    @staticmethod
    def _preview_identity(product_key: str, data: Optional[dict[str, Any]] = None) -> str:
        data = data if isinstance(data, dict) else {}
        return str(data.get("asset_record_id") or data.get("instalacion_id") or f"legacy:{product_key}")

    @staticmethod
    def _preview_file(identity: str) -> Path:
        digest = hashlib.sha256(str(identity).encode("utf-8")).hexdigest()
        return Path(dm.LIBRARY_DATA_DIR) / "previews" / f"{digest}.jpg"

    def _write_product_preview(self, product_key: str, data: Optional[dict[str, Any]], source_path: str | Path) -> Path:
        source = Path(source_path)
        if not source.is_file():
            raise FileNotFoundError(f"No existe la imagen seleccionada: {source}")
        destination = self._preview_file(self._preview_identity(product_key, data))
        folder = destination.parent
        if folder.is_symlink():
            raise OSError("La carpeta local de vistas previas no es segura.")
        folder.mkdir(parents=True, exist_ok=True)
        reader = QImageReader(str(source))
        reader.setAutoTransform(True)
        original_size = reader.size()
        resolution = self.preview_resolution
        if original_size.isValid():
            reader.setScaledSize(original_size.scaled(
                QSize(resolution, resolution), Qt.AspectRatioMode.KeepAspectRatio
            ))
        image = reader.read()
        if image.isNull():
            raise ValueError("Qt no pudo leer la imagen seleccionada.")
        if image.width() > resolution or image.height() > resolution:
            image = image.scaled(QSize(resolution, resolution), Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
        canvas = QImage(resolution, resolution, QImage.Format.Format_RGB32)
        canvas.fill(QColor(BG))
        painter = QPainter(canvas)
        painter.drawImage(QPoint((resolution-image.width())//2, (resolution-image.height())//2), image)
        painter.end()
        temporary = destination.with_name(destination.stem + "." + uuid.uuid4().hex + ".tmp.jpg")
        try:
            if not canvas.save(str(temporary), "JPEG", self.preview_quality):
                raise OSError("No se pudo comprimir la vista previa.")
            os.replace(temporary, destination)
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        return destination

    def _selected_product_has_preview(self) -> bool:
        key = self.root_of(self.prod_tree)
        if not key:
            return False
        data = dm.load_products().get(key, {})
        return self._preview_file(self._preview_identity(key, data)).is_file()

    def on_prod_assign_preview(self) -> None:
        key = self.root_of(self.prod_tree)
        if not key:
            self.info("Vista previa", "Selecciona un producto de la lista.")
            return
        data = dm.load_products().get(key)
        if data is None:
            self.info("Vista previa", "No se encontró el registro del producto.", "warn")
            return
        source, _filter = QFileDialog.getOpenFileName(
            self, "Elegir imagen de vista previa", str(Path.home()),
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)"
        )
        if not source:
            return
        try:
            self._write_product_preview(key, data, source)
        except (OSError, ValueError) as exc:
            self.info("Vista previa", f"No se pudo guardar la imagen: {exc}", "error")
            return
        QPixmapCache.clear()
        self.status_label.setText(f"Vista previa asignada a {self._product_label(key, data)}.")
        self.refresh_buttons()

    def on_prod_remove_preview(self) -> None:
        key = self.root_of(self.prod_tree)
        if not key:
            return
        data = dm.load_products().get(key, {})
        path = self._preview_file(self._preview_identity(key, data))
        if not path.is_file():
            return
        if not self.confirm("Quitar vista previa",
            f"Se quitará la copia de vista previa de «{self._product_label(key, data)}». La imagen fuente no se modificará.",
            "Quitar", "warn"):
            return
        try:
            path.unlink()
        except OSError as exc:
            self.info("Vista previa", f"No se pudo quitar la imagen: {exc}", "error")
            return
        QPixmapCache.clear()
        self.status_label.setText("Vista previa quitada.")
        self.refresh_buttons()

    def _setup_product_preview_hover(self) -> None:
        self._hover_preview_item: Optional[QTreeWidgetItem] = None
        self._hover_preview_identity: Optional[str] = None
        self._visible_preview_identity: Optional[str] = None
        self._preview_cursor_global = QPoint()
        self._preview_animation: Optional[QPropertyAnimation] = None
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.timeout.connect(self._show_product_preview)
        self._preview_popup = QFrame(self, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self._preview_popup.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._preview_popup.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._preview_popup.setWindowOpacity(0.0)
        popup_layout = QVBoxLayout(self._preview_popup)
        popup_layout.setContentsMargins(5, 5, 5, 5)
        self._preview_popup_label = QLabel()
        self._preview_popup_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_popup_label.setFixedSize(self.preview_size, self.preview_size)
        popup_layout.addWidget(self._preview_popup_label)
        self._preview_popup.setStyleSheet(f"QFrame {{ background:{DARK}; border:1px solid {PURPLE}; }}")
        self.prod_tree.viewport().setMouseTracking(True)
        self.prod_tree.viewport().installEventFilter(self)
        self.prod_tree.installEventFilter(self)
        self.installEventFilter(self)
        self.prod_tree.verticalScrollBar().valueChanged.connect(
            lambda _value: self._cancel_product_preview()
        )
        self.prod_tree.horizontalScrollBar().valueChanged.connect(
            lambda _value: self._cancel_product_preview()
        )
        self.tabs.currentChanged.connect(self._on_preview_tab_changed)

    def _on_preview_tab_changed(self, _index: int) -> None:
        if self.tabs.currentWidget() is not self.products_tab:
            self._cancel_product_preview()

    def _animate_product_preview(self, show: bool) -> None:
        if self._preview_animation is not None:
            self._preview_animation.stop()
        if show:
            if not self._preview_popup.isVisible():
                self._preview_popup.setWindowOpacity(0.0)
                self._preview_popup.show()
            self._preview_popup.raise_()
            self._position_product_preview()
            start, end = self._preview_popup.windowOpacity(), 1.0
        else:
            if not self._preview_popup.isVisible():
                self._visible_preview_identity = None
                return
            start, end = self._preview_popup.windowOpacity(), 0.0
        animation = QPropertyAnimation(self._preview_popup, b"windowOpacity", self)
        animation.setDuration(140)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.setStartValue(start)
        animation.setEndValue(end)
        if not show:
            animation.finished.connect(self._finish_product_preview_hide)
        self._preview_animation = animation
        animation.start()

    def _finish_product_preview_hide(self) -> None:
        if self._preview_popup.windowOpacity() <= 0.01:
            self._preview_popup.hide()
            self._visible_preview_identity = None

    def _cancel_product_preview(self) -> None:
        self._preview_timer.stop()
        self._hover_preview_item = None
        self._hover_preview_identity = None
        self._animate_product_preview(False)

    def _schedule_product_preview(self, item: Optional[QTreeWidgetItem]) -> None:
        if not self.preview_enabled or item is None or item.parent() is not None:
            self._cancel_product_preview()
            return
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(key, str):
            self._cancel_product_preview()
            return
        identity = str(self.prod_tree._meta.get(key, {}).get("preview_identity") or f"legacy:{key}")
        if self._hover_preview_item is item and self._hover_preview_identity == identity and (
            self._preview_timer.isActive() or self._visible_preview_identity == identity
        ):
            return
        self._preview_timer.stop()
        if self._visible_preview_identity != identity and self.preview_switch_behavior == "hide_previous":
            self._animate_product_preview(False)
        self._hover_preview_item = item
        self._hover_preview_identity = identity
        self._preview_timer.start(self.preview_delay_ms)

    def _position_product_preview(self) -> None:
        if not self._preview_popup.isVisible():
            return
        cursor = self._preview_cursor_global
        if cursor.isNull():
            cursor = self.mapToGlobal(self.rect().center())
        width, height = self._preview_popup.width(), self._preview_popup.height()
        offset = 18
        point = QPoint(cursor.x() + offset, cursor.y() + offset)
        screen = QApplication.screenAt(cursor) or QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            if point.x() + width > available.right() + 1:
                point.setX(cursor.x() - width - offset)
            if point.y() + height > available.bottom() + 1:
                point.setY(cursor.y() - height - offset)
            point.setX(max(available.left(), min(point.x(), available.right() + 1 - width)))
            point.setY(max(available.top(), min(point.y(), available.bottom() + 1 - height)))
        self._preview_popup.move(point)

    def _show_product_preview(self) -> None:
        item, identity = self._hover_preview_item, self._hover_preview_identity
        if item is None or not identity or not self.preview_enabled:
            self._cancel_product_preview()
            return
        path = self._preview_file(identity)
        try:
            st = path.stat()
        except OSError:
            self._animate_product_preview(False)
            return
        cache_key = f"daz-manager-preview:{identity}:{st.st_mtime_ns}:{st.st_size}:{self.preview_size}"
        pixmap = QPixmapCache.find(cache_key)
        if pixmap is None or pixmap.isNull():
            source = QPixmap(str(path))
            if source.isNull():
                self._animate_product_preview(False)
                return
            pixmap = source.scaled(self.preview_size, self.preview_size,
                                   Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            QPixmapCache.insert(cache_key, pixmap)
        self._preview_popup_label.setFixedSize(self.preview_size, self.preview_size)
        self._preview_popup_label.setPixmap(pixmap)
        self._preview_popup.adjustSize()
        self._visible_preview_identity = identity
        self._position_product_preview()
        self._animate_product_preview(True)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.prod_tree.viewport():
            if event.type() == QEvent.Type.MouseMove:
                try:
                    pos = event.position().toPoint()
                except AttributeError:
                    pos = event.pos()
                self._preview_cursor_global = self.prod_tree.viewport().mapToGlobal(pos)
                self._schedule_product_preview(self.prod_tree.itemAt(pos))
                self._position_product_preview()
            elif event.type() in (QEvent.Type.Leave, QEvent.Type.Hide, QEvent.Type.Wheel):
                self._cancel_product_preview()
        elif watched is self.prod_tree and event.type() in (QEvent.Type.Hide, QEvent.Type.Wheel):
            self._cancel_product_preview()
        elif watched is self and event.type() in (QEvent.Type.WindowStateChange, QEvent.Type.ActivationChange):
            if self.isMinimized() or not self.isActiveWindow():
                self._cancel_product_preview()
        return super().eventFilter(watched, event)

    @staticmethod
    def _cfg_int(key: str, default: int) -> int:
        try:
            value = int(dm.load_config().get(key, default))
            return value if value > 0 else default
        except (TypeError, ValueError, OSError):
            return default

    # ------------------------------------------------------ inicio y navegación
    def _startup_checks(self) -> None:
        if self.lib is None or self.busy:
            return
        trial_days = self._cfg_int("dias_prueba", 7)
        quarantine_days = self._library_pref_int("dias_cuarentena", 30)
        warn_old_quarantine = bool(self._library_preferences().get("warn_old_quarantine", True))

        def work():
            trial = []
            recovery = dm.pending_installation_recovery()
            for name, data in dm.load_products().items():
                days = dm.days_since(data.get("fecha"))
                if data.get("estado") == "prueba" and days >= trial_days:
                    trial.append((name, self._product_label(name, data), days))
            trial.sort(key=lambda item: (-item[2], item[1].casefold()))
            # En el arranque solo se consulta la antigüedad de las carpetas.
            # Calcular su tamaño exige recorrer recursivamente cada archivo y puede
            # bloquear durante mucho tiempo en cuarentenas grandes.
            old = []
            if warn_old_quarantine and dm.QUARANTINE.exists():
                old = [
                    folder.name
                    for folder in dm.QUARANTINE.iterdir()
                    if folder.is_dir() and dm.quarantine_age(folder) >= quarantine_days
                ]
            return trial, old, recovery

        def done(result):
            trial, old, recovery = result
            recoverable = [item for item in recovery if item["recoverable"]]
            manual_review = [item for item in recovery if not item["recoverable"]]
            if recoverable:
                lines = [
                    f"• {item['product_name']} — {item['status']} — {item['file_count']} archivos"
                    for item in recoverable[:10]
                ]
                if len(recoverable) > 10:
                    lines.append(f"… y {len(recoverable) - 10} más")
                action = self.choose(
                    "Operaciones interrumpidas",
                    "Se encontraron transacciones que no finalizaron correctamente. "
                    "Puedes solicitar un rollback; se comprobará el hash de cada archivo y "
                    "se preservarán los cambios externos.\n\n" + "\n".join(lines),
                    [("Revertir operaciones", "recover"), ("Más tarde", None)],
                    "warn",
                    1,
                )
                if action == "recover" and self.daz_ok():
                    ids = [item["installation_id"] for item in recoverable]
                    def recovery_done(results):
                        failed = [item for item in results if not item.get("success")]
                        self.refresh_products()
                        self.info(
                            "Recuperación terminada",
                            f"Operaciones procesadas: {len(results)}. "
                            f"Con conflictos o errores: {len(failed)}. "
                            "Revisa Productos y los diarios si hubo incidencias.",
                            "warn" if failed else "info",
                        )
                    self.run_bg(
                        lambda: dm.recover_incomplete_installations(self.lib, ids),
                        recovery_done,
                        "Revirtiendo transacciones interrumpidas...",
                    )
                    return
            if manual_review:
                self.info(
                    "Transacciones para revisar",
                    "Hay operaciones que quedaron durante la confirmación de un producto. "
                    "No se revirtieron automáticamente porque podrían reflejar una decisión "
                    "de conservar ya iniciada. Revisa sus registros antes de continuar.\n\n"
                    + "\n".join(
                        f"• {item['product_name']} — {item['status']}"
                        for item in manual_review[:8]
                    ),
                    "warn",
                )
            if trial:
                lines = [f"  {label}  ({days} días)" for _key, label, days in trial[:12]]
                if len(trial) > 12:
                    lines.append(f"  … y {len(trial) - 12} más")
                action = self.choose(
                    "Productos en prueba",
                    f"{len(trial)} producto(s) llevan {trial_days} días o más «en prueba»:\n\n"
                    + "\n".join(lines)
                    + "\n\nDecide si los conservas o desinstalas en la pestaña Productos.",
                    [("Ver productos", "go"), ("Más tarde", None)],
                    "ask",
                    0,
                )
                if action == "go":
                    self.tabs.setCurrentWidget(self.products_tab)
            if old:
                action = self.choose(
                    "Cuarentena antigua",
                    f"{len(old)} carpeta(s) tienen {quarantine_days} días o más.\n\n"
                    "¿Eliminarlas definitivamente? No se puede deshacer.",
                    [("Eliminar", True), ("Ahora no", False)],
                    "warn",
                    1,
                )
                if action is True:
                    self._purge_quarantine(quarantine_days)

        self.run_bg(work, done, "Revisando productos y cuarentena...")

    def _bind_keys(self) -> None:
        shortcut_tabs = (
            self.zip_tab,
            self.manual_tab,
            self.products_tab,
            self.quarantine_tab,
            self.textures_tab,
        )
        for index, widget in enumerate(shortcut_tabs, 1):
            shortcut = self.addAction(f"Tab {index}")
            shortcut.setShortcut(f"Ctrl+{index}")
            shortcut.triggered.connect(
                lambda checked=False, target=widget: self.tabs.setCurrentWidget(target)
            )
        open_action = self.addAction("Elegir ZIP")
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.on_pick_zip)
        refresh_action = self.addAction("Actualizar")
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self._refresh_current)
        delete_action = self.addAction("Eliminar seleccionado")
        delete_action.setShortcut("Delete")
        delete_action.triggered.connect(self._on_delete_key)
        cancel_action = self.addAction("Cancelar tarea")
        cancel_action.setShortcut("Escape")
        cancel_action.triggered.connect(self._cancel_tex)

    def _on_tab(self, index: int) -> None:
        widget = self.tabs.widget(index)
        if self.busy:
            if widget is self.products_tab or widget is self.customization_tab:
                self._products_refresh_pending = True
            return
        if widget is self.products_tab:
            self.refresh_products()
        elif widget is self.customization_tab:
            if not self.customization_tab._products_initialized:
                self.refresh_products()
            else:
                self.customization_tab.ensure_loaded()
        elif widget is self.quarantine_tab:
            self.refresh_quarantine()

    def _refresh_current(self) -> None:
        if self.busy or self.lib is None:
            return
        widget = self.tabs.currentWidget()
        if widget is self.zip_tab:
            if self.zip_paths:
                self.load_zips(self.zip_paths)
        elif widget is self.manual_tab:
            self.on_detect()
        elif widget is self.products_tab:
            self.refresh_products()
        elif widget is self.quarantine_tab:
            self.refresh_quarantine()
        elif widget is self.textures_tab:
            if self.pillow:
                self.on_tex_scan()
            else:
                self.tex_info.setText(
                    "Pillow no está instalado. El escaneo y la reducción de imágenes están desactivados."
                )
        elif widget is self.customization_tab:
            self.refresh_products(rescan_customization=True)

    def _on_delete_key(self) -> None:
        if self.busy or self.lib is None:
            return
        widget = self.tabs.currentWidget()
        if widget is self.products_tab:
            self.on_prod_remove()
        elif widget is self.quarantine_tab:
            self.on_q_delete()

    def _cancel_tex(self) -> None:
        if self.cancel_ev is not None and not self.cancel_ev.is_set():
            self.cancel_ev.set()
            self.status_label.setText("Cancelando…")

    # ------------------------------------------------------------ árbol common
    def _report_move(
        self,
        moved: list[str],
        errors: list[tuple[str, str]],
        notes: tuple | list = (),
        detail: tuple | list = (),
    ) -> None:
        lines = [f"Se movieron {len(moved)} archivos a cuarentena."] + list(notes)
        if errors:
            lines.extend([
                "",
                f"ATENCIÓN: {len(errors)} archivos NO se pudieron mover. Lo más probable "
                "es que estén en uso: cierra Daz Studio y repite la operación.",
                f"Ejemplo: {errors[0][0]}",
            ])
        try:
            report = dm.LIBRARY_DATA_DIR / "ultimo_informe.txt"
            body = [
                f"Informe {datetime.now():%Y-%m-%d %H:%M:%S}",
                f"Movidos: {len(moved)}",
                f"No movidos: {len(errors)}",
            ]
            body += [f"NO MOVIDO  {rel}  ->  {error}" for rel, error in errors] + list(detail)
            report.write_text("\n".join(body), encoding="utf-8")
            if errors or detail:
                lines.extend(["", f"Detalle completo en:\n{report}"])
        except OSError:
            pass
        self.info("Listo", "\n".join(lines), "warn" if errors else "info")

    # -------------------------------------------------------------- instalar ZIP
    def on_pick_zip(self) -> None:
        if self.busy:
            return
        start = Path.home() / "Downloads"
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Elige uno o varios ZIP",
            str(start if start.is_dir() else Path.home()),
            "Archivos ZIP (*.zip);;Todos los archivos (*.*)",
        )
        if paths:
            self.load_zips(paths)

    def on_zip_clear(self) -> None:
        self.zip_plan = []
        self.zip_paths = []
        self.zip_conflicts = []
        self.zip_root_mappings = {}
        self._clear(self.zip_tree)
        self.zip_info.clear()
        self.refresh_buttons()

    def load_zips(self, paths: list[str]) -> None:
        if self.busy:
            self.info("Espera un momento", "Hay una tarea en curso. Espera a que termine.")
            return
        zips = [
            path for path in dict.fromkeys(str(Path(value)) for value in paths)
            if path.lower().endswith(".zip") and os.path.isfile(path)
        ]
        if not zips:
            self.info("Sin ZIP", "No encontré archivos .zip en lo que elegiste.")
            return
        self.zip_paths = zips

        # Las estructuras no reconocidas no se instalan a ciegas: el usuario
        # elige la carpeta final dentro de la biblioteca para cada raíz ambigua.
        pre_scanned = {}
        mapping_errors = []
        mapping_cache = getattr(self, "zip_root_mappings", {})
        for path in zips:
            try:
                entries, skipped = dm.zip_scan(path, include_unmapped=True)
            except Exception as exc:  # noqa: BLE001
                mapping_errors.append(f"{Path(path).name}: {type(exc).__name__}: {exc}")
                continue
            mappings = dict(mapping_cache.get(path, {}))
            roots = sorted({
                entry["mapping_root"]
                for entry in entries if entry.get("needs_mapping")
            }, key=str.casefold)
            for root_name in roots:
                cached = mappings.get(root_name.casefold())
                if cached is not None:
                    continue
                sample = next(
                    entry for entry in entries
                    if entry.get("needs_mapping")
                    and entry["mapping_root"].casefold() == root_name.casefold()
                )
                first_folder = sample["mapping_rel"].split("/", 1)[0]
                suggested = (
                    f"People/{root_name}"
                    if root_name.casefold().startswith("genesis ")
                    else "People"
                    if first_folder.casefold().startswith("genesis ")
                    else ""
                )
                destination_rel = self.ask_text(
                    "Asignar destino del contenido",
                    f"El ZIP «{Path(path).name}» contiene una carpeta sin destino DAZ reconocido: "
                    f"«{root_name}».\n\n"
                    "Escribe la ruta relativa de destino dentro de tu biblioteca DAZ. "
                    "Ejemplo: People/Genesis 8 Female.\n"
                    "La estructura interna restante se conservará debajo de esa ruta. "
                    "Deja el campo vacío para usar la raíz de la biblioteca.",
                    suggested,
                )
                if destination_rel is None:
                    mapping_errors.append(
                        f"{Path(path).name}: se omitió «{root_name}» porque no se asignó un destino."
                    )
                    continue
                destination_rel = destination_rel.strip().replace("\\", "/")
                destination_parts = dm._zip_safe_parts(destination_rel) if destination_rel else []
                if destination_rel and not destination_parts:
                    mapping_errors.append(
                        f"{Path(path).name}: la ruta de destino para «{root_name}» no es válida."
                    )
                    continue
                destination_rel = "/".join(destination_parts)
                probe_rel = "/".join(
                    part for part in (destination_rel, sample["mapping_rel"]) if part
                )
                if dm.target(self.lib, probe_rel) is None:
                    mapping_errors.append(
                        f"{Path(path).name}: el destino de «{root_name}» queda fuera de la biblioteca DAZ."
                    )
                    continue
                mappings[root_name.casefold()] = destination_rel
            mapping_cache[path] = mappings
            pre_scanned[path] = (entries, skipped, mappings)
        self.zip_root_mappings = mapping_cache

        texture_limit = self.tex_group.checkedId() if self.pillow else 0

        reduced_owned: set[str] = set()
        for data in dm.load_products().values():
            if data.get("texturas"):
                reduced_owned.update(rel.lower() for rel in data.get("archivos", []))

        def work():
            plan, errors = [], list(mapping_errors)
            crc_cache = _load_crc_cache()
            crc_cache_dirty: set[str] = set()
            for path in zips:
                name = Path(path).name
                print(f"Analizando {name}...")
                try:
                    if path not in pre_scanned:
                        continue
                    raw_entries, _skipped, mappings = pre_scanned[path]
                    entries = []
                    for raw_entry in raw_entries:
                        entry = dict(raw_entry)
                        if entry.get("needs_mapping"):
                            destination_rel = mappings.get(
                                entry["mapping_root"].casefold()
                            )
                            if destination_rel is None:
                                continue
                            entry["rel"] = "/".join(
                                part for part in (destination_rel, entry["mapping_rel"])
                                if part
                            )
                        entries.append(entry)
                    if not entries:
                        continue
                    meta = dm.zip_meta(path)
                    # Las dimensiones solo hacen falta cuando se ha pedido reducir
                    # texturas. En modo Originales evitamos descomprimirlas al analizar.
                    dims = dm.zip_texture_dims(path, entries) if texture_limit else []
                except Exception as exc:
                    errors.append(f"{name}: {exc}")
                    continue

                rows, entry_map = [], {}
                counts = {"new": 0, "same": 0, "diff": 0}
                for entry in entries:
                    target = dm.target(self.lib, entry["rel"])
                    if target is None:
                        continue
                    try:
                        target_stat = os.stat(dm.lp(target))
                        is_regular_file = stat.S_ISREG(target_stat.st_mode)
                    except OSError:
                        target_stat = None
                        is_regular_file = False

                    if is_regular_file and target_stat is not None:
                        try:
                            same = target_stat.st_size == entry["size"]
                            if same:
                                same = (
                                    _cached_crc32_file(
                                        target, target_stat, crc_cache, crc_cache_dirty
                                    )
                                    == entry["crc"]
                                )
                        except OSError:
                            same = False
                        if (
                            not same
                            and entry["rel"].lower() in reduced_owned
                            and dm.is_texture(entry["rel"])
                        ):
                            same = True
                        state = "same" if same else "diff"
                    else:
                        state = "new"

                    counts[state] += 1
                    rows.append((entry["rel"], entry["size"], state))
                    entry_map[entry["rel"]] = entry["entry"]

                plan.append({
                    "path": path,
                    "name": meta["nombre"] or Path(path).stem,
                    "meta": meta,
                    "dims": dims,
                    "dims_ready": bool(texture_limit) or not self.pillow,
                    "rows": rows,
                    "entries": entry_map,
                    "counts": counts,
                })
            if crc_cache_dirty:
                _save_crc_cache(crc_cache)
            return plan, errors, texture_limit

        def done(result):
            plan, errors, analyzed_texture_limit = result
            current_texture_limit = self.tex_group.checkedId() if self.pillow else 0
            # Si el usuario cambió el modo durante el análisis, repetimos con el
            # ajuste actual para no mostrar estimaciones incompletas.
            if current_texture_limit != analyzed_texture_limit:
                self.load_zips(self.zip_paths)
                return
            self.zip_conflicts = _zip_destination_conflicts(plan)
            self.zip_plan = plan
            self._render_zip()
            self.refresh_buttons()
            if errors:
                self.info("Problemas con algunos ZIP", "\n".join(errors), "error")

        self.run_bg(work, done, "Analizando ZIP...")

    def _on_tex_choice(self, value: int) -> None:
        self._save_cfg(tex_max=value)
        if self.zip_plan and value and any(
            not product.get("dims_ready", False) for product in self.zip_plan
        ):
            self.load_zips(self.zip_paths)
            return
        if self.zip_plan:
            self._render_zip()

    def _render_zip(self) -> None:
        plan = self.zip_plan
        limit = self.tex_group.checkedId() if self.pillow else 0
        products, total_new, total_same, total_diff = [], 0, 0, 0
        texture_count = old_size = new_size = 0
        for product in plan:
            counts, meta = product["counts"], product["meta"]
            bits = [f"{counts['new']} nuevos"]
            if counts["same"]:
                bits.append(f"{counts['same']} iguales")
            if counts["diff"]:
                bits.append(f"{counts['diff']} distintos")
            reduce, texture_note = set(), ""
            if limit:
                todo = {row[0] for row in product["rows"] if row[2] in ("new", "diff")}
                dims = [dim for dim in product["dims"] if dim[0] in todo]
                count, old, new = dm.estimate_reduction(dims, limit)
                if count:
                    reduce = {dim[0] for dim in dims if max(dim[1], dim[2]) > limit}
                    texture_note = (
                        f"Texturas: {count} se reducirán a máx. {limit} px "
                        f"({dm.human(old)} → ~{dm.human(new)})"
                    )
                    texture_count += count
                    old_size += old
                    new_size += new
            pid = meta.get("producto_id")
            if pid and meta.get("parte") and meta["parte"] > 1:
                pid = f"{pid} (parte {meta['parte']})"
            product_meta = {
                "nombre": product["name"],
                "zip": meta.get("zip_nombre"),
                "producto": pid,
                "estado": "por instalar",
                "tex": texture_note,
            }
            products.append({
                "key": product["path"],
                "name": product["name"],
                "rows": product["rows"],
                "reduce": reduce,
                "meta": product_meta,
                "summary": " · ".join(bits),
            })
            total_new += counts["new"]
            total_same += counts["same"]
            total_diff += counts["diff"]

        self.fill_tree(self.zip_tree, products, select_first=True)
        if not plan:
            self.zip_info.clear()
            self.install_button.setToolTip("Analiza uno o varios ZIP para comprobar qué archivos se pueden instalar.")
            return

        message = f"{len(plan)} ZIP · {total_new} archivos nuevos"
        if total_same:
            message += f" · {total_same} ya existen iguales"
        if total_diff:
            message += f" · {total_diff} existen distintos"
        if total_new == 0 and total_diff == 0:
            message += "\nTodo el contenido ya está instalado. No hay archivos que copiar."
            self.install_button.setToolTip(
                "No hay archivos nuevos ni diferentes. Todos los archivos del ZIP ya existen iguales en la biblioteca."
            )
        else:
            self.install_button.setToolTip(
                "Instala los archivos nuevos y permite reemplazar los que tienen contenido diferente."
            )
        if texture_count:
            message += (
                f"\nTexturas: {texture_count} se reducirán a máx. {limit} px · "
                f"{dm.human(old_size)} → ~{dm.human(new_size)}"
            )
        if self.zip_conflicts:
            examples = "\n".join(
                f"  {path}  ← {', '.join(names)}"
                for path, names in self.zip_conflicts[:6]
            )
            message += (
                f"\n\nBLOQUEADO: {len(self.zip_conflicts)} destinos aparecen en más de un ZIP. "
                "Retira uno de los paquetes duplicados o analiza los ZIP por separado."
            )
            if examples:
                message += "\n" + examples
            self.install_button.setToolTip(
                "Instalación bloqueada: resuelve los destinos duplicados entre ZIP."
            )
        self.zip_info.setText(message)

    def on_install(self) -> None:
        if self.zip_conflicts:
            details = "\n".join(
                f"{path}: {', '.join(names)}"
                for path, names in self.zip_conflicts[:12]
            )
            self.info(
                "Conflictos entre ZIP",
                "No se instalará ningún paquete porque varios ZIP contienen rutas de "
                "destino iguales. Analízalos por separado o retira los duplicados.\n\n"
                + details,
                "error",
            )
            return
        plan = [
            product for product in self.zip_plan
            if product["counts"]["new"] or product["counts"]["diff"]
        ]
        if not plan:
            same_count = sum(
                product["counts"].get("same", 0) for product in self.zip_plan
            )
            if same_count:
                self.info(
                    "Nada que instalar",
                    f"El análisis encontró {same_count} archivos y todos ya existen "
                    "iguales en la biblioteca. No es necesario copiarlos otra vez.",
                )
            else:
                self.info(
                    "Nada que instalar",
                    "No hay archivos nuevos ni archivos diferentes que instalar.",
                )
            return

        new_count = sum(product["counts"]["new"] for product in plan)
        diff_count = sum(product["counts"]["diff"] for product in plan)
        max_side = (self.tex_group.checkedId() or None) if self.pillow else None
        overwrite = False
        if diff_count:
            choice = self.choose(
                "Archivos que ya existen",
                f"{diff_count} archivos ya existen con contenido DIFERENTE.\n\n"
                "Sobrescribir: primero se creará y verificará una copia de cada original "
                "en el respaldo de esta instalación.\n"
                "Omitir: esos archivos se dejarán como están.\n"
                "Si falla un respaldo, no se sobrescribirá ningún archivo del paquete.",
                [("Sobrescribir", "over"), ("Omitir", "skip"), ("Cancelar", None)],
                "warn",
                1,
            )
            if choice is None:
                return
            overwrite = choice == "over"

        todo = new_count + (diff_count if overwrite else 0)
        if todo == 0:
            self.info(
                "Nada que instalar",
                "Solo había archivos distintos y elegiste omitirlos.",
            )
            return
        if not diff_count and not self.confirm(
            "Instalar",
            f"Se instalarán {todo} archivos de {len(plan)} producto(s) en tu librería.",
            "Instalar",
        ):
            return

        def work():
            results, errors = [], []
            for product in plan:
                rows = product["rows"]
                items = [
                    (row[0], product["entries"][row[0]], row[2])
                    for row in rows
                ]
                meta = product["meta"]
                extra = {
                    "zip": product["path"],
                    "zip_nombre": meta.get("zip_nombre"),
                    "nombre_comercial": meta.get("nombre") or product["name"],
                    "producto_id": meta.get("producto_id"),
                    "parte": meta.get("parte"),
                    "global_id": meta.get("global_id"),
                    "product_store_idx": meta.get("product_store_idx"),
                    "product_file_guid": meta.get("product_file_guid"),
                    "product_tags": meta.get("product_tags", []),
                    "install_types": meta.get("install_types", []),
                    "user_order_date": meta.get("user_order_date"),
                    "installer_date": meta.get("installer_date"),
                }
                try:
                    result = dm.install_package_transaction(
                        self.lib,
                        product["path"],
                        items,
                        product["name"],
                        "ZIP: " + Path(product["path"]).name,
                        extra=extra,
                        overwrite=overwrite,
                        max_side=max_side,
                    )
                except Exception as exc:  # noqa: BLE001
                    errors.append(
                        f"{product['name']}: {type(exc).__name__}: {exc}"
                    )
                    continue

                if not result["escritos"]:
                    continue
                display_name = str(meta.get("nombre") or product["name"])
                results.append((
                    display_name,
                    len(result["escritos"]),
                    list(result["escritos"]),
                    result,
                ))
            return results, errors

        def done(result):
            results, errors = result
            if errors:
                self.info(
                    "Errores durante la instalación",
                    "\n".join(errors),
                    "error",
                )
            if results:
                installed = sum(row[1] for row in results)
                replaced = sum(len(row[3]["reemplazados"]) for row in results)
                note = f"Se instalaron {installed} archivos."
                if replaced:
                    note += (
                        f" Se reemplazaron {replaced} archivos; sus originales "
                        "quedaron respaldados y verificados para poder restaurarlos."
                    )
                saved = sum(row[3]["ahorro"] for row in results)
                if saved:
                    note += f" Texturas reducidas: ahorro de {dm.human(saved)}."
                entries = []
                for name, _count, rels, result_data in results:
                    extra_note = (
                        f"Texturas: {result_data['reducidas']} reducidas a máx. "
                        f"{max_side} px (ahorro {dm.human(result_data['ahorro'])})"
                        if result_data["reducidas"] else None
                    )
                    entries.append((name, rels, extra_note))
                if bool(dm.load_config().get("show_install_summary", True)):
                    LocationsDialog(
                        self, entries, "Instalado: dónde encontrarlo", note
                    ).exec()
                else:
                    self.status_label.setText(f"Instalación completada: {installed} archivos.")
            elif not errors and bool(dm.load_config().get("show_install_summary", True)):
                self.info(
                    "Instalación terminada",
                    "No se instaló nada: los archivos ya estaban presentes o se omitieron.",
                )
            self.load_zips(self.zip_paths)

        self.run_bg(work, done, "Instalando y verificando respaldos...")
    def on_zip_remove(self) -> None:
        if self.zip_conflicts:
            self.info(
                "Conflictos entre ZIP",
                "No se puede retirar desde una selección ambigua de paquetes. Analiza cada ZIP por separado.",
                "error",
            )
            return
        products = dm.load_products()
        registered_ids: list[str] = []
        legacy_targets: list[tuple[str, list[str]]] = []
        shared_total = 0
        managed_owners = dm.registered_asset_path_owners()

        for product in self.zip_plan:
            matches = dm.find_registered_installations_for_zip(product["path"])
            if len(matches) > 1:
                self.info(
                    "Instalación ambigua",
                    f"Hay varias instalaciones registradas con el mismo ZIP «{product['name']}». "
                    "Retíralas individualmente desde la pestaña Productos.",
                    "error",
                )
                return
            if matches:
                registered_ids.extend(matches)
                continue

            present = [
                row[0] for row in product["rows"]
                if row[2] in ("same", "diff") and dm.exists_rel(self.lib, row[0])
            ]
            managed = [rel for rel in present if rel.casefold() in managed_owners]
            if managed:
                self.info(
                    "Asset gestionado",
                    "Este ZIP contiene archivos vinculados a AssetDatabase, pero no coincide "
                    "con el hash de una instalación registrada. No se retirará por cuarentena "
                    "porque eso dejaría desactualizados sus manifiestos. Usa la pestaña Productos "
                    "o localiza el ZIP exacto de origen.\n\n"
                    + "\n".join(
                        f"{rel} ← {', '.join(managed_owners[rel.casefold()])}"
                        for rel in managed[:8]
                    ),
                    "warn",
                )
                return

            zip_set = {row[0].casefold() for row in product["rows"]}
            legacy_same = {
                name for name, data in products.items()
                if data["archivos"]
                and {rel.casefold() for rel in data["archivos"]} <= zip_set
            }
            safe, shared = dm.split_shared(present, products, legacy_same)
            shared_total += len(shared)
            if safe:
                legacy_targets.append((product["name"], safe))

        registered_ids = list(dict.fromkeys(registered_ids))
        if not registered_ids and not legacy_targets:
            self.info(
                "Nada que quitar",
                "No hay archivos que puedan retirarse de forma segura desde estos ZIP.",
            )
            return
        legacy_count = sum(len(files) for _name, files in legacy_targets)
        message = (
            f"Se eliminarán directamente {len(registered_ids)} producto(s) gestionado(s) "
            "mediante AssetDatabase y "
            f"{legacy_count} archivo(s) sin registro central."
        )
        message += (
            "\n\nEsta acción no utiliza cuarentena. Para conservar archivos recuperables, "
            "desinstala el producto desde la pestaña Productos."
        )
        if shared_total:
            message += f"\n{shared_total} archivos históricos compartidos se respetarán."
        message += "\nLos assets gestionados se revertirán usando sus manifiestos y respaldos."
        if not self.confirm("Quitar de la librería", message, "Continuar", "warn"):
            return
        if not self.daz_ok():
            return

        def work():
            managed_results, deleted_legacy, errors = [], [], []
            for installation_id in registered_ids:
                managed_results.append((
                    installation_id,
                    dm.rollback_installation(
                        self.lib, installation_id, remove_product_record=True
                    ),
                ))
            for name, files in legacy_targets:
                deleted, failed = dm.delete_files(self.lib, files)
                dm.forget(deleted)
                deleted_legacy.extend(deleted)
                errors.extend(failed)
            refresh = _refresh_daz_content_library(self.lib)
            return managed_results, deleted_legacy, errors, refresh

        def done(result):
            managed_results, deleted_legacy, errors, refresh = result
            conflicts = [
                conflict
                for _installation_id, rollback in managed_results
                for conflict in rollback["conflictos"]
            ]
            deleted_managed = sum(
                len(rollback["eliminados"])
                for _installation_id, rollback in managed_results
            )
            restored = sum(
                len(rollback["restaurados"])
                for _installation_id, rollback in managed_results
            )
            shared_preserved = sum(
                len(rollback["compartidos"])
                for _installation_id, rollback in managed_results
            )
            refresh_note = _content_library_refresh_note(refresh)
            total_deleted = deleted_managed + len(deleted_legacy)
            lines = [
                f"Eliminación directa completada: {total_deleted} archivo(s) retirado(s).",
                f"Archivos originales restaurados: {restored}.",
            ]
            if shared_total or shared_preserved:
                lines.append(
                    f"Archivos compartidos respetados: {shared_total + shared_preserved}."
                )
            if conflicts:
                lines.extend(["", "Conflictos; los archivos se conservaron:"])
                lines.extend(conflicts[:8])
                if len(conflicts) > 8:
                    lines.append(f"… y {len(conflicts) - 8} conflictos más.")
            if errors:
                lines.extend(["", f"Archivos que no se pudieron eliminar: {len(errors)}."])
                lines.extend(f"{rel}: {error}" for rel, error in errors[:8])
            if refresh_note:
                lines.extend(["", refresh_note])

            complete = not conflicts and not errors
            if complete:
                # El ZIP ya cumplió su función de origen: vaciar la lista evita
                # dejar una vista previa obsoleta y permite volver a elegirlo luego.
                self.on_zip_clear()
            self.refresh_products()
            self.info(
                "Eliminación directa",
                "\n".join(lines),
                "warn" if conflicts or errors else "info",
            )

        self.run_bg(work, done, "Desinstalando y restaurando registros...")

    # -------------------------------------------------------- detección manual
    def on_base(self) -> None:
        if dm.BASELINE.exists() and not self.confirm(
            "Actualizar base",
            "Todo lo que hay ahora en la librería (incluido lo que no hayas revisado) "
            "pasará a ser lo que quieres conservar.",
            "Actualizar",
            "warn",
        ):
            return

        def work():
            snapshot = dm.scan(self.lib)
            dm.save_baseline(snapshot)
            return len(snapshot)

        def done(count):
            self.pending = {}
            self._clear(self.new_tree)
            self.new_info.setText(
                f"Base guardada con {count} archivos. Ya puedes instalar un asset a mano."
            )
            self.refresh_buttons()

        self.run_bg(work, done, "Escaneando la librería...")

    def on_detect(self) -> None:
        def work():
            baseline = dm.load_baseline()
            if baseline is None:
                return None
            current = dm.scan(self.lib)
            registered = dm.registered_asset_path_owners()
            new = _new_unregistered_paths(current, baseline, registered)
            changed = _changed_unregistered_paths(current, baseline, registered)
            gone = [key for key in baseline if key not in current]
            sizes = {rel: current[rel.lower()][1] for rel in new}
            return {
                "base": baseline,
                "cur": current,
                "new": new,
                "changed": changed,
                "gone": gone,
                "sizes": sizes,
            }

        def done(result):
            if result is None:
                self.info("Falta la base", "Primero pulsa «1. Crear / actualizar base».")
                return
            self.pending = result
            self.refresh_buttons()
            self._clear(self.new_tree)
            extra = ""
            if result["changed"]:
                extra += (
                    f"  {len(result['changed'])} archivos existentes fueron sobrescritos (no se tocarán)."
                )
            if result["gone"]:
                extra += f"  {len(result['gone'])} archivos de la base ya no existen."
            if not result["new"]:
                self.pending = {}
                self.refresh_buttons()
                self.new_info.setText("No hay archivos nuevos respecto a la base." + extra)
                return
            total = sum(result["sizes"].values())
            self.new_info.setText(
                f"{len(result['new'])} archivos nuevos ({dm.human(total)})." + extra
            )
            name = guess_name(result["new"], self.lib) or "Instalación detectada"
            rows = [(rel, result["sizes"][rel], "new") for rel in result["new"]]
            self.fill_tree(
                self.new_tree,
                [{
                    "key": "detectada",
                    "name": name,
                    "rows": rows,
                    "summary": "pendiente de decidir",
                    "meta": {"nombre": name, "estado": "pendiente de decidir"},
                }],
                select_first=True,
            )

        self.run_bg(work, done, "Comparando con la base...")

    def _suggest_name(self) -> str:
        return guess_name(self.pending["new"], self.lib) or f"instalacion_{dm.stamp()}"

    def on_keep(self) -> None:
        pending = self.pending
        if not pending.get("new"):
            return
        name = self.ask_text(
            "Conservar como producto",
            f"Nombre para identificar estos {len(pending['new'])} archivos:",
            self._suggest_name(),
        )
        if name is None:
            return
        name = name.strip() or self._suggest_name()

        def work():
            commercial_name = guess_name(pending["new"], self.lib)
            saved = dm.register_manual_asset(
                self.lib,
                name,
                pending["new"],
                "instalación detectada",
                extra={"nombre_comercial": commercial_name or name},
            )
            new_baseline = {key: value for key, value in pending["base"].items() if key in pending["cur"]}
            for rel in pending["new"] + pending["changed"]:
                new_baseline[rel.lower()] = pending["cur"][rel.lower()]
            dm.save_baseline(new_baseline)
            return saved

        def done(saved):
            self.pending = {}
            self._clear(self.new_tree)
            saved_data = dm.load_products().get(saved, {})
            label = self._product_label(saved, saved_data)
            self.new_info.setText(f"Producto «{label}» conservado y añadido a la base.")
            self.refresh_buttons()
            self.refresh_products()

        self.run_bg(work, done, "Guardando...")

    def on_discard(self) -> None:
        pending = self.pending
        if not pending.get("new"):
            return
        name = self.ask_text(
            "Mandar a cuarentena",
            f"Se moverán {len(pending['new'])} archivos a cuarentena (podrás restaurarlos). "
            "Nombre de la carpeta:",
            self._suggest_name(),
        )
        if name is None:
            return
        name = name.strip() or self._suggest_name()

        def work():
            _dest, moved, errors = dm.quarantine(self.lib, pending["new"], name)
            dm.forget(moved)
            return moved, errors

        def done(result):
            moved, errors = result
            self.pending = {}
            self._clear(self.new_tree)
            self.new_info.setText(f"{len(moved)} archivos movidos a cuarentena.")
            self.refresh_buttons()
            self._report_move(moved, errors)
            self.refresh_quarantine()

        self.run_bg(work, done, "Moviendo archivos...")

    # -------------------------------------------------------------- productos
    def _reload_customization(self) -> None:
        if self.busy or self.lib is None:
            return
        self.refresh_products(rescan_customization=True)

    def _preview_customization_in_daz(
        self,
        file_path: Path,
        is_morph: bool,
        modifier_names: list[str],
        desired_value: float | None = None,
    ) -> bool:
        if not file_path.is_file():
            self.info("Probar en DAZ", "El archivo seleccionado ya no existe en disco.", "warn")
            return False
        script = _build_daz_preview_script(
            file_path,
            is_morph=is_morph,
            modifier_names=modifier_names,
            desired_value=desired_value,
        )
        status, message = _send_daz_script_to_running_instance(
            script, "DazManager_PreviewAsset"
        )
        if status == "closed":
            self.info(
                "DAZ Studio no está abierto",
                "Abre DAZ Studio con tu figura en escena para probar "
                + ("este morph (0 % ↔ 100 %)." if is_morph else "esta pose o preset."),
            )
            return False
        if status == "error":
            self.info("No se pudo probar en DAZ Studio", message, "warn")
            return False
        if is_morph:
            state_label = "Aplicado (100 %)" if (desired_value is None or desired_value > 0.0) else "Quitado (0 %)"
            self.status_label.setText(f"Enviado a DAZ Studio: {file_path.name} — {state_label}")
        else:
            self.status_label.setText(f"Aplicado en DAZ Studio: {file_path.name}")
        return True

    def _quarantine_customization_files(
        self, product_key: str, product_name: str, rels: list[str]
    ) -> None:
        if self.busy or self.lib is None or not rels:
            return

        def work():
            dest, moved, errors = dm.quarantine_product_files(
                self.lib, product_key, rels, label=f"{product_name}_personalizar"
            )
            refresh = _refresh_daz_content_library(self.lib, moved) if moved else ("closed", "")
            restore_count = _personalizar_restore_count()
            return dest, moved, errors, refresh, restore_count

        def done(result):
            _dest, moved, errors, refresh, restore_count = result
            if moved:
                self.customization_tab.clear_daz_applied_states(moved)
            notes = [
                f"Producto actualizado: {product_name}.",
                "AssetDatabase, Productos y BASE se sincronizaron automáticamente.",
                "Puedes deshacerlo al instante desde el botón «Restaurar…» en esta misma pestaña.",
            ]
            refresh_note = _content_library_refresh_note(refresh)
            if refresh_note:
                notes.append(refresh_note)
            self._report_move(moved, errors, notes=notes)
            self.customization_tab.set_restore_count(restore_count)
            self.refresh_products(rescan_customization=True)

        self.run_bg(work, done, f"Enviando {len(rels)} archivo(s) a cuarentena...")

    def _open_personalizar_restore(self) -> None:
        if self.busy or self.lib is None:
            return
        entries = dm.list_personalizar_quarantines()
        self.customization_tab.set_restore_count(_personalizar_restore_count(entries))
        if not entries:
            self.info(
                "Restaurar",
                "No hay archivos enviados a cuarentena desde Personalizar.",
            )
            return
        dialog = PersonalizarRestoreDialog(entries, library=self.lib, parent=self)
        if (
            dialog.exec() != QDialog.DialogCode.Accepted
            or not dialog.selected_batches
        ):
            return
        batches = list(dialog.selected_batches)
        product_name = dialog.selected_product_name or (
            str(dialog.selected_entry.get("product_name") or "")
            if dialog.selected_entry
            else "Producto"
        )

        def work():
            restored: list[str] = []
            skipped: list[str] = []
            errors: list[tuple[str, str]] = []
            for folder, rels in batches:
                r_part, s_part, e_part = dm.restore_quarantine(
                    self.lib, folder, only_rels=rels
                )
                restored.extend(r_part)
                skipped.extend(s_part)
                errors.extend(e_part)
            refresh = _refresh_daz_content_library(self.lib, restored) if restored else ("closed", "")
            restore_count = _personalizar_restore_count()
            return restored, skipped, errors, refresh, restore_count

        def done(result):
            restored, skipped, errors, refresh, restore_count = result
            message = f"Se restauraron {len(restored)} archivos de «{product_name}»."
            if skipped:
                message += f"\n{len(skipped)} ya existían en la librería y se dejaron en cuarentena."
            if errors:
                message += f"\n{len(errors)} no se pudieron restaurar (¿en uso?)."
            message += (
                "\n\nLos archivos se volvieron a vincular automáticamente al producto "
                "en AssetDatabase, Productos y BASE."
            )
            refresh_note = _content_library_refresh_note(refresh)
            if refresh_note:
                message += f"\n{refresh_note}"
            self.info("Restaurado", message, "warn" if errors else "info")
            self.customization_tab.set_restore_count(restore_count)
            self.refresh_products(rescan_customization=True)

        self.run_bg(work, done, f"Restaurando archivos de «{product_name}»...")

    def refresh_products(self, rescan_customization: bool = False) -> None:
        if self.busy:
            self._products_refresh_pending = True
            self._products_rescan_pending = (
                self._products_rescan_pending or rescan_customization
            )
            return
        self._products_refresh_pending = False
        rescan_customization = (
            rescan_customization or self._products_rescan_pending_after
        )
        self._products_rescan_pending_after = False
        selected = self.root_of(self.prod_tree)

        def work():
            output = []
            for name, data in sorted(dm.load_products().items()):
                rows, missing, total = [], 0, 0
                for rel in data["archivos"]:
                    target = dm.target(self.lib, rel)
                    try:
                        size = os.stat(dm.lp(target)).st_size if target else 0
                        state = "present" if target and dm.isfile(target) else "missing"
                    except OSError:
                        size, state = 0, "missing"
                    missing += state == "missing"
                    total += size
                    rows.append((rel, size, state))

                date_text, state_text = data.get("fecha", ""), data.get("estado")
                tag = "product"
                if state_text == "prueba":
                    days = dm.days_since(date_text)
                    summary = f"en prueba · {date_text[:10]}" + (f" ({days} d)" if days else "")
                    tag = "prueba"
                elif state_text == "conservado":
                    summary = f"conservado · {date_text[:10]}"
                else:
                    summary = date_text
                if missing:
                    summary += f" · {missing} faltan"

                texture_data = data.get("texturas")
                texture_note = (
                    f"Texturas reducidas a máx. {texture_data['max']} px: "
                    f"{texture_data['reducidas']} archivos, ahorro {dm.human(texture_data['ahorro'])}"
                    if texture_data else ""
                )
                product_id = data.get("producto_id")
                if product_id and data.get("parte") and data["parte"] > 1:
                    product_id = f"{product_id} (parte {data['parte']})"
                display_name = self._product_label(name, data)
                meta = {
                    "nombre": display_name,
                    "zip": data.get("zip_nombre"),
                    "producto": product_id,
                    "preview_identity": (
                        data.get("asset_record_id")
                        or data.get("instalacion_id")
                        or f"legacy:{name}"
                    ),
                    "fecha": date_text,
                    "estado": {"prueba": "en prueba", "conservado": "conservado"}.get(state_text),
                    "tam": total,
                    "tex": texture_note,
                }
                output.append({
                    "key": name,
                    "name": display_name,
                    "rows": rows,
                    "summary": summary,
                    "tag": tag,
                    "meta": meta,
                    "_status_priority": {"prueba": 0, "conservado": 1}.get(state_text, 2),
                })
            output.sort(
                key=lambda product: (
                    product["_status_priority"],
                    product["name"].casefold(),
                    str(product["key"]).casefold(),
                )
            )
            for product in output:
                product.pop("_status_priority", None)
            return output

        def done(products):
            self.fill_tree(self.prod_tree, products)
            active = self.tabs.currentWidget() is self.customization_tab
            self.customization_tab.set_restore_count(_personalizar_restore_count())
            self.customization_tab.set_products(
                products, auto_scan=active, force_scan=rescan_customization
            )
            if active:
                self.customization_tab.ensure_loaded()
            if selected:
                self._select_tree_root(self.prod_tree, selected)

        self.run_bg(work, done, "Leyendo productos...")

    @staticmethod
    def _select_tree_root(tree: QTreeWidget, key: str) -> None:
        for index in range(tree.topLevelItemCount()):
            item = tree.topLevelItem(index)
            if item.data(0, Qt.ItemDataRole.UserRole) == key:
                tree.setCurrentItem(item)
                return

    def on_prod_keep(self) -> None:
        name = self.root_of(self.prod_tree)
        data = dm.load_products().get(name) if name else None
        if data is None:
            self.info("Productos", "Elige un producto de la lista.")
            return
        label = self._product_label(name, data)
        if data.get("estado") == "conservado":
            self.info("Productos", f"«{label}» ya está conservado.")
            return

        def work():
            return dm.accept_product(self.lib, name)

        def done(_result):
            self.refresh_products()
            self.info(
                "Producto conservado",
                f"«{label}» quedó conservado. La BASE se actualizó con sus archivos "
                "en este momento, no durante la instalación de prueba.",
            )

        self.run_bg(work, done, "Conservando producto y actualizando BASE...")

    def on_prod_remove(self) -> None:
        # Ignora una segunda activación mientras la primera desinstalación sigue activa.
        if self.busy:
            return
        name = self.root_of(self.prod_tree)
        if name is None:
            self.info("Productos", "Elige un producto de la lista.")
            return
        products = dm.load_products()
        if name not in products:
            self.refresh_products()
            return

        product_data = products[name]
        label = self._product_label(name, product_data)
        installation_id = product_data.get("instalacion_id")
        if installation_id:
            owned_count = len(product_data.get("archivos", []))
            removal_policy = (
                "• Los archivos nuevos e intactos se moverán a cuarentena para poder restaurarlos.\n"
                "• Los archivos reemplazados recuperarán su respaldo verificado."
            )
            message = (
                f"Se desinstalará «{label}» mediante su registro de instalación.\n\n"
                f"Se revisarán {owned_count} archivos:\n"
                f"{removal_policy}\n"
                "• Los archivos modificados externamente se conservarán y se informará del conflicto.\n"
                "• Los archivos compartidos con otros productos se respetarán."
            )
            if not self.confirm("Desinstalar y restaurar", message, "Desinstalar", "warn"):
                return
            if not self.daz_ok():
                return

            def work():
                rollback = dm.rollback_installation(
                    self.lib,
                    installation_id,
                    remove_product_record=True,
                    quarantine_new_files=True,
                )
                refresh = _refresh_daz_content_library(self.lib)
                return rollback, refresh

            def done(work_result):
                result, refresh = work_result
                refresh_note = _content_library_refresh_note(refresh)
                if result["conflictos"]:
                    details = "\n".join(result["conflictos"][:8])
                    if len(result["conflictos"]) > 8:
                        details += f"\n… y {len(result['conflictos']) - 8} conflictos más."
                    summary = (
                        "Algunos archivos habían cambiado desde la instalación y se conservaron "
                        "para evitar borrar modificaciones externas.\n\n"
                        + details
                        + "\n\nEl registro del producto se mantiene para que puedas revisar "
                        "la operación."
                    )
                    quarantined_files = result.get("cuarentena", [])
                    if quarantined_files:
                        summary += (
                            f"\n\nArchivos nuevos ya enviados a cuarentena: "
                            f"{len(quarantined_files)}."
                        )
                    if refresh_note:
                        summary += "\n\n" + refresh_note
                    self.info("Reversión incompleta", summary, "warn")
                else:
                    message = (
                        f"«{label}» se desinstaló. "
                        f"Restaurados: {len(result['restaurados'])}; "
                    )
                    message += (
                        f"archivos nuevos enviados a cuarentena: "
                        f"{len(result.get('cuarentena', []))}."
                    )
                    if result["compartidos"]:
                        message += (
                            f" Se conservaron {len(result['compartidos'])} archivos "
                            "compartidos con otros productos."
                        )
                    if refresh_note:
                        message += "\n\n" + refresh_note
                    self.info("Desinstalación completada", message)
                self.refresh_products()

            self.run_bg(work, done, "Desinstalando y restaurando el estado anterior...")
            return

        safe, shared = dm.split_shared(products[name]["archivos"], products, {name})
        existing = [rel for rel in safe if dm.exists_rel(self.lib, rel)]
        if not existing:
            self.info("Productos", "No quedan archivos de este producto en la librería.")
            return

        existing_set = set(existing)
        notes, detail = [], []
        message = f"Se moverán {len(existing)} archivos de «{label}» a cuarentena."
        gone = [rel for rel in safe if rel not in existing_set]
        if gone:
            notes.append(f"{len(gone)} archivos del producto ya no estaban en la librería.")
            detail.extend(f"YA NO ESTABA  {rel}" for rel in gone)
        if shared:
            owners = sorted({owner for values in shared.values() for owner in values})
            message += f"\n{len(shared)} archivos también son de otros productos y se respetan."
            notes.append(
                f"{len(shared)} archivos se respetaron porque también son de: {', '.join(owners)}."
            )
            detail.extend(
                f"RESPETADO (de {', '.join(owners_list)})  {rel}"
                for rel, owners_list in shared.items()
            )
        views = dm.daz_view(existing)
        if views:
            message += "\n\nEn Daz Studio:\n" + "\n".join(
                "  " + dm.daz_path(self.lib.name, view["ruta"]) for view in views[:4]
            )
        if not self.confirm("Desinstalar", message, "Desinstalar", "warn"):
            return
        if not self.daz_ok():
            return

        def work():
            _dest, moved, errors = dm.quarantine(self.lib, existing, label)
            dm.forget(moved)
            refresh = _refresh_daz_content_library(self.lib)
            return moved, errors, refresh

        def done(result):
            moved, errors, refresh = result
            refresh_note = _content_library_refresh_note(refresh)
            if refresh_note:
                notes.append(refresh_note)
            self._report_move(moved, errors, notes, detail)
            self.refresh_products()

        self.run_bg(work, done, "Moviendo archivos...")

    def on_prod_where(self) -> None:
        name = self.root_of(self.prod_tree)
        rels = self.prod_tree._rels.get(name) if name else None
        if not rels:
            self.info("Productos", "Elige un producto de la lista.")
            return
        data = dm.load_products().get(name, {})
        label = self._product_label(name, data)
        LocationsDialog(self, [(label, rels, None)], f"Dónde está: {label}").exec()

    def on_prod_reduce(self) -> None:
        name = self.root_of(self.prod_tree)
        rels = self.prod_tree._rels.get(name) if name else None
        if not rels:
            self.info("Productos", "Elige un producto de la lista.")
            return
        label = self._product_label(name, dm.load_products().get(name, {}))
        limit = self.choose(
            "Reducir texturas",
            f"Tamaño máximo para las texturas de «{label}».\n"
            "Se comprimen en su sitio, sin respaldo (puedes volver a sacarlas del ZIP original).",
            [("2048 px", 2048), ("1024 px", 1024), ("Cancelar", None)],
            "ask",
            0,
        )
        if limit is None:
            return

        def done(result):
            big = result["grandes"]
            if not big:
                self.info(
                    "Reducir texturas",
                    f"Ninguna textura de este producto supera {limit} px ({result['total']} revisadas).",
                )
                return
            old = sum(item["tam"] for item in big)
            new = sum(item["nuevo"] for item in big)
            if self.confirm(
                "Reducir texturas",
                f"{len(big)} de {result['total']} texturas superan {limit} px.\n"
                f"{dm.human(old)} → ~{dm.human(new)} (ahorro ~{dm.human(old - new)}).\n\n"
                "Sin respaldo. ¿Continuar?",
                "Reducir",
                "warn",
            ) and self.daz_ok():
                self._tex_compress([item["rel"] for item in big], limit)

        self.run_bg(
            lambda: dm.scan_textures(self.lib, limit, only=rels),
            done,
            "Revisando texturas...",
        )

    def on_prod_restore(self) -> None:
        name = self.root_of(self.prod_tree)
        data = dm.load_products().get(name) if name else None
        if data is None:
            self.info("Productos", "Elige un producto de la lista.")
            return
        label = self._product_label(name, data)
        if not data.get("zip"):
            self.info(
                "Restaurar texturas",
                "Este producto no viene de un ZIP instalado con esta herramienta: no hay de dónde restaurar.",
                "warn",
            )
            return
        if not data.get("texturas"):
            self.info("Restaurar texturas", "No hay texturas reducidas registradas para este producto.")
            return
        if not os.path.isfile(data["zip"]):
            self.info("Restaurar texturas", f"No puedo restaurar: el ZIP original ya no está en:\n{data['zip']}", "warn")
            return
        if not self.confirm(
            "Restaurar texturas",
            f"Se volverán a extraer del ZIP las texturas originales de «{label}».\n"
            "Ocuparán más espacio otra vez.",
            "Restaurar",
        ):
            return
        if not self.daz_ok():
            return

        def done(result):
            if result is None:
                self.info("Restaurar texturas", "No se encontró el ZIP original.", "warn")
                return
            count, errors = result
            message = f"Se restauraron {count} texturas a su tamaño original."
            if errors:
                message += f"\n{len(errors)} no se pudieron restaurar (¿en uso?). Ejemplo: {errors[0][0]}"
            self.info("Restaurar texturas", message, "warn" if errors else "info")
            self.refresh_products()

        self.run_bg(lambda: dm.restore_textures(self.lib, data), done, "Restaurando texturas...")

    # --------------------------------------------------------------- texturas
    def _tex_compress(
        self,
        rels: list[str],
        limit: int,
        after: Optional[Callable[[Any], None]] = None,
    ) -> None:
        self.cancel_ev = threading.Event()
        event = self.cancel_ev

        def done(result):
            lines = [
                f"Se redujeron {result['hechas']} texturas · ahorro {dm.human(result['ahorro'])}."
            ]
            if result["cancelado"]:
                lines.append("Cancelaste a mitad: lo ya reducido se queda así; el resto sigue igual.")
            if result["errores"]:
                lines.append(
                    f"{len(result['errores'])} no se pudieron reducir (¿en uso?). "
                    f"Ejemplo: {result['errores'][0][0]}"
                )
            self.info("Texturas", "\n".join(lines), "warn" if result["errores"] else "info")
            if after:
                after(result)
            self.refresh_products()

        self.run_bg(
            lambda: dm.compress_textures(self.lib, rels, limit, cancel=event),
            done,
            "Reduciendo texturas...",
        )
        self.cancel_button.setVisible(True)

    def _tex_limit_changed(self, value: int) -> None:
        self._save_cfg(tex_scan=value)
        self.tex_found = None
        self._clear(self.tex_tree)
        self.tex_info.clear()
        self.refresh_buttons()

    def on_tex_scan(self) -> None:
        limit = self.scan_group.checkedId()

        def done(result):
            big = result["grandes"]
            self.tex_found = dict(result, limit=limit)
            self.refresh_buttons()
            if not big:
                self._clear(self.tex_tree)
                self.tex_info.setText(
                    f"Ninguna de las {result['total']} texturas supera {limit} px. No hay nada que reducir."
                )
                return
            groups: dict[tuple[int, str], list[dict[str, Any]]] = {}
            for item in big:
                maximum = max(item["w"], item["h"])
                key = (
                    (0, "Más de 4096 px (8K o más)")
                    if maximum > 4096
                    else (1, "De 2049 a 4096 px (4K)")
                    if maximum > 2048
                    else (2, "De 1025 a 2048 px (2K)")
                )
                groups.setdefault(key, []).append(item)
            products = []
            for key in sorted(groups):
                items = groups[key]
                old = sum(item["tam"] for item in items)
                new = sum(item["nuevo"] for item in items)
                rows = [
                    (
                        item["rel"],
                        item["tam"],
                        "reducir",
                        f"{item['w']}×{item['h']} → ~{dm.human(item['nuevo'])}",
                    )
                    for item in items
                ]
                products.append({
                    "key": key[1],
                    "name": key[1],
                    "rows": rows,
                    "summary": f"ahorro ~{dm.human(old - new)}",
                })
            self.fill_tree(self.tex_tree, products)
            old = sum(item["tam"] for item in big)
            new = sum(item["nuevo"] for item in big)
            self.tex_info.setText(
                f"{len(big)} de {result['total']} texturas superan {limit} px · "
                f"{dm.human(old)} → ~{dm.human(new)} (ahorro ~{dm.human(old - new)})"
            )

        self.run_bg(lambda: dm.scan_textures(self.lib, limit), done, "Escaneando texturas...")

    def on_tex_reduce(self) -> None:
        found = self.tex_found
        if not found or not found["grandes"]:
            return
        big, limit = found["grandes"], found["limit"]
        old = sum(item["tam"] for item in big)
        new = sum(item["nuevo"] for item in big)
        if not self.confirm(
            "Reducir texturas",
            f"Se comprimirán {len(big)} texturas a máx. {limit} px EN SU SITIO, sin respaldo.\n"
            f"{dm.human(old)} → ~{dm.human(new)}.\n\n"
            "Si lo necesitas, «Restaurar texturas» las vuelve a sacar del ZIP.",
            "Reducir",
            "warn",
        ):
            return
        if not self.daz_ok():
            return

        def after(_result):
            self.tex_found = None
            self._clear(self.tex_tree)
            self.tex_info.setText("Hecho. Vuelve a escanear para comprobar el resultado.")
            self.refresh_buttons()

        self._tex_compress([item["rel"] for item in big], limit, after)

    # --------------------------------------------------- verificar, buscar, limpiar
    def on_prod_verify(self) -> None:
        name = self.root_of(self.prod_tree)
        products = dm.load_products()
        if name is None or name not in products:
            self.info("Productos", "Elige un producto de la lista.")
            return

        label = self._product_label(name, products[name])

        def work():
            return label, products[name], dm.leftovers(
                self.lib, products[name]["archivos"], products, {name}
            )

        def done(result):
            product_name, data, leftover = result
            remaining, shared = leftover["quedan"], leftover["compartidos"]
            lines = [f"«{product_name}»: {len(data['archivos'])} archivos registrados."]
            if remaining:
                lines.append(f"{len(remaining)} siguen en tu librería (se quitan con «Desinstalar»).")
            if shared:
                lines.append(f"{len(shared)} son compartidos con otros productos y se respetan.")
            if not remaining and not shared:
                lines.append("Ya no queda ninguno en tu librería.")
            lines.append(
                "\nSi el asset sigue apareciendo en Daz Studio, usa «Buscar archivos…» con su nombre. "
                "Si solo ves el icono, puede ser la base Smart Content de Daz (Content DB Editor)."
            )
            try:
                report = dm.LIBRARY_DATA_DIR / "ultimo_informe.txt"
                report.write_text(
                    "\n".join(
                        [f"Verificación de {product_name}"]
                        + [f"QUEDA  {rel}" for rel in remaining]
                        + [f"COMPARTIDO  {rel}  <- {', '.join(owners)}" for rel, owners in shared.items()]
                    ),
                    encoding="utf-8",
                )
            except OSError:
                pass
            self.info("Verificar restos", "\n".join(lines), "warn" if remaining else "info")

        self.run_bg(work, done, "Verificando producto...")

    def on_search(self) -> None:
        keyword = self.ask_text(
            "Buscar archivos en la librería",
            "Escribe parte del nombre del asset (o su número de producto). "
            "Se buscarán rutas que contengan ese texto:",
            "",
        )
        if keyword is None:
            return
        keyword = keyword.strip()
        if len(keyword) < 3:
            self.info("Buscar", "Escribe al menos 3 letras.")
            return

        def work():
            rows = []
            for rel in dm.search_files(self.lib, keyword):
                try:
                    size = os.stat(dm.lp(self.lib / rel)).st_size
                except OSError:
                    size = 0
                rows.append((rel, size, "present"))
            return rows

        def done(rows):
            if not rows:
                self.info("Buscar", f"No hay archivos con «{keyword}» en su ruta.")
            else:
                dialog = SearchResultsDialog(self, keyword, rows)
                dialog.exec()

        self.run_bg(work, done, "Buscando archivos...")

    def on_clean_empty(self) -> None:
        def work():
            return dm.pending_empty_dirs(self.lib)

        def done(directories):
            if not directories:
                self.info(
                    "Carpetas vacías",
                    "No hay carpetas pendientes.\n\nAl desinstalar, las carpetas que quedan vacías "
                    "ya se borran solas. Aquí solo aparecen las que no se pudieron borrar en su "
                    "momento (archivos en uso) y ya están vacías. Las carpetas vacías que existían "
                    "antes nunca se tocan.",
                )
                return
            examples = "\n".join(
                "  " + os.path.relpath(path, self.lib).replace("\\", "/")
                for path in directories[:10]
            )
            more = f"\n  … y {len(directories) - 10} más" if len(directories) > 10 else ""
            if self.confirm(
                "Carpetas vacías",
                f"{len(directories)} carpetas que esta herramienta dejó pendientes ya están vacías:\n\n"
                f"{examples}{more}",
                "Borrarlas",
                "warn",
            ):
                count = dm.remove_pending_dirs(self.lib, directories)
                self.info("Listo", f"Se borraron {count} carpetas vacías.")

        self.run_bg(work, done, "Buscando carpetas vacías...")

    # --------------------------------------------------------------- cuarentena
    def refresh_quarantine(self) -> None:
        quarantine_days = self._library_pref_int("dias_cuarentena", 30)

        def work():
            output, total_size = [], 0
            folders = sorted(
                (path for path in dm.QUARANTINE.iterdir() if path.is_dir()),
                reverse=True,
            )
            for folder in folders:
                rows, size_sum = [], 0
                top = dm.lp(folder)
                for root, _directories, files in os.walk(top):
                    for filename in files:
                        full = os.path.join(root, filename)
                        try:
                            size = os.stat(full).st_size
                        except OSError:
                            size = 0
                        size_sum += size
                        rows.append((
                            os.path.relpath(full, top).replace("\\", "/"),
                            size,
                            "present",
                        ))
                days = dm.quarantine_age(folder)
                when = "hoy" if days == 0 else "hace 1 día" if days == 1 else f"hace {days} días"
                output.append({
                    "key": folder.name,
                    "name": folder.name,
                    "rows": rows,
                    "summary": when,
                    "dias": days,
                    "tag": "prueba" if days >= quarantine_days else "product",
                })
                total_size += size_sum
            return output, total_size

        def done(result):
            products, total = result
            self.fill_tree(self.q_tree, products)
            if not products:
                self.q_info.setText("La cuarentena está vacía.")
                return
            old_count = sum(1 for item in products if item["dias"] >= quarantine_days)
            message = f"{len(products)} carpetas · {dm.human(total)} en total"
            if old_count:
                message += f" · {old_count} con {quarantine_days} días o más (en amarillo)"
            self.q_info.setText(message)

        self.run_bg(work, done, "Leyendo cuarentena...")

    def on_q_purge(self) -> None:
        default_days = self._library_pref_int("dias_cuarentena", 30)
        text, accepted = QInputDialog.getText(
            self,
            "Vaciar cuarentena antigua",
            "Se eliminarán DEFINITIVAMENTE las carpetas con al menos estos días de antigüedad:",
            QLineEdit.EchoMode.Normal,
            str(default_days),
        )
        if not accepted:
            return
        try:
            days = int(text.strip())
            if days < 0:
                raise ValueError
        except ValueError:
            self.info("Vaciar antiguas", "Escribe un número de días (por ejemplo 30).", "warn")
            return

        def done(old):
            if not old:
                self.info("Vaciar antiguas", f"No hay carpetas con {days} días o más.")
                return
            total = sum(item["tam"] for item in old)
            if self.choose(
                "Vaciar antiguas",
                f"{len(old)} carpeta(s) con {days} días o más ({dm.human(total)}) "
                "se eliminarán para siempre. No se puede deshacer.",
                [("Eliminar", True), ("Cancelar", False)],
                "error",
                1,
            ) is True:
                self._purge_quarantine(days)

        self.run_bg(
            lambda: [item for item in dm.quarantine_info() if item["dias"] >= days],
            done,
            "Calculando...",
        )

    def _purge_quarantine(self, days: int) -> None:
        def done(result):
            count, freed = result
            self.info("Cuarentena", f"Se eliminaron {count} carpeta(s) y se liberaron {dm.human(freed)}.")
            self.refresh_quarantine()

        self.run_bg(lambda: dm.purge_quarantine(days), done, "Vaciando cuarentena...")

    def on_q_restore(self) -> None:
        key = self.root_of(self.q_tree)
        if key is None:
            self.info("Cuarentena", "Elige una carpeta de la lista.")
            return
        folder = dm.QUARANTINE / key
        had_personalizar_meta = (folder / dm.QUARANTINE_META_NAME).is_file()

        def work():
            restored, skipped, errors = dm.restore_quarantine(self.lib, folder)
            refresh = _refresh_daz_content_library(self.lib, restored) if restored else ("closed", "")
            return restored, skipped, errors, refresh

        def done(result):
            restored, skipped, errors, refresh = result
            message = f"Se restauraron {len(restored)} archivos."
            if skipped:
                message += f"\n{len(skipped)} ya existían en la librería y se dejaron en cuarentena."
            if errors:
                message += f"\n{len(errors)} no se pudieron restaurar (¿en uso?)."
            if had_personalizar_meta:
                message += (
                    "\n\nLos archivos restaurados se volvieron a vincular automáticamente "
                    "al producto en AssetDatabase, Productos y BASE."
                )
            else:
                message += "\n\nConsejo: usa «Detección manual» para volver a registrarlos como producto."
            refresh_note = _content_library_refresh_note(refresh)
            if refresh_note:
                message += f"\n{refresh_note}"
            self.info("Restaurado", message)
            self.customization_tab.set_restore_count(_personalizar_restore_count())
            self.refresh_quarantine()
            if had_personalizar_meta and restored:
                self.refresh_products(rescan_customization=True)

        self.run_bg(work, done, "Restaurando...")

    def on_q_delete(self) -> None:
        key = self.root_of(self.q_tree)
        if key is None:
            self.info("Cuarentena", "Elige una carpeta de la lista.")
            return
        if not self.confirm(
            "Eliminar definitivamente",
            f"Se borrará para siempre:\n{key}\n\nEsto NO se puede deshacer.",
            "Eliminar",
            "error",
        ):
            return
        folder = dm.QUARANTINE / key

        def work():
            shutil.rmtree(dm.lp(folder), ignore_errors=True)
            return _personalizar_restore_count()

        def done(restore_count):
            self.customization_tab.set_restore_count(restore_count)
            self.refresh_quarantine()

        self.run_bg(work, done, "Eliminando...")

    def closeEvent(self, event) -> None:
        if self.busy:
            QMessageBox.warning(
                self,
                "Tarea en curso",
                "Espera a que termine la operación antes de cerrar Yagih Daz Manager.",
            )
            event.ignore()
            return
        self.thread_pool.clear()
        if self._persist_library:
            try:
                config = dm.load_config()
                if config.get("remember_window_geometry", True):
                    encoded = bytes(self.saveGeometry().toBase64()).decode("ascii")
                    self._save_cfg(window_geometry=encoded)
            except (OSError, ValueError, TypeError):
                pass
        if self._settings_dialog is not None:
            self._settings_dialog._remove_outside_click_filter()
            self._settings_dialog.hide()
            self._settings_dialog = None
        self._cancel_product_preview()
        super().closeEvent(event)


def main(argv: Optional[list[str]] = None) -> int:
    args = list(sys.argv if argv is None else argv)
    app = QApplication(args)
    app.setApplicationName("Yagih Daz Manager")
    app.setOrganizationName("YagiSenpai")
    window = DazManagerWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
