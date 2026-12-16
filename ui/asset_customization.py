"""Explorador DSON por producto registrado y cuarentena reversible de archivos."""
from __future__ import annotations

import html
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QSize, Qt, Signal
from PySide6.QtGui import QImageReader, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit,
    QHeaderView, QAbstractItemView, QGroupBox, QMessageBox, QProgressBar,
    QSplitter, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core.dson import (
    DsonReadError,
    dson_presentation,
    dson_summary,
    find_dson_preview_image,
    is_daz_morph_path,
    is_protected_daz_path,
    is_quarantinable_daz_path,
    plan_product_quarantine,
    read_dson,
    resolve_dson_references,
    thumbnail_candidates,
)
from ui.widgets import InteractiveButton

_MAX_ITEMS = 20000
_DSON_SUFFIXES = {".duf", ".dsf"}
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def _load_scaled_pixmap(image_path: Path, max_size: int = 168) -> QPixmap | None:
    reader = QImageReader(str(image_path))
    reader.setAutoTransform(True)
    original_size = reader.size()
    if original_size.isValid():
        reader.setScaledSize(
            original_size.scaled(QSize(max_size, max_size), Qt.AspectRatioMode.KeepAspectRatio)
        )
    image = reader.read()
    if image.isNull():
        return None
    return QPixmap.fromImage(image)


def _apply_preview_visual(
    label: QLabel,
    image_path: Path | None,
    colors: list[tuple[int, int, int]] | None = None,
    max_size: int = 168,
    *,
    is_morph: bool = False,
) -> None:
    base_style = "background:#181825; border:1px solid #313244;"
    label.setStyleSheet(base_style)
    label.setPixmap(QPixmap())
    label.setToolTip("")
    if image_path is not None:
        pixmap = _load_scaled_pixmap(image_path, max_size=max_size)
        if pixmap is not None:
            label.setPixmap(pixmap)
            label.setToolTip(str(image_path))
            return
        label.setText("Miniatura no legible")
        return
    if colors:
        c1 = colors[0]
        c2 = colors[1] if len(colors) > 1 else c1
        label.setStyleSheet(
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            f"stop:0 rgb({c1[0]},{c1[1]},{c1[2]}), stop:1 rgb({c2[0]},{c2[1]},{c2[2]})); "
            f"color:#11111b; font-weight:bold; border:1px solid #45475a;"
        )
        label.setText("Color de\ndeslizador")
        return
    if is_morph:
        label.setStyleSheet("background:#000000; border:1px solid #45475a; color:#6c7086;")
        label.setText("")
        label.setToolTip("Morph sin Property Card propio (tarjeta negra por defecto en DAZ Studio).")
        return
    label.setText("Sin miniatura")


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
            truncated = False
            omitted_files = 0
            omitted_products = 0
            library_root = self.library.resolve()
            for product in self.products:
                entries: list[tuple[str, int, str]] = []
                product_omitted = False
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
                    if total >= _MAX_ITEMS:
                        truncated = True
                        omitted_files += 1
                        product_omitted = True
                        continue
                    path = self.library.joinpath(*rel_path.parts)
                    try:
                        if path.is_symlink() or not path.is_file():
                            continue
                        resolved = path.resolve(strict=True)
                        resolved.relative_to(library_root)
                        entries.append((str(resolved), resolved.stat().st_size, resolved.suffix.casefold()))
                    except (OSError, ValueError):
                        continue
                    total += 1
                if product_omitted:
                    omitted_products += 1
                if entries:
                    entries.sort(key=lambda item: item[0].casefold())
                    groups.append({"key": product["key"], "name": product["name"], "entries": entries})
            self.signals.finished.emit(
                {
                    "groups": groups,
                    "truncated": truncated,
                    "omitted_files": omitted_files,
                    "omitted_products": omitted_products,
                },
                None,
            )
        except Exception as exc:
            self.signals.finished.emit(None, exc)


class _PlanTask(QRunnable):
    """Analiza dependencias entre todos los productos registrados en segundo plano."""

    def __init__(
        self,
        library: Path,
        product_key: str,
        selected_relatives: list[str],
        products: list[dict[str, Any]],
    ) -> None:
        super().__init__()
        self.library = library
        self.product_key = product_key
        self.selected_relatives = list(selected_relatives)
        self.products = list(products)
        self.signals = _ScanSignals()

    def run(self) -> None:
        try:
            plan = plan_product_quarantine(
                self.library,
                self.product_key,
                self.selected_relatives,
                self.products,
            )
            self.signals.finished.emit(plan, None)
        except Exception as exc:
            self.signals.finished.emit(None, exc)


class _QuarantinePlanDialog(QDialog):
    """Confirmación detallada antes de enviar archivos de un producto a cuarentena."""

    def __init__(self, plan: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.plan = plan
        self.setWindowTitle(f"Enviar a cuarentena — {plan['product_name']}")
        self.resize(680, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        primary = plan.get("primary_files", [])
        sidecars = plan.get("sidecar_files", [])
        orphans = plan.get("orphan_resources", [])
        blocked = plan.get("blocked", [])
        base_files = primary + sidecars
        base_size = sum(int(item.get("size", 0)) for item in base_files)

        summary = QLabel(
            f"<b>Producto:</b> {html.escape(str(plan['product_name']))}<br>"
            f"<b>Archivos DSON revisados en toda la biblioteca:</b> {plan.get('scanned_dson_count', 0):,}"
            + (
                f" ({plan['read_errors']} sin leer)"
                if plan.get("read_errors")
                else ""
            )
        )
        summary.setWordWrap(True)
        layout.addWidget(summary)

        if base_files:
            move_group = QGroupBox(
                f"Se enviarán a cuarentena ({len(primary)} archivo(s) + "
                f"{len(sidecars)} miniatura(s) · {AssetCustomizationWidget._human_size(base_size)})"
            )
            move_layout = QVBoxLayout(move_group)
            move_view = QTextBrowser()
            move_view.setOpenExternalLinks(False)
            lines = [
                f"{html.escape(item['rel'])}  ({AssetCustomizationWidget._human_size(int(item.get('size', 0)))})"
                for item in primary
            ]
            for item in sidecars:
                lines.append(
                    f"[miniatura] {html.escape(item['rel'])}  "
                    f"({AssetCustomizationWidget._human_size(int(item.get('size', 0)))})"
                )
            move_view.setHtml("<br>".join(lines))
            move_layout.addWidget(move_view)
            layout.addWidget(move_group, 2)
        else:
            empty_label = QLabel(
                "Ninguno de los archivos seleccionados puede enviarse a cuarentena de forma segura. "
                "Revisa los motivos de protección abajo."
            )
            empty_label.setWordWrap(True)
            layout.addWidget(empty_label)

        self.include_orphans_checkbox: QCheckBox | None = None
        if base_files and orphans:
            orphan_size = sum(int(item.get("size", 0)) for item in orphans)
            orphan_group = QGroupBox("Recursos exclusivos huérfanos en data/ o Runtime/ (opcional)")
            orphan_layout = QVBoxLayout(orphan_group)
            self.include_orphans_checkbox = QCheckBox(
                f"Incluir también {len(orphans)} recurso(s) exclusivo(s) huérfano(s) "
                f"({AssetCustomizationWidget._human_size(orphan_size)})"
            )
            self.include_orphans_checkbox.setChecked(False)
            orphan_layout.addWidget(self.include_orphans_checkbox)
            orphan_note = QLabel(
                "Estos recursos pertenecen únicamente a este producto y ningún otro .duf/.dsf "
                "de tus productos registrados los referencia. Podrás restaurarlos desde Cuarentena "
                "si alguna escena personal los necesitara."
            )
            orphan_note.setObjectName("HintLabel")
            orphan_note.setWordWrap(True)
            orphan_layout.addWidget(orphan_note)
            orphan_view = QTextBrowser()
            orphan_view.setOpenExternalLinks(False)
            orphan_view.setMaximumHeight(110)
            orphan_lines = [
                f"{'[protegida] ' if item.get('protected') else ''}"
                f"{html.escape(item['rel'])}  ({AssetCustomizationWidget._human_size(int(item.get('size', 0)))})"
                for item in orphans
            ]
            orphan_view.setHtml("<br>".join(orphan_lines))
            orphan_layout.addWidget(orphan_view)
            layout.addWidget(orphan_group, 1)

        if blocked:
            blocked_group = QGroupBox(f"Protegidos — no se moverán ({len(blocked)})")
            blocked_layout = QVBoxLayout(blocked_group)
            blocked_view = QTextBrowser()
            blocked_view.setOpenExternalLinks(False)
            blocked_view.setMaximumHeight(120)
            blocked_lines = [
                f"<b>{html.escape(item['rel'])}</b><br>{html.escape(item['details'])}"
                for item in blocked
            ]
            blocked_view.setHtml("<br><br>".join(blocked_lines))
            blocked_layout.addWidget(blocked_view)
            layout.addWidget(blocked_group, 1)

        footer = QLabel(
            "Los archivos no se borran definitivamente: se moverán a la pestaña Cuarentena y "
            "se actualizarán AssetDatabase, Productos y BASE. Restaurarlos desde Cuarentena "
            "los volverá a vincular al producto."
        )
        footer.setObjectName("HintLabel")
        footer.setWordWrap(True)
        layout.addWidget(footer)

        buttons = QDialogButtonBox()
        if base_files:
            confirm = buttons.addButton(
                "Enviar a cuarentena", QDialogButtonBox.ButtonRole.AcceptRole
            )
            confirm.setDefault(True)
            buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        else:
            buttons.addButton(QDialogButtonBox.StandardButton.Close)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_relatives(self) -> list[str]:
        rels = [item["rel"] for item in self.plan.get("primary_files", [])]
        rels.extend(item["rel"] for item in self.plan.get("sidecar_files", []))
        if self.include_orphans_checkbox is not None and self.include_orphans_checkbox.isChecked():
            rels.extend(item["rel"] for item in self.plan.get("orphan_resources", []))
        return rels


def _group_restore_entries(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Agrupa cuarentenas de Personalizar por producto y empareja miniaturas sidecar."""
    grouped: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    for entry in entries:
        folder = Path(entry["folder"])
        raw_files = [str(rel) for rel in (entry.get("files") or []) if (folder / rel).is_file()]
        if not raw_files:
            continue

        product_name = str(entry.get("product_name") or entry.get("folder_name") or folder.name)
        product_key = str(entry.get("product_key") or "").strip()
        group_id = product_key.casefold() if product_key else product_name.casefold()

        if group_id not in grouped:
            grouped[group_id] = {
                "product_key": product_key,
                "product_name": product_name,
                "latest_created_at": str(entry.get("created_at") or ""),
                "size": 0,
                "items": [],
                "entries": [],
            }
            order.append(group_id)

        bucket = grouped[group_id]
        bucket["entries"].append(entry)
        bucket["size"] += int(entry.get("size", 0))
        created = str(entry.get("created_at") or "")
        if created > bucket["latest_created_at"]:
            bucket["latest_created_at"] = created

        by_fold = {rel.casefold(): rel for rel in raw_files}
        primaries = [rel for rel in raw_files if Path(rel).suffix.casefold() not in _IMAGE_SUFFIXES]
        consumed: set[str] = set()

        for rel in primaries:
            bundle = [rel]
            consumed.add(rel.casefold())
            sidecar_count = 0
            for candidate in thumbnail_candidates(folder / rel):
                try:
                    cand_rel = candidate.relative_to(folder).as_posix()
                except ValueError:
                    continue
                cand_fold = cand_rel.casefold()
                if cand_fold in by_fold and cand_fold not in consumed:
                    bundle.append(by_fold[cand_fold])
                    consumed.add(cand_fold)
                    sidecar_count += 1
            ext = Path(rel).suffix[1:].upper() or "ARCHIVO"
            bucket["items"].append({
                "folder": folder,
                "primary_rel": rel,
                "bundle_rels": bundle,
                "sidecar_count": sidecar_count,
                "type_label": f"{ext} + img" if sidecar_count else ext,
                "created_at": created,
            })

        for rel in raw_files:
            if rel.casefold() in consumed:
                continue
            ext = Path(rel).suffix[1:].upper() or "ARCHIVO"
            bucket["items"].append({
                "folder": folder,
                "primary_rel": rel,
                "bundle_rels": [rel],
                "sidecar_count": 0,
                "type_label": ext,
                "created_at": created,
            })

    result: list[dict[str, Any]] = []
    for group_id in order:
        bucket = grouped[group_id]
        bucket["items"].sort(key=lambda item: item["primary_rel"].casefold())
        bucket["item_count"] = len(bucket["items"])
        result.append(bucket)
    result.sort(key=lambda item: (item["latest_created_at"], item["product_name"].casefold()), reverse=True)
    return result


class PersonalizarRestoreDialog(QDialog):
    """Permite restaurar selectivamente cuarentenas de Personalizar agrupadas por producto."""

    def __init__(
        self,
        entries: list[dict[str, Any]],
        library: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.entries = list(entries)
        self.grouped_entries = _group_restore_entries(self.entries)
        self.library = library
        self.selected_entry: dict[str, Any] | None = None
        self.selected_relatives: list[str] = []
        self.selected_batches: list[tuple[Path, list[str]]] = []
        self.selected_product_name: str = ""
        self.setWindowTitle("Restaurar archivos desde Personalizar")
        self.resize(780, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        intro = QLabel(
            "Elige un producto y marca las poses o morphs que deseas devolver a la biblioteca "
            "(las miniaturas ligadas se restauran automáticamente junto con cada elemento)."
        )
        intro.setObjectName("HintLabel")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["Producto", "Último envío", "Elementos", "Tamaño"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.header().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        for index, group in enumerate(self.grouped_entries):
            date_text = str(group.get("latest_created_at") or "").replace("T", " ")[:16]
            item = QTreeWidgetItem([
                str(group.get("product_name") or ""),
                date_text,
                str(group.get("item_count", 0)),
                AssetCustomizationWidget._human_size(int(group.get("size", 0))),
            ])
            item.setData(0, Qt.ItemDataRole.UserRole, index)
            self.tree.addTopLevelItem(item)
        self.tree.itemSelectionChanged.connect(self._update_entry_files)
        splitter.addWidget(self.tree)

        bottom = QWidget()
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(0, 4, 0, 0)
        bottom_layout.setSpacing(6)

        sel_bar = QHBoxLayout()
        self.files_hint = QLabel("Elementos marcados para restaurar:")
        self.files_hint.setObjectName("InfoLabel")
        sel_bar.addWidget(self.files_hint, 1)
        check_all_btn = InteractiveButton("Marcar todo")
        check_all_btn.clicked.connect(lambda: self._set_all_checks(True))
        sel_bar.addWidget(check_all_btn)
        uncheck_all_btn = InteractiveButton("Desmarcar todo")
        uncheck_all_btn.clicked.connect(lambda: self._set_all_checks(False))
        sel_bar.addWidget(uncheck_all_btn)
        bottom_layout.addLayout(sel_bar)

        files_row = QHBoxLayout()
        files_row.setSpacing(10)
        self.files_tree = QTreeWidget()
        self.files_tree.setColumnCount(2)
        self.files_tree.setHeaderLabels(["Carpeta / elemento a restaurar", "Tipo"])
        self.files_tree.setRootIsDecorated(True)
        self.files_tree.setAlternatingRowColors(True)
        self.files_tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.files_tree.header().setStretchLastSection(False)
        self.files_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.files_tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.files_tree.itemChanged.connect(self._on_file_check_changed)
        self.files_tree.itemSelectionChanged.connect(self._update_file_thumbnail)
        files_row.addWidget(self.files_tree, 1)

        preview_col = QVBoxLayout()
        self.thumb_preview = QLabel("Sin miniatura")
        self.thumb_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_preview.setFixedSize(156, 156)
        self.thumb_preview.setStyleSheet("background:#181825; border:1px solid #313244;")
        preview_col.addWidget(self.thumb_preview, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.thumb_caption = QLabel("")
        self.thumb_caption.setObjectName("HintLabel")
        self.thumb_caption.setWordWrap(True)
        self.thumb_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_caption.setMaximumWidth(156)
        preview_col.addWidget(self.thumb_caption)
        preview_col.addStretch(1)
        files_row.addLayout(preview_col)
        bottom_layout.addLayout(files_row, 1)

        splitter.addWidget(bottom)
        splitter.setSizes([160, 290])
        layout.addWidget(splitter, 1)

        buttons = QDialogButtonBox()
        self.restore_btn = buttons.addButton(
            "Restaurar seleccionados", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.restore_btn.setEnabled(False)
        buttons.addButton(QDialogButtonBox.StandardButton.Close)
        buttons.accepted.connect(self._accept_selected)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0))

    def _current_group(self) -> dict[str, Any] | None:
        item = self.tree.currentItem()
        idx = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if idx is None or not (0 <= idx < len(self.grouped_entries)):
            return None
        return self.grouped_entries[idx]

    def _iter_leaf_items(self) -> list[QTreeWidgetItem]:
        leaves: list[QTreeWidgetItem] = []
        for idx in range(self.files_tree.topLevelItemCount()):
            top = self.files_tree.topLevelItem(idx)
            if top.childCount() == 0:
                if top.data(0, Qt.ItemDataRole.UserRole) is not None:
                    leaves.append(top)
            else:
                for child_idx in range(top.childCount()):
                    leaves.append(top.child(child_idx))
        return leaves

    def _update_entry_files(self) -> None:
        group = self._current_group()
        self.files_tree.blockSignals(True)
        self.files_tree.clear()
        _apply_preview_visual(self.thumb_preview, None, max_size=148)
        self.thumb_caption.clear()
        if group is None:
            self.files_tree.blockSignals(False)
            self.restore_btn.setEnabled(False)
            return

        folder_nodes: dict[str, QTreeWidgetItem] = {}
        first_leaf: QTreeWidgetItem | None = None
        rel_counts: dict[str, int] = {}
        for rec in group.get("items", []):
            rel_key = str(rec["primary_rel"]).casefold()
            rel_counts[rel_key] = rel_counts.get(rel_key, 0) + 1

        for record in group.get("items", []):
            primary_rel = str(record["primary_rel"])
            parent_rel = PurePosixPath(primary_rel).parent.as_posix()
            if parent_rel in ("", "."):
                parent_rel = "(Raíz de la biblioteca)"
            folder_node = folder_nodes.get(parent_rel)
            if folder_node is None:
                folder_node = QTreeWidgetItem([parent_rel, "CARPETA"])
                folder_node.setFlags(folder_node.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                folder_node.setCheckState(0, Qt.CheckState.Checked)
                folder_node.setToolTip(0, parent_rel)
                self.files_tree.addTopLevelItem(folder_node)
                folder_node.setExpanded(True)
                folder_nodes[parent_rel] = folder_node

            name = PurePosixPath(primary_rel).name
            if rel_counts.get(primary_rel.casefold(), 0) > 1:
                batch_tag = str(record.get("created_at") or Path(record["folder"]).name).replace("T", " ")[:16]
                name = f"{name}  [{batch_tag}]"
            row = QTreeWidgetItem([name, str(record["type_label"])])
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            row.setCheckState(0, Qt.CheckState.Checked)
            row.setData(0, Qt.ItemDataRole.UserRole, record)
            tooltip = primary_rel
            if record.get("sidecar_count"):
                tooltip += f"\n(Incluye {record['sidecar_count']} miniatura(s) ligada(s))"
            row.setToolTip(0, tooltip)
            folder_node.addChild(row)
            if first_leaf is None:
                first_leaf = row

        self.files_tree.blockSignals(False)
        if first_leaf is not None:
            self.files_tree.setCurrentItem(first_leaf)
        self._refresh_checked_count()

    def _set_all_checks(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        self.files_tree.blockSignals(True)
        for idx in range(self.files_tree.topLevelItemCount()):
            folder_node = self.files_tree.topLevelItem(idx)
            folder_node.setCheckState(0, state)
            for child_idx in range(folder_node.childCount()):
                folder_node.child(child_idx).setCheckState(0, state)
        self.files_tree.blockSignals(False)
        self._refresh_checked_count()

    def _on_file_check_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if column != 0:
            return
        self.files_tree.blockSignals(True)
        if item.childCount() > 0:
            state = item.checkState(0)
            if state != Qt.CheckState.PartiallyChecked:
                for child_idx in range(item.childCount()):
                    item.child(child_idx).setCheckState(0, state)
        elif item.parent() is not None:
            parent = item.parent()
            checked_children = sum(
                1
                for child_idx in range(parent.childCount())
                if parent.child(child_idx).checkState(0) == Qt.CheckState.Checked
            )
            if checked_children == 0:
                parent.setCheckState(0, Qt.CheckState.Unchecked)
            elif checked_children == parent.childCount():
                parent.setCheckState(0, Qt.CheckState.Checked)
            else:
                parent.setCheckState(0, Qt.CheckState.PartiallyChecked)
        self.files_tree.blockSignals(False)
        self._refresh_checked_count()

    def _checked_records(self) -> list[dict[str, Any]]:
        selected: list[dict[str, Any]] = []
        for item in self._iter_leaf_items():
            if item.checkState(0) == Qt.CheckState.Checked:
                record = item.data(0, Qt.ItemDataRole.UserRole)
                if isinstance(record, dict):
                    selected.append(record)
        return selected

    def _refresh_checked_count(self) -> None:
        total = len(self._iter_leaf_items())
        checked = len(self._checked_records())
        self.files_hint.setText(f"Elementos marcados para restaurar: {checked} de {total}")
        self.restore_btn.setEnabled(checked > 0)

    def _update_file_thumbnail(self) -> None:
        item = self.files_tree.currentItem()
        record = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if not isinstance(record, dict):
            _apply_preview_visual(self.thumb_preview, None, max_size=148)
            self.thumb_caption.clear()
            return
        rel = str(record["primary_rel"])
        folder = Path(record["folder"])
        file_path = folder / rel
        self.thumb_caption.setText(PurePosixPath(rel).name)
        if not file_path.is_file():
            _apply_preview_visual(self.thumb_preview, None, max_size=148)
            return
        suffix = file_path.suffix.casefold()
        if suffix in _IMAGE_SUFFIXES:
            _apply_preview_visual(self.thumb_preview, file_path, max_size=148)
            return
        if suffix in _DSON_SUFFIXES:
            parsed: dict[str, Any] | None = None
            colors: list[tuple[int, int, int]] = []
            try:
                parsed = read_dson(file_path)
                colors = dson_presentation(parsed)["colors"]
            except (DsonReadError, OSError, ValueError, TypeError):
                parsed = None
            preview_img = find_dson_preview_image(
                file_path,
                self.library,
                extra_roots=(folder,),
                data=parsed,
            )
            _apply_preview_visual(
                self.thumb_preview,
                preview_img,
                colors=colors,
                max_size=148,
                is_morph=is_daz_morph_path(rel),
            )
            return
        _apply_preview_visual(self.thumb_preview, None, max_size=148)

    def _accept_selected(self) -> None:
        group = self._current_group()
        records = self._checked_records()
        if group is None or not records:
            return
        by_folder: dict[Path, list[str]] = {}
        flat_rels: list[str] = []
        for record in records:
            folder = Path(record["folder"])
            bucket = by_folder.setdefault(folder, [])
            for rel in record.get("bundle_rels", ()):
                if rel not in bucket:
                    bucket.append(rel)
                if rel not in flat_rels:
                    flat_rels.append(rel)
        self.selected_product_name = str(group.get("product_name") or "")
        self.selected_batches = list(by_folder.items())
        self.selected_entry = group["entries"][0] if group.get("entries") else None
        self.selected_relatives = flat_rels
        self.accept()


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
        self._quarantine_callback: Callable[[str, str, list[str]], None] | None = None
        self._restore_callback: Callable[[], None] | None = None
        self._daz_preview_callback: Callable[[Path, bool, list[str], float | None], bool] | None = None
        self._daz_applied_states: dict[str, bool] = {}
        self._restore_count = 0
        self._saved_tree_state: dict[str, Any] | None = None
        self._groups: list[dict[str, Any]] = []
        self._task: _ScanTask | None = None
        self._plan_task: _PlanTask | None = None
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        heading = QLabel("Personalizar productos")
        heading.setObjectName("TitleLabel")
        layout.addWidget(heading)
        hint = QLabel(
            "El contenido se carga automáticamente a partir de los productos registrados en Productos. "
            "Puedes seleccionar uno o varios archivos .duf (Ctrl/Shift) o una carpeta modificable "
            "para enviarlos a cuarentena reversible tras comprobar dependencias entre todos tus productos."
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

        self.limit_warning = QLabel("")
        self.limit_warning.setObjectName("LimitWarningLabel")
        self.limit_warning.setWordWrap(True)
        self.limit_warning.setStyleSheet(
            "background:#31261e; color:#fab387; border:1px solid #fab387; "
            "border-radius:6px; padding:6px 10px;"
        )
        self.limit_warning.setVisible(False)
        layout.addWidget(self.limit_warning)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Producto / carpeta / archivo", "Tipo", "Tamaño"])
        self.tree.setUniformRowHeights(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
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

        # Operaciones de personalización: «Eliminar…» envía a cuarentena reversible;
        # el resto queda reservado para fases posteriores.
        future_box = QGroupBox("Operaciones de personalización")
        future_layout = QVBoxLayout(future_box)
        future_layout.setContentsMargins(10, 8, 10, 8)
        future_layout.setSpacing(6)
        future_buttons_row = QHBoxLayout()
        future_buttons_row.setSpacing(8)
        self.delete_button = InteractiveButton("Eliminar…")
        self.delete_button.setEnabled(False)
        self.delete_button.setToolTip(
            "Analiza dependencias en todos los productos registrados y envía la selección a Cuarentena (reversible)."
        )
        self.delete_button.clicked.connect(self._on_delete_clicked)
        future_buttons_row.addWidget(self.delete_button)

        self.restore_button = InteractiveButton("Restaurar…")
        self.restore_button.setEnabled(False)
        self.restore_button.setToolTip(
            "Restaura directamente archivos enviados a cuarentena desde Personalizar sin cambiar de pestaña."
        )
        self.restore_button.clicked.connect(self._on_restore_clicked)
        future_buttons_row.addWidget(self.restore_button)

        self.preview_daz_button = InteractiveButton("Probar en DAZ")
        self.preview_daz_button.setEnabled(False)
        self.preview_daz_button.setToolTip(
            "Aplica la pose .duf o alterna el morph .dsf (0 % ↔ 100 %) sobre la figura seleccionada en DAZ Studio."
        )
        self.preview_daz_button.clicked.connect(self._on_preview_in_daz_clicked)
        future_buttons_row.addWidget(self.preview_daz_button)

        self.future_buttons: list[InteractiveButton] = []
        for text in ("Renombrar…", "Mover…", "Categorías…"):
            button = InteractiveButton(text)
            button.setEnabled(False)
            button.setToolTip(
                "Próximamente: se habilitará en una fase posterior de Personalizar."
            )
            future_buttons_row.addWidget(button)
            self.future_buttons.append(button)
        future_buttons_row.addStretch(1)
        future_layout.addLayout(future_buttons_row)
        future_note = QLabel(
            "«Eliminar…» mueve los archivos seleccionados (incluidos morphs en data/…/Morphs/) a Cuarentena "
            "protegiendo geometrías, texturas y archivos referenciados. «Restaurar…» permite deshacerlo al instante."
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

    def set_quarantine_callback(
        self, callback: Callable[[str, str, list[str]], None] | None
    ) -> None:
        """Conecta la acción confirmada de cuarentena con la ventana principal."""
        self._quarantine_callback = callback
        self._update_delete_button()

    def set_restore_callback(self, callback: Callable[[], None] | None) -> None:
        """Conecta el botón «Restaurar…» con la ventana principal."""
        self._restore_callback = callback
        self._update_restore_button()

    def set_daz_preview_callback(
        self, callback: Callable[[Path, bool, list[str], float | None], bool] | None
    ) -> None:
        """Conecta «Probar en DAZ» con la ventana principal."""
        self._daz_preview_callback = callback
        self._update_preview_daz_button()

    def _set_preview_button_visual(
        self,
        *,
        enabled: bool,
        applied: bool | None = None,
        is_morph: bool = False,
    ) -> None:
        self.preview_daz_button.setEnabled(enabled)
        if not enabled or applied is None:
            self.preview_daz_button.setText("Probar en DAZ")
            self.preview_daz_button.setStyleSheet("")
            self.preview_daz_button.setToolTip(
                "Selecciona una pose .duf o un morph .dsf para probarlo en DAZ Studio."
            )
            return
        if applied:
            self.preview_daz_button.setText("DAZ · Activo" if is_morph else "DAZ · Aplicado")
            self.preview_daz_button.setStyleSheet(
                "QPushButton { background:#1e3528; color:#a6e3a1; border:1px solid #a6e3a1; font-weight:bold; }"
                "QPushButton:hover { background:#274433; }"
            )
            self.preview_daz_button.setToolTip(
                "Morph activo al 100 % en DAZ Studio. Pulsa para volver a 0 %."
                if is_morph
                else "Pose o preset aplicado en DAZ Studio. Pulsa para volver a aplicarlo."
            )
        else:
            self.preview_daz_button.setText("DAZ · Inactivo" if is_morph else "DAZ · Sin aplicar")
            self.preview_daz_button.setStyleSheet(
                "QPushButton { background:#3b1f2b; color:#f38ba8; border:1px solid #f38ba8; font-weight:bold; }"
                "QPushButton:hover { background:#4b2636; }"
            )
            self.preview_daz_button.setToolTip(
                "Morph en 0 % en DAZ Studio. Pulsa para activarlo al 100 %."
                if is_morph
                else "Pulsa para aplicar esta pose o preset en la figura de DAZ Studio."
            )

    def _update_preview_daz_button(self) -> None:
        if (
            self._daz_preview_callback is None
            or self.library is None
            or not self.library.is_dir()
            or self._task is not None
            or self._plan_task is not None
        ):
            self._set_preview_button_visual(enabled=False)
            return
        selected_items = self.tree.selectedItems()
        if len(selected_items) != 1:
            self._set_preview_button_visual(enabled=False)
            return
        data = selected_items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data or data[0] != "file":
            self._set_preview_button_visual(enabled=False)
            return
        path = Path(str(data[1]))
        try:
            rel = path.resolve().relative_to(self.library.resolve()).as_posix()
        except (OSError, ValueError):
            self._set_preview_button_visual(enabled=False)
            return
        is_morph = is_daz_morph_path(rel)
        can_preview = (
            path.suffix.casefold() == ".duf" and not is_protected_daz_path(rel)
        ) or is_morph
        if not can_preview:
            self._set_preview_button_visual(enabled=False)
            return
        applied = self._daz_applied_states.get(rel.casefold(), False)
        self._set_preview_button_visual(enabled=True, applied=applied, is_morph=is_morph)

    def _on_preview_in_daz_clicked(self) -> None:
        if self._daz_preview_callback is None or self.library is None:
            return
        selected_items = self.tree.selectedItems()
        if len(selected_items) != 1:
            return
        data = selected_items[0].data(0, Qt.ItemDataRole.UserRole)
        if not data or data[0] != "file":
            return
        path = Path(str(data[1]))
        try:
            rel = path.resolve().relative_to(self.library.resolve()).as_posix()
        except (OSError, ValueError):
            return
        is_morph = is_daz_morph_path(rel)
        modifier_names: list[str] = []
        if is_morph:
            try:
                parsed = read_dson(path)
                pres = dson_presentation(parsed)
                modifier_names = list(pres["modifier_names"])
                if pres["label"] and pres["label"] not in modifier_names:
                    modifier_names.append(pres["label"])
            except (DsonReadError, OSError, ValueError, TypeError):
                modifier_names = [path.stem]
            if not modifier_names:
                modifier_names = [path.stem]
        key = rel.casefold()
        currently_applied = self._daz_applied_states.get(key, False)
        desired_value: float | None = (0.0 if currently_applied else 1.0) if is_morph else None
        sent = self._daz_preview_callback(path, is_morph, modifier_names, desired_value)
        if sent:
            if is_morph:
                self._daz_applied_states[key] = not currently_applied
            else:
                # Para poses .duf, marca la recién aplicada como activa
                for existing_key in list(self._daz_applied_states):
                    if existing_key.endswith(".duf"):
                        self._daz_applied_states[existing_key] = False
                self._daz_applied_states[key] = True
            self._update_preview_daz_button()

    def set_restore_count(self, count: int) -> None:
        """Actualiza el número de cuarentenas de Personalizar listas para restaurar."""
        self._restore_count = max(0, int(count))
        self.restore_button.setText(
            f"Restaurar… ({self._restore_count})" if self._restore_count else "Restaurar…"
        )
        self._update_restore_button()

    def _update_restore_button(self) -> None:
        self.restore_button.setEnabled(
            self._restore_callback is not None
            and self._restore_count > 0
            and self.library is not None
            and self.library.is_dir()
            and self._task is None
            and self._plan_task is None
        )

    def _on_restore_clicked(self) -> None:
        if self._restore_callback is not None and self._task is None and self._plan_task is None:
            self._restore_callback()

    def clear_daz_applied_states(self, relative_paths: list[str] | tuple[str, ...] | None = None) -> None:
        """Limpia el estado visual «DAZ · Activo/Aplicado» para todos o algunos archivos."""
        if relative_paths is None:
            self._daz_applied_states.clear()
        else:
            for rel in relative_paths:
                key = str(rel).replace("\\", "/").lstrip("/").casefold()
                self._daz_applied_states.pop(key, None)
        self._update_preview_daz_button()

    def set_library(self, library: str | Path | None) -> None:
        self.library = Path(library).expanduser() if library else None
        self._products = []
        self._product_signature = ()
        self._loaded_signature = None
        self._scan_signature = None
        self._products_initialized = False
        self._saved_tree_state = None
        self._daz_applied_states.clear()
        self._groups = []
        self.tree.clear()
        self.preview.setText("Sin miniatura")
        self.preview.setPixmap(QPixmap())
        self.detail_text.clear()
        self.limit_warning.clear()
        self.limit_warning.setVisible(False)
        self.scan_button.setEnabled(
            self.library is not None
            and self.library.is_dir()
            and self._task is None
            and self._plan_task is None
        )
        self._update_delete_button()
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

        self._capture_tree_state()
        self._products = normalized
        self._product_signature = signature
        self._loaded_signature = None
        self._groups = []
        self.tree.clear()
        self.preview.setPixmap(QPixmap())
        self.preview.setText("Sin miniatura")
        self.detail_text.clear()
        self.scan_button.setEnabled(
            self.library is not None
            and self.library.is_dir()
            and self._task is None
            and self._plan_task is None
        )
        self._update_delete_button()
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
        if self._task is not None or self._plan_task is not None:
            return
        if self._reload_callback is not None:
            self._reload_callback()
        else:
            self.scan()

    def scan(self) -> None:
        if self.library is None or not self.library.is_dir():
            self.status.setText("Selecciona primero una biblioteca válida en Configuración.")
            self.scan_button.setEnabled(False)
            self._update_delete_button()
            return
        if self._task is not None or self._plan_task is not None:
            return
        if not self._products:
            self.status.setText("No hay productos registrados en la pestaña Productos.")
            self.scan_button.setEnabled(True)
            self._update_delete_button()
            return
        self._capture_tree_state()
        self.tree.clear()
        self.detail_text.clear()
        self.limit_warning.clear()
        self.limit_warning.setVisible(False)
        self.preview.setPixmap(QPixmap())
        self.preview.setText("Analizando productos…")
        self.status.setText("Leyendo únicamente archivos DUF y DSF registrados por producto…")
        self.progress.setRange(0, 0)
        self.scan_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.preview_daz_button.setEnabled(False)
        self._scan_signature = self._product_signature
        task = _ScanTask(self.library, list(self._products))
        self._task = task
        task.signals.finished.connect(self._scan_finished)
        self._pool.start(task)

    def _scan_finished(self, payload: Any, error: Any) -> None:
        self._task = None
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.scan_button.setEnabled(
            self.library is not None and self.library.is_dir() and self._plan_task is None
        )
        self._update_delete_button()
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
        if isinstance(payload, dict):
            groups = payload.get("groups", [])
            truncated = bool(payload.get("truncated", False))
            omitted_files = int(payload.get("omitted_files", 0))
            omitted_products = int(payload.get("omitted_products", 0))
        else:
            groups = payload or []
            truncated = False
            omitted_files = 0
            omitted_products = 0
        self._groups = list(groups)
        self._populate()
        count = sum(len(group["entries"]) for group in self._groups)
        if truncated:
            self.limit_warning.setText(
                f"Aviso: se alcanzó el límite de {_MAX_ITEMS:,} archivos DUF/DSF. "
                f"Quedaron sin mostrar {omitted_files:,} archivos en {omitted_products} producto(s)."
            )
            self.limit_warning.setVisible(True)
        else:
            self.limit_warning.clear()
            self.limit_warning.setVisible(False)
        self.status.setText(
            f"{len(self._groups)} productos con contenido DSON · {count:,} archivos DUF/DSF registrados."
            + (f" Límite de {_MAX_ITEMS:,} archivos alcanzado." if truncated else "")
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

        restored = self._restore_tree_state()
        if self.filter_edit.text().strip():
            self._apply_filter()
        elif not restored and self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0))

    @staticmethod
    def _tree_node_key(item: QTreeWidgetItem) -> tuple[Any, ...] | None:
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data:
            return None
        kind = data[0]
        if kind == "product":
            return ("product", str(data[1]))
        if kind == "folder":
            return ("folder", str(data[2]), str(data[1]).casefold())
        if kind == "file":
            return ("file", str(data[2]), str(data[1]).casefold())
        return None

    def _capture_tree_state(self) -> None:
        if self.tree.topLevelItemCount() == 0:
            return
        expanded: set[tuple[Any, ...]] = set()

        def walk(node: QTreeWidgetItem) -> None:
            key = self._tree_node_key(node)
            if key is not None and node.isExpanded():
                expanded.add(key)
            for idx in range(node.childCount()):
                walk(node.child(idx))

        for idx in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(idx))

        current_chain: list[tuple[Any, ...]] = []
        cursor = self.tree.currentItem()
        while cursor is not None:
            key = self._tree_node_key(cursor)
            if key is not None:
                current_chain.append(key)
            cursor = cursor.parent()

        self._saved_tree_state = {
            "expanded": expanded,
            "current_chain": current_chain,
            "scroll": self.tree.verticalScrollBar().value(),
        }

    def _restore_tree_state(self) -> bool:
        state = self._saved_tree_state
        self._saved_tree_state = None
        if not state:
            return False
        expanded: set[tuple[Any, ...]] = state.get("expanded", set())
        current_chain: list[tuple[Any, ...]] = state.get("current_chain", [])
        nodes_by_key: dict[tuple[Any, ...], QTreeWidgetItem] = {}

        def walk(node: QTreeWidgetItem) -> None:
            key = self._tree_node_key(node)
            if key is not None:
                nodes_by_key[key] = node
                if key in expanded:
                    node.setExpanded(True)
            for idx in range(node.childCount()):
                walk(node.child(idx))

        for idx in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(idx))

        selected_item = None
        for key in current_chain:
            if key in nodes_by_key:
                selected_item = nodes_by_key[key]
                break
        if selected_item is not None:
            self.tree.setCurrentItem(selected_item)
        scroll = int(state.get("scroll", 0))
        if scroll > 0:
            self.tree.verticalScrollBar().setValue(scroll)
        return selected_item is not None or bool(expanded)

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

    def _collect_selection_targets(self) -> tuple[str | None, str, list[str], bool]:
        """Devuelve `(product_key, product_name, rutas_relativas, mezcla_productos)`."""
        if self.library is None:
            return None, "", [], False
        library_root = self.library.resolve()
        selected_items = self.tree.selectedItems()
        if not selected_items:
            return None, "", [], False

        product_keys: dict[str, str] = {}
        relatives: list[str] = []
        seen_fold: set[str] = set()

        def collect_leaf_files(node: QTreeWidgetItem) -> None:
            data = node.data(0, Qt.ItemDataRole.UserRole)
            if not data:
                return
            kind = data[0]
            if kind == "file":
                _, path_text, prod_key, prod_name = data
                product_keys[str(prod_key)] = str(prod_name)
                try:
                    rel = Path(str(path_text)).resolve().relative_to(library_root).as_posix()
                except (OSError, ValueError):
                    return
                fold = rel.casefold()
                if fold not in seen_fold:
                    seen_fold.add(fold)
                    relatives.append(rel)
            elif kind == "folder":
                _, _rel_folder, prod_key, prod_name = data
                product_keys[str(prod_key)] = str(prod_name)
                for idx in range(node.childCount()):
                    collect_leaf_files(node.child(idx))

        for item in selected_items:
            data = item.data(0, Qt.ItemDataRole.UserRole)
            if not data or data[0] == "product":
                continue
            collect_leaf_files(item)

        if len(product_keys) > 1:
            return None, "", relatives, True
        if not product_keys:
            return None, "", [], False
        key, name = next(iter(product_keys.items()))
        return key, name, relatives, False

    def _update_delete_button(self) -> None:
        self._update_restore_button()
        self._update_preview_daz_button()
        if (
            self.library is None
            or not self.library.is_dir()
            or self._task is not None
            or self._plan_task is not None
        ):
            self.delete_button.setEnabled(False)
            return
        product_key, _name, relatives, mixed = self._collect_selection_targets()
        has_quarantinable = any(is_quarantinable_daz_path(rel) for rel in relatives)
        self.delete_button.setEnabled(
            bool(product_key) and not mixed and has_quarantinable
        )

    def _on_delete_clicked(self) -> None:
        if self.library is None or self._task is not None or self._plan_task is not None:
            return
        product_key, product_name, relatives, mixed = self._collect_selection_targets()
        if mixed:
            QMessageBox.information(
                self,
                "Selección de varios productos",
                "Selecciona archivos o carpetas de un solo producto a la vez para enviarlos a cuarentena.",
            )
            return
        if not product_key or not relatives:
            return
        self.status.setText(
            f"Analizando dependencias de {len(relatives)} archivo(s) de «{product_name}» en toda la biblioteca…"
        )
        self.progress.setRange(0, 0)
        self.scan_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        task = _PlanTask(self.library, product_key, relatives, list(self._products))
        self._plan_task = task
        task.signals.finished.connect(self._plan_finished)
        self._pool.start(task)

    def _plan_finished(self, plan: Any, error: Any) -> None:
        self._plan_task = None
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.scan_button.setEnabled(
            self.library is not None and self.library.is_dir() and self._task is None
        )
        self._update_delete_button()
        if error is not None or not isinstance(plan, dict):
            self.status.setText(f"No se pudo analizar las dependencias: {error}")
            QMessageBox.warning(
                self,
                "Error al analizar dependencias",
                f"No se pudo completar el análisis de dependencias:\n{error}",
            )
            return
        self.status.setText(
            f"Análisis completado: {len(plan.get('primary_files', []))} archivo(s) listos, "
            f"{len(plan.get('blocked', []))} protegido(s)."
        )
        dialog = _QuarantinePlanDialog(plan, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        selected_rels = dialog.selected_relatives()
        if not selected_rels:
            return
        if self._quarantine_callback is not None:
            self._quarantine_callback(
                str(plan["product_key"]),
                str(plan["product_name"]),
                selected_rels,
            )

    def _show_selected(self) -> None:
        self._update_delete_button()
        selected_items = self.tree.selectedItems()
        if len(selected_items) > 1:
            _apply_preview_visual(self.preview, None, max_size=168)
            self.preview.setText("Selección múltiple")
            product_key, product_name, relatives, mixed = self._collect_selection_targets()
            if mixed:
                self.detail_text.setPlainText(
                    f"Elementos seleccionados: {len(selected_items)}\n\n"
                    "La selección incluye varios productos a la vez.\n"
                    "Para usar «Eliminar…» selecciona archivos o carpetas de un único producto."
                )
                return
            quarantinable = sum(1 for rel in relatives if is_quarantinable_daz_path(rel))
            morphs_count = sum(1 for rel in relatives if is_daz_morph_path(rel))
            protected = len(relatives) - quarantinable
            self.detail_text.setPlainText(
                f"Producto: {product_name or 'Sin producto'}\n"
                f"Elementos seleccionados en el árbol: {len(selected_items)}\n"
                f"Archivos DSON incluidos: {len(relatives)}\n"
                f"  • Eliminables a cuarentena: {quarantinable}"
                + (f" (incluye {morphs_count} morph(s))" if morphs_count else "")
                + "\n"
                f"  • Protegidos (geometrías/texturas en data/ o Runtime/): {protected}\n\n"
                + (
                    "Pulsa «Eliminar…» para comprobar dependencias (incluidas fórmulas ERC) "
                    "en todos tus productos registrados y revisar qué se enviará a Cuarentena."
                    if quarantinable and product_key
                    else "Todos los archivos seleccionados son recursos protegidos de data/ o Runtime/."
                )
            )
            return
        item = self.tree.currentItem()
        selected = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        _apply_preview_visual(self.preview, None, max_size=168)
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
            if is_daz_morph_path(relative_folder):
                zone = (
                    "Morphs en data/ (se pueden enviar a cuarentena con «Eliminar…»; "
                    "no se deben mover ni renombrar)"
                )
            elif is_protected_daz_path(relative_folder):
                zone = "Ruta protegida (data/ o Runtime/ — no se debe mover ni renombrar)"
            else:
                zone = "Carpeta modificable"
            self.detail_text.setPlainText(
                f"Producto: {product_name}\n"
                f"Carpeta: {relative_folder}\n"
                f"Zona DAZ: {zone}\n\n"
                "Selecciona un archivo DUF o DSF para consultar sus datos, dependencias y miniatura."
            )
            return
        _, path_text, _product_key, product_name = selected
        path = Path(str(path_text))
        relative_display = str(path)
        if self.library is not None:
            try:
                relative_display = path.resolve().relative_to(self.library.resolve()).as_posix()
            except (OSError, ValueError):
                relative_display = str(path)
        protected_asset = is_protected_daz_path(relative_display)
        try:
            data = read_dson(path)
            summary = dson_summary(data)
            presentation = dson_presentation(data)
            preview_img = find_dson_preview_image(path, self.library, data=data)
            _apply_preview_visual(
                self.preview,
                preview_img,
                colors=presentation["colors"],
                max_size=168,
                is_morph=is_daz_morph_path(relative_display),
            )
            resolved_refs = (
                resolve_dson_references(self.library, summary["references"])
                if self.library is not None
                else []
            )
            exists_count = sum(1 for item in resolved_refs if item["status"] == "exists")
            missing_count = sum(1 for item in resolved_refs if item["status"] == "missing")
            external_count = sum(1 for item in resolved_refs if item["status"] == "external")
            protected_refs = sum(1 for item in resolved_refs if item["protected"])
            info = data.get("asset_info", {})
            label = (
                (info.get("label", "") if isinstance(info, dict) else "")
                or presentation["label"]
            )
            safe = lambda value: html.escape(str(value))
            if is_daz_morph_path(relative_display):
                zone_label = "Morph DAZ en data/…/Morphs/ (eliminable a cuarentena)"
            elif protected_asset:
                zone_label = "Ruta protegida (data/ o Runtime/ — solo lectura)"
            else:
                zone_label = "Modificable (contenido de usuario)"
            dep_parts = [
                f"{exists_count} en biblioteca",
                f"{protected_refs} protegidas",
                f"{missing_count} ausentes",
            ]
            if external_count:
                dep_parts.append(f"{external_count} externas")
            lines = [
                f"<b>Producto:</b> {safe(product_name)}",
                f"<b>{safe(label or path.stem)}</b>",
                f"<b>Archivo:</b> {safe(path.name)}",
                f"<b>Tipo:</b> {path.suffix[1:].upper()}",
                f"<b>Zona DAZ:</b> {safe(zone_label)}",
                f"<b>Tamaño:</b> {self._human_size(path.stat().st_size)}",
                f"<b>Identificador:</b> {safe(summary['id'] or 'No indicado')}",
                f"<b>Tipo de asset:</b> {safe(summary['type'] or 'No indicado')}",
                f"<b>Colaborador:</b> {safe(summary['contributor'] or 'No indicado')}",
                f"<b>Revisión:</b> {safe(summary['revision'] or 'No indicada')}",
                f"<b>Dependencias resueltas:</b> {' · '.join(dep_parts)}",
                f"<b>Ruta relativa:</b><br>{safe(relative_display)}",
            ]
            if summary["description"]:
                lines.append(f"<b>Descripción:</b><br>{safe(summary['description'])}")
            if resolved_refs:
                formatted_refs: list[str] = []
                for ref in resolved_refs[:60]:
                    if ref["status"] == "exists":
                        tag = "[OK · protegida]" if ref["protected"] else "[OK]"
                    elif ref["status"] == "missing":
                        tag = "[AUSENTE · protegida]" if ref["protected"] else "[AUSENTE]"
                    else:
                        tag = "[EXTERNA]"
                    target_text = ref["relative"] or ref["raw"]
                    formatted_refs.append(f"{tag} {safe(target_text)}")
                lines.append("<br><b>Referencias:</b><br>" + "<br>".join(formatted_refs))
            elif summary["references"]:
                lines.append("<br><b>Referencias:</b><br>" + "<br>".join(
                    html.escape(str(value)) for value in summary["references"][:60]
                ))
            self.detail_text.setHtml("<br>".join(lines))
        except (DsonReadError, OSError, ValueError, TypeError) as exc:
            self.detail_text.setPlainText(
                f"Producto: {product_name}\nArchivo: {path}\n\n"
                f"No se pudo interpretar su contenido DSON:\n{exc}"
            )
