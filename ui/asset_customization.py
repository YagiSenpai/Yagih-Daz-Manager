"""Explorador DSON por producto registrado (primera fase, solo lectura)."""
from __future__ import annotations

import html
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QSize, Qt, Signal
from PySide6.QtGui import QImageReader, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QHeaderView, QAbstractItemView,
    QGroupBox, QProgressBar, QSplitter, QTextBrowser, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from core.dson import DsonReadError, dson_summary, find_thumbnail, read_dson
from ui.widgets import InteractiveButton

_MAX_ITEMS = 20000
_DSON_SUFFIXES = {".duf", ".dsf"}


class _ScanSignals(QObject):
    finished = Signal(object, object)


class _ScanTask(QRunnable):
    """Lee exclusivamente las rutas incluidas en los registros de Productos."""

    def __init__(self, library: Path, products: list[dict[str, Any]]) -> None:
        super().__init__()
        self.library = library
        self.products = products
        self.signals = _ScanSignals()

    def run(self) -> None:
        try:
            groups: list[dict[str, Any]] = []
            total = 0
            for product in self.products:
                entries: list[tuple[str, int, str]] = []
                for relative in product.get("files", []):
                    normalized = str(relative).replace("\\", "/")
                    rel_path = PurePosixPath(normalized)
                    if (
                        rel_path.is_absolute() or not rel_path.parts
                        or ".." in rel_path.parts or ":" in rel_path.parts[0]
                    ):
                        continue
                    if Path(normalized).suffix.casefold() not in _DSON_SUFFIXES:
                        continue
                    path = self.library.joinpath(*rel_path.parts)
                    try:
                        if path.is_symlink() or not path.is_file():
                            continue
                        resolved = path.resolve(strict=True)
                        resolved.relative_to(self.library.resolve())
                        entries.append((str(resolved), resolved.stat().st_size, resolved.suffix.casefold()))
                    except (OSError, ValueError):
                        continue
                    total += 1
                    if total >= _MAX_ITEMS:
                        break
                if entries:
                    entries.sort(key=lambda item: item[0].casefold())
                    groups.append({"key": product["key"], "name": product["name"], "entries": entries})
                if total >= _MAX_ITEMS:
                    break
            self.signals.finished.emit(groups, None)
        except Exception as exc:
            self.signals.finished.emit(None, exc)


class AssetCustomizationWidget(QWidget):
    """Explora archivos DUF/DSF agrupados por los productos registrados."""

    def __init__(self, library: str | Path | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.library: Path | None = None
        self._products: list[dict[str, Any]] = []
        self._product_signature: tuple[Any, ...] = ()
        self._loaded_signature: tuple[Any, ...] | None = None
        self._scan_signature: tuple[Any, ...] | None = None
        self._products_initialized = False
        self._reload_callback: Callable[[], None] | None = None
        self._groups: list[dict[str, Any]] = []
        self._task: _ScanTask | None = None
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        heading = QLabel("Personalizar productos")
        heading.setObjectName("TitleLabel")
        layout.addWidget(heading)
        hint = QLabel(
            "El contenido se carga automáticamente a partir de los productos registrados en la pestaña Productos. "
            "Solo se muestran archivos DUF y DSF registrados en cada producto, conservando sus subcarpetas. "
            "Esta fase es de solo lectura."
        )
        hint.setObjectName("HintLabel")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        controls = QHBoxLayout()
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filtrar productos, archivos o rutas…")
        self.filter_edit.textChanged.connect(self._apply_filter)
        controls.addWidget(self.filter_edit, 1)
        self.scan_button = InteractiveButton("Recargar")
        self.scan_button.setObjectName("AccentButton")
        self.scan_button.setToolTip(
            "Vuelve a leer los productos registrados y recarga la lista de archivos DSON."
        )
        self.scan_button.clicked.connect(self._on_reload_clicked)
        controls.addWidget(self.scan_button)
        layout.addLayout(controls)

        self.status = QLabel("Los productos registrados se cargarán automáticamente.")
        self.status.setObjectName("InfoLabel")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setMaximumHeight(7)
        layout.addWidget(self.progress)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Producto / carpeta / archivo", "Tipo", "Tamaño"])
        self.tree.setUniformRowHeights(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setIconSize(QSize(48, 48))
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, self.tree.header().ResizeMode.ResizeToContents)
        self.tree.itemSelectionChanged.connect(self._show_selected)
        splitter.addWidget(self.tree)

        details = QWidget()
        detail_layout = QVBoxLayout(details)
        detail_layout.setContentsMargins(10, 8, 4, 8)
        self.preview = QLabel("Sin miniatura")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setFixedSize(176, 176)
        self.preview.setStyleSheet("background:#181825; border:1px solid #313244;")
        detail_layout.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        self.detail_text = QTextBrowser()
        self.detail_text.setOpenExternalLinks(False)
        detail_layout.addWidget(self.detail_text, 1)
        splitter.addWidget(details)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([560, 360])
        layout.addWidget(splitter, 1)

        # Espacio reservado para las operaciones de edición futuras. Permanecen
        # desactivadas hasta validar el grafo de dependencias; no ejecutan nada.
        future_box = QGroupBox("Operaciones de personalización · próximamente")
        future_layout = QVBoxLayout(future_box)
        future_layout.setContentsMargins(10, 8, 10, 8)
        future_layout.setSpacing(6)
        future_buttons_row = QHBoxLayout()
        future_buttons_row.setSpacing(8)
        self.future_buttons: list[InteractiveButton] = []
        for text in ("Renombrar…", "Mover…", "Categorías…", "Eliminar…"):
            button = InteractiveButton(text)
            button.setEnabled(False)
            button.setToolTip(
                "Próximamente: se habilitará cuando se validen las dependencias del asset."
            )
            future_buttons_row.addWidget(button)
            self.future_buttons.append(button)
        future_buttons_row.addStretch(1)
        future_layout.addLayout(future_buttons_row)
        future_note = QLabel(
            "Estas operaciones todavía no están disponibles. Esta vista sigue siendo de solo lectura."
        )
        future_note.setObjectName("HintLabel")
        future_note.setWordWrap(True)
        future_layout.addWidget(future_note)
        layout.addWidget(future_box)

        if library is not None:
            self.set_library(library)

    def set_reload_callback(self, callback: Callable[[], None] | None) -> None:
        """Permite a la ventana principal recargar los productos desde disco."""
        self._reload_callback = callback

    def set_library(self, library: str | Path | None) -> None:
        self.library = Path(library).expanduser() if library else None
        self._products = []
        self._product_signature = ()
        self._loaded_signature = None
        self._scan_signature = None
        self._products_initialized = False
        self._groups = []
        self.tree.clear()
        self.preview.setText("Sin miniatura")
        self.preview.setPixmap(QPixmap())
        self.detail_text.clear()
        self.scan_button.setEnabled(
            self.library is not None and self.library.is_dir() and self._task is None
        )
        self.status.setText(
            "Biblioteca cambiada. Los productos se cargarán automáticamente al abrir esta pestaña."
            if self.library is not None and self.library.is_dir()
            else "No hay una biblioteca válida seleccionada."
        )

    def set_products(
        self,
        products: list[dict[str, Any]],
        auto_scan: bool = False,
        force_scan: bool = False,
    ) -> None:
        """Recibe el mismo conjunto de productos ya ordenado que muestra Productos."""
        normalized: list[dict[str, Any]] = []
        for product in products:
            key = product.get("key")
            name = product.get("name")
            if not isinstance(key, str) or not isinstance(name, str):
                continue
            files = [
                row[0] for row in product.get("rows", [])
                if isinstance(row, (tuple, list)) and row and isinstance(row[0], str)
            ]
            normalized.append({"key": key, "name": name, "files": files})
        signature = tuple(
            (item["key"], item["name"], tuple(item["files"])) for item in normalized
        )
        changed = not self._products_initialized or signature != self._product_signature
        self._products_initialized = True
        if not changed and not force_scan:
            if auto_scan:
                self.ensure_loaded()
            return

        self._products = normalized
        self._product_signature = signature
        self._loaded_signature = None
        self._groups = []
        self.tree.clear()
        self.preview.setPixmap(QPixmap())
        self.preview.setText("Sin miniatura")
        self.detail_text.clear()
        self.scan_button.setEnabled(
            self.library is not None and self.library.is_dir() and self._task is None
        )
        if self._products:
            self.status.setText(
                f"{len(self._products)} productos registrados. Cargando archivos DUF/DSF…"
            )
        else:
            self.status.setText("No hay productos registrados para personalizar.")
        if auto_scan and self._products:
            self.ensure_loaded()

    def ensure_loaded(self) -> None:
        """Carga el árbol automáticamente si hay productos y aún no corresponde al estado actual."""
        if not self._products_initialized:
            return
        if self.library is None or not self.library.is_dir():
            self.scan_button.setEnabled(False)
            self.status.setText("No hay una biblioteca válida seleccionada.")
            return
        if not self._products:
            self.scan_button.setEnabled(self._task is None)
            self.status.setText("No hay productos registrados para personalizar.")
            return
        if self._task is not None:
            return
        if self._loaded_signature == self._product_signature:
            return
        self.scan()

    def _on_reload_clicked(self) -> None:
        if self._task is not None:
            return
        if self._reload_callback is not None:
            self._reload_callback()
        else:
            self.scan()

    def scan(self) -> None:
        if self.library is None or not self.library.is_dir():
            self.status.setText("Selecciona primero una biblioteca válida en Configuración.")
            self.scan_button.setEnabled(False)
            return
        if self._task is not None:
            return
        if not self._products:
            self.status.setText("No hay productos registrados en la pestaña Productos.")
            self.scan_button.setEnabled(True)
            return
        self.tree.clear()
        self.detail_text.clear()
        self.preview.setPixmap(QPixmap())
        self.preview.setText("Analizando productos…")
        self.status.setText("Leyendo únicamente archivos DUF y DSF registrados por producto…")
        self.progress.setRange(0, 0)
        self.scan_button.setEnabled(False)
        self._scan_signature = self._product_signature
        task = _ScanTask(self.library, list(self._products))
        self._task = task
        task.signals.finished.connect(self._scan_finished)
        self._pool.start(task)

    def _scan_finished(self, groups: Any, error: Any) -> None:
        self._task = None
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.scan_button.setEnabled(
            self.library is not None and self.library.is_dir()
        )
        if error is not None:
            self.status.setText(f"No se pudieron cargar los productos: {error}")
            self.preview.setText("Sin miniatura")
            return
        if self._scan_signature != self._product_signature:
            # Los productos cambiaron mientras se leía la lista: repetir con los datos actuales.
            self._loaded_signature = None
            if self._products:
                self.ensure_loaded()
            return
        self._loaded_signature = self._scan_signature
        self._groups = list(groups or [])
        self._populate()
        count = sum(len(group["entries"]) for group in self._groups)
        self.status.setText(
            f"{len(self._groups)} productos con contenido DSON · {count:,} archivos DUF/DSF registrados."
            + (" Se alcanzó el límite de 20.000 archivos." if count >= _MAX_ITEMS else "")
        )

    def _populate(self) -> None:
        self.tree.clear()
        library_root = self.library.resolve() if self.library is not None else None
        for group in self._groups:
            root = QTreeWidgetItem([group["name"], "PRODUCTO", str(len(group["entries"]))])
            root.setData(0, Qt.ItemDataRole.UserRole, ("product", group["key"]))
            root.setToolTip(0, group["name"])
            root.setExpanded(False)
            self.tree.addTopLevelItem(root)

            # Cada ruta registrada se inserta bajo sus directorios originales.
            # Solo se crean carpetas que contienen al menos un DUF/DSF del producto.
            folder_nodes: dict[tuple[str, ...], QTreeWidgetItem] = {}
            for path_text, size, extension in group["entries"]:
                path = Path(path_text)
                try:
                    if library_root is None:
                        continue
                    relative_parts = path.relative_to(library_root).parts
                except ValueError:
                    continue
                if not relative_parts:
                    continue

                parent = root
                folder_parts = relative_parts[:-1]
                for depth, folder_name in enumerate(folder_parts, start=1):
                    folder_key = tuple(folder_parts[:depth])
                    folder = folder_nodes.get(folder_key)
                    if folder is None:
                        relative_folder = "/".join(folder_key)
                        folder = QTreeWidgetItem([folder_name, "CARPETA", ""])
                        folder.setData(
                            0,
                            Qt.ItemDataRole.UserRole,
                            ("folder", relative_folder, group["key"], group["name"]),
                        )
                        folder.setToolTip(0, relative_folder)
                        folder.setExpanded(False)
                        parent.addChild(folder)
                        folder_nodes[folder_key] = folder
                    parent = folder

                item = QTreeWidgetItem([path.name, extension[1:].upper(), self._human_size(size)])
                item.setData(
                    0,
                    Qt.ItemDataRole.UserRole,
                    ("file", path_text, group["key"], group["name"]),
                )
                item.setToolTip(0, path_text)
                parent.addChild(item)

            def sort_branch(node: QTreeWidgetItem) -> None:
                children = [node.takeChild(0) for _ in range(node.childCount())]
                children.sort(
                    key=lambda child: (
                        0 if (child.data(0, Qt.ItemDataRole.UserRole) or ("",))[0] == "folder" else 1,
                        child.text(0).casefold(),
                    )
                )
                for child in children:
                    node.addChild(child)
                    sort_branch(child)

            sort_branch(root)
            root.setExpanded(False)

        self._apply_filter()
        if self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0))

    @staticmethod
    def _human_size(size: int) -> str:
        value = float(size)
        for unit in ("B", "KB", "MB", "GB"):
            if value < 1024 or unit == "GB":
                return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
            value /= 1024
        return f"{value:.1f} GB"

    def _apply_filter(self, *_args: Any) -> None:
        needle = self.filter_edit.text().strip().casefold()

        def update_visibility(item: QTreeWidgetItem, inherited_match: bool = False) -> bool:
            tooltip = item.toolTip(0).casefold()
            own_match = inherited_match or not needle or needle in item.text(0).casefold() or needle in tooltip
            descendant_match = False
            for child_index in range(item.childCount()):
                child = item.child(child_index)
                child_visible = update_visibility(child, own_match)
                descendant_match = child_visible or descendant_match

            visible = own_match or descendant_match
            item.setHidden(not visible)
            if needle and visible and item.childCount():
                # Abre solo las ramas necesarias para que el resultado filtrado sea visible.
                item.setExpanded(True)
            elif not needle:
                item.setExpanded(False)
            return visible

        for index in range(self.tree.topLevelItemCount()):
            update_visibility(self.tree.topLevelItem(index))

    def _show_selected(self) -> None:
        item = self.tree.currentItem()
        selected = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        self.preview.setPixmap(QPixmap())
        self.preview.setText("Sin miniatura")
        if not selected:
            return
        if selected[0] == "product":
            group = next((g for g in self._groups if g["key"] == selected[1]), None)
            if group:
                self.detail_text.setPlainText(
                    f"Producto: {group['name']}\n"
                    f"Archivos DSON registrados: {len(group['entries'])}\n\n"
                    "Expande este producto y selecciona un archivo para consultar sus datos y miniatura."
                )
            return
        if selected[0] == "folder":
            _, relative_folder, _product_key, product_name = selected
            self.detail_text.setPlainText(
                f"Producto: {product_name}\n"
                f"Carpeta: {relative_folder}\n\n"
                "Selecciona un archivo DUF o DSF para consultar sus datos y miniatura."
            )
            return
        _, path_text, _product_key, product_name = selected
        path = Path(str(path_text))
        thumbnail = find_thumbnail(path)
        if thumbnail is not None:
            reader = QImageReader(str(thumbnail))
            reader.setAutoTransform(True)
            original_size = reader.size()
            if original_size.isValid():
                reader.setScaledSize(original_size.scaled(
                    QSize(168, 168), Qt.AspectRatioMode.KeepAspectRatio
                ))
            image = reader.read()
            if not image.isNull():
                self.preview.setPixmap(QPixmap.fromImage(image))
                self.preview.setToolTip(str(thumbnail))
            else:
                self.preview.setText("Miniatura no legible")

        try:
            data = read_dson(path)
            summary = dson_summary(data)
            info = data.get("asset_info", {})
            label = info.get("label", "") if isinstance(info, dict) else ""
            safe = lambda value: html.escape(str(value))
            lines = [
                f"<b>Producto:</b> {safe(product_name)}",
                f"<b>{safe(label or path.stem)}</b>",
                f"<b>Archivo:</b> {safe(path.name)}",
                f"<b>Tipo:</b> {path.suffix[1:].upper()}",
                f"<b>Tamaño:</b> {self._human_size(path.stat().st_size)}",
                f"<b>Identificador:</b> {safe(summary['id'] or 'No indicado')}",
                f"<b>Tipo de asset:</b> {safe(summary['type'] or 'No indicado')}",
                f"<b>Colaborador:</b> {safe(summary['contributor'] or 'No indicado')}",
                f"<b>Revisión:</b> {safe(summary['revision'] or 'No indicada')}",
                f"<b>Referencias encontradas:</b> {len(summary['references'])}",
                f"<b>Ubicación:</b><br>{safe(path)}",
            ]
            if summary["description"]:
                lines.append(f"<b>Descripción:</b><br>{safe(summary['description'])}")
            if summary["references"]:
                lines.append("<br><b>Referencias:</b><br>" + "<br>".join(
                    html.escape(str(value)) for value in summary["references"][:60]
                ))
            self.detail_text.setHtml("<br>".join(lines))
        except (DsonReadError, OSError, ValueError, TypeError) as exc:
            self.detail_text.setPlainText(
                f"Producto: {product_name}\nArchivo: {path}\n\n"
                f"No se pudo interpretar su contenido DSON:\n{exc}"
            )
