"""Pruebas de la GUI PySide6 de gestión de assets."""
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, QThread, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QGroupBox, QLabel, QPushButton, QWidget

from core import manager as dm
from ui.asset_customization import AssetCustomizationWidget
from ui.qt_main_window import (
    DazManagerWindow,
    SettingsDialog,
    InteractiveButton,
    LUCIDE_ICON_PATHS,
    LUCIDE_TAB_ICONS,
    RotatingSettingsButton,
    _cached_crc32_file,
    _changed_unregistered_paths,
    _build_daz_content_library_script,
    _build_daz_content_library_refresh_script,
    _build_daz_preview_script,
    _infer_daz_figure_hints,
    _content_library_target,
    _content_library_refresh_note,
    _extract_daz_content_folders,
    _refresh_daz_content_library,
    _daz_instance_args,
    _lucide_icon,
    _lucide_pixmap,
    _new_unregistered_paths,
    _zip_destination_conflicts,
    crc32_file,
    guess_name,
)


class QtMainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_original_five_workflows_are_present(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("People", "data", "Runtime"):
                (root / name).mkdir()
            window = DazManagerWindow(library=root, persist_library=False)
            try:
                self.assertEqual(window.tabs.count(), 6)
                self.assertEqual(
                    [window.tabs.tabText(i) for i in range(window.tabs.count())],
                    ["Instalar ZIP", "Detección manual", "Productos", "Cuarentena", "Texturas", "Personalizar"],
                )
                self.assertIsNotNone(window.install_button)
                self.assertIsNotNone(window.zone)
                self.assertIsNotNone(window.new_tree)
                self.assertIsNotNone(window.prod_tree)
                self.assertIsNotNone(window.q_tree)
                self.assertIsNotNone(window.tex_tree)
                self.assertIsNotNone(window.settings_button)
                self.assertFalse(window.settings_button.icon().isNull())
                self.assertFalse(window.tabs.isMovable())
            finally:
                window.close()


    def test_customization_preserves_registered_product_subfolders_and_filters_recursively(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            root_preset = library / "People" / "Product A" / "00_Apply.duf"
            pose = library / "People" / "Product A" / "Poses" / "Pose.duf"
            alternate = library / "People" / "Product A" / "Poses" / "Alternate.dsf"
            unregistered = library / "People" / "Loose" / "Untracked.duf"
            pose.parent.mkdir(parents=True)
            unregistered.parent.mkdir(parents=True)
            root_preset.write_text('{"asset_info":{"label":"Apply All"}}', encoding="utf-8")
            pose.write_text('{"asset_info":{"label":"Registered Pose"}}', encoding="utf-8")
            alternate.write_text("{}", encoding="utf-8")
            unregistered.write_text('{"asset_info":{"label":"Untracked Pose"}}', encoding="utf-8")

            widget = AssetCustomizationWidget(library)
            try:
                widget.set_products([{
                    "key": "product-a",
                    "name": "Commercial Product A",
                    "rows": [
                        ("People/Product A/00_Apply.duf", root_preset.stat().st_size, "present"),
                        ("People/Product A/Poses/Pose.duf", pose.stat().st_size, "present"),
                        ("People/Product A/Poses/Alternate.dsf", alternate.stat().st_size, "present"),
                    ],
                }])
                self.assertEqual(len(widget._products), 1)
                self.assertEqual(widget._products[0]["name"], "Commercial Product A")
                widget.scan()
                self.assertTrue(widget._pool.waitForDone(5000))
                self.app.processEvents()

                self.assertEqual(widget.tree.topLevelItemCount(), 1)
                product = widget.tree.topLevelItem(0)
                self.assertEqual(product.text(0), "Commercial Product A")
                self.assertEqual(product.childCount(), 1)

                people = product.child(0)
                self.assertEqual(people.text(0), "People")
                self.assertEqual(people.childCount(), 1)
                product_folder = people.child(0)
                self.assertEqual(product_folder.text(0), "Product A")
                # Las subcarpetas aparecen antes que los archivos del mismo nivel.
                self.assertEqual(
                    [product_folder.child(i).text(0) for i in range(product_folder.childCount())],
                    ["Poses", "00_Apply.duf"],
                )
                poses = product_folder.child(0)
                self.assertEqual(poses.text(0), "Poses")
                self.assertEqual(
                    [poses.child(i).text(0) for i in range(poses.childCount())],
                    ["Alternate.dsf", "Pose.duf"],
                )
                self.assertFalse(product.isExpanded())
                self.assertFalse(people.isExpanded())
                self.assertFalse(product_folder.isExpanded())
                self.assertFalse(poses.isExpanded())

                widget.filter_edit.setText("Pose.duf")
                self.app.processEvents()
                self.assertFalse(product.isHidden())
                self.assertFalse(people.isHidden())
                self.assertFalse(product_folder.isHidden())
                self.assertFalse(poses.isHidden())
                self.assertTrue(product_folder.child(1).isHidden())
                self.assertFalse(poses.child(1).isHidden())
                self.assertTrue(poses.child(0).isHidden())
                self.assertTrue(product.isExpanded())
                self.assertTrue(people.isExpanded())
                self.assertTrue(product_folder.isExpanded())
                self.assertTrue(poses.isExpanded())

                widget.filter_edit.clear()
                self.app.processEvents()
                self.assertFalse(product.isExpanded())
            finally:
                widget.close()

    def test_customization_has_no_entries_without_product_registry(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            loose = library / "People" / "Loose.duf"
            loose.parent.mkdir(parents=True)
            loose.write_text("{}", encoding="utf-8")
            widget = AssetCustomizationWidget(library)
            try:
                widget.set_products([])
                self.assertEqual(widget.tree.topLevelItemCount(), 0)
                self.assertEqual(widget.scan_button.text(), "Recargar")
                # El botón ya no depende de haber pasado antes por Productos.
                self.assertTrue(widget.scan_button.isEnabled())
                self.assertIn("No hay productos registrados", widget.status.text())
            finally:
                widget.close()

    def test_customization_reserves_future_operations_section(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            widget = AssetCustomizationWidget(Path(folder))
            try:
                self.assertIsInstance(widget.delete_button, InteractiveButton)
                self.assertEqual(widget.delete_button.text(), "Eliminar…")
                self.assertFalse(widget.delete_button.isEnabled())
                self.assertIsInstance(widget.restore_button, InteractiveButton)
                self.assertEqual(widget.restore_button.text(), "Restaurar…")
                self.assertFalse(widget.restore_button.isEnabled())
                widget.set_restore_callback(lambda: None)
                widget.set_restore_count(2)
                self.assertEqual(widget.restore_button.text(), "Restaurar… (2)")
                self.assertTrue(widget.restore_button.isEnabled())
                self.assertEqual(
                    [button.text() for button in widget.future_buttons],
                    ["Renombrar…", "Mover…", "Categorías…"],
                )
                self.assertTrue(all(isinstance(b, InteractiveButton) for b in widget.future_buttons))
                self.assertTrue(all(not b.isEnabled() for b in widget.future_buttons))
                boxes = widget.findChildren(QGroupBox)
                self.assertTrue(any("Operaciones de personalización" in box.title() for box in boxes))
            finally:
                widget.close()

    def _wait_for_customization(self, window: DazManagerWindow, timeout: float = 5.0) -> None:
        widget = window.customization_tab
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if (
                not window.busy
                and widget._task is None
                and widget._loaded_signature is not None
            ):
                self.app.processEvents()
                return
            time.sleep(0.01)
        self.app.processEvents()

    def test_customization_autoloads_and_reloads_after_product_changes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            first = library / "People" / "Product A" / "A.duf"
            second = library / "People" / "Product B" / "B.duf"
            for path in (first, second):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{"asset_info":{"label":"Test"}}', encoding="utf-8")
            products = {
                "product-a": {
                    "nombre": "Product A",
                    "nombre_comercial": "Product A",
                    "fecha": "2026-12-01 10:00",
                    "estado": "conservado",
                    "archivos": ["People/Product A/A.duf"],
                },
            }
            window = DazManagerWindow(library=library, persist_library=False)
            try:
                with patch.object(dm, "load_products", side_effect=lambda: products):
                    window.tabs.setCurrentWidget(window.customization_tab)
                    self._wait_for_customization(window)
                    widget = window.customization_tab
                    self.assertEqual(widget.tree.topLevelItemCount(), 1)
                    self.assertEqual(widget.scan_button.text(), "Recargar")
                    self.assertTrue(widget.scan_button.isEnabled())

                    products["product-b"] = {
                        "nombre": "Product B",
                        "nombre_comercial": "Product B",
                        "fecha": "2026-12-02 10:00",
                        "estado": "conservado",
                        "archivos": ["People/Product B/B.duf"],
                    }
                    window.refresh_products()
                    self._wait_for_customization(window)
                    names = [
                        widget.tree.topLevelItem(i).text(0)
                        for i in range(widget.tree.topLevelItemCount())
                    ]
                    self.assertEqual(names, ["Product A", "Product B"])

                    with patch.object(window, "refresh_products") as refresh:
                        widget.scan_button.click()
                    refresh.assert_called_once_with(rescan_customization=True)
            finally:
                self._wait_for_idle(window)
                window.close()

    def test_customization_shows_limit_warning_when_max_items_reached(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            files = [
                library / "People" / "ProdA" / "A1.duf",
                library / "People" / "ProdA" / "A2.duf",
                library / "People" / "ProdB" / "B1.duf",
            ]
            for path in files:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{"asset_info":{"label":"Item"}}', encoding="utf-8")

            widget = AssetCustomizationWidget(library)
            try:
                widget.set_products([
                    {
                        "key": "prod-a",
                        "name": "Producto A",
                        "rows": [
                            ("People/ProdA/A1.duf", 10, "ok"),
                            ("People/ProdA/A2.duf", 10, "ok"),
                        ],
                    },
                    {
                        "key": "prod-b",
                        "name": "Producto B",
                        "rows": [("People/ProdB/B1.duf", 10, "ok")],
                    },
                ])
                with patch("ui.asset_customization._MAX_ITEMS", 2):
                    widget.scan()
                    deadline = time.monotonic() + 5.0
                    while widget._task is not None and time.monotonic() < deadline:
                        self.app.processEvents()
                        time.sleep(0.01)
                    self.app.processEvents()
                self.assertFalse(widget.limit_warning.isHidden())
                self.assertIn("1 archivos", widget.limit_warning.text())
                self.assertIn("1 producto(s)", widget.limit_warning.text())
            finally:
                widget.close()

    def test_customization_shows_thumbnail_zone_and_resolved_dependencies(self) -> None:
        from PySide6.QtGui import QColor, QImage

        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            geom = library / "data" / "Artist" / "Item.dsf"
            preset = library / "People" / "Genesis 9" / "Item.duf"
            thumb = library / "People" / "Genesis 9" / "Item.duf.png"
            geom.parent.mkdir(parents=True, exist_ok=True)
            preset.parent.mkdir(parents=True, exist_ok=True)
            geom.write_text('{"asset_info":{"id":"/data/Artist/Item.dsf"}}', encoding="utf-8")
            preset.write_text(
                json.dumps({
                    "asset_info": {"id": "/People/Genesis%209/Item.duf", "label": "Item Preset"},
                    "scene": {
                        "nodes": [{"url": "/data/Artist/Item.dsf#geo"}],
                        "materials": [{"url": "/Runtime/Textures/Artist/missing.jpg"}],
                    },
                }),
                encoding="utf-8",
            )
            image = QImage(16, 16, QImage.Format.Format_RGBA8888)
            image.fill(QColor("#cba6f7"))
            self.assertTrue(image.save(str(thumb), "PNG"))

            widget = AssetCustomizationWidget(library)
            try:
                widget.set_products([
                    {
                        "key": "prod-item",
                        "name": "Producto Item",
                        "rows": [
                            ("People/Genesis 9/Item.duf", 100, "ok"),
                            ("data/Artist/Item.dsf", 50, "ok"),
                        ],
                    }
                ])
                widget.scan()
                deadline = time.monotonic() + 5.0
                while widget._task is not None and time.monotonic() < deadline:
                    self.app.processEvents()
                    time.sleep(0.01)
                self.app.processEvents()

                product_item = widget.tree.topLevelItem(0)
                people_folder = product_item.child(1)
                g9_folder = people_folder.child(0)
                file_item = g9_folder.child(0)
                widget.tree.setCurrentItem(people_folder)
                self.app.processEvents()
                self.assertIn("Carpeta modificable", widget.detail_text.toPlainText())

                widget.tree.setCurrentItem(file_item)
                self.app.processEvents()
                self.assertFalse(widget.preview.pixmap().isNull())
                detail = widget.detail_text.toPlainText()
                self.assertIn("Modificable (contenido de usuario)", detail)
                self.assertIn("1 en biblioteca", detail)
                self.assertIn("1 ausentes", detail)
                self.assertIn("[OK · protegida] data/Artist/Item.dsf", detail)
                self.assertIn("[AUSENTE · protegida] Runtime/Textures/Artist/missing.jpg", detail)

                other = Path(folder) / "other-lib"
                other.mkdir()
                widget.set_library(other)
                self.assertEqual(widget.tree.topLevelItemCount(), 0)
                self.assertTrue(widget.limit_warning.isHidden())
                self.assertIn("Biblioteca cambiada", widget.status.text())
            finally:
                widget.close()

    def test_customization_delete_button_handles_selection_and_plan_dialog(self) -> None:
        from PySide6.QtWidgets import QDialog
        from ui.asset_customization import _QuarantinePlanDialog

        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            files_content = {
                "People/G8F/Pack/ItemA.duf": json.dumps({
                    "asset_info": {"id": "/People/G8F/Pack/ItemA.duf"},
                    "scene": {"nodes": [{"url": "/data/Artist/Pack/ItemA.dsf#geo"}]},
                }),
                "People/G8F/Pack/ItemA.duf.png": "png",
                "data/Artist/Pack/ItemA.dsf": json.dumps({
                    "asset_info": {"id": "/data/Artist/Pack/ItemA.dsf"},
                }),
            }
            for rel, content in files_content.items():
                path = library / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")

            received: list[tuple[str, str, list[str]]] = []
            widget = AssetCustomizationWidget(library)
            widget.set_quarantine_callback(
                lambda key, name, rels: received.append((key, name, rels))
            )
            try:
                widget.set_products([
                    {
                        "key": "pack-1",
                        "name": "Pack 1",
                        "rows": [
                            ("People/G8F/Pack/ItemA.duf", 100, "ok"),
                            ("People/G8F/Pack/ItemA.duf.png", 20, "ok"),
                            ("data/Artist/Pack/ItemA.dsf", 80, "ok"),
                        ],
                    }
                ])
                widget.scan()
                deadline = time.monotonic() + 5.0
                while widget._task is not None and time.monotonic() < deadline:
                    self.app.processEvents()
                    time.sleep(0.01)
                self.app.processEvents()

                root = widget.tree.topLevelItem(0)
                data_folder = root.child(0)
                people_folder = root.child(1)
                widget.tree.setCurrentItem(data_folder)
                self.app.processEvents()
                self.assertFalse(widget.delete_button.isEnabled())

                widget.tree.setCurrentItem(people_folder)
                self.app.processEvents()
                self.assertTrue(widget.delete_button.isEnabled())

                def accept_with_orphans(dialog_self: _QuarantinePlanDialog) -> int:
                    self.assertIsNotNone(dialog_self.include_orphans_checkbox)
                    dialog_self.include_orphans_checkbox.setChecked(True)
                    return int(QDialog.DialogCode.Accepted)

                with patch.object(_QuarantinePlanDialog, "exec", accept_with_orphans):
                    widget.delete_button.click()
                    deadline = time.monotonic() + 5.0
                    while widget._plan_task is not None and time.monotonic() < deadline:
                        self.app.processEvents()
                        time.sleep(0.01)
                    self.app.processEvents()

                self.assertEqual(len(received), 1)
                key, name, rels = received[0]
                self.assertEqual((key, name), ("pack-1", "Pack 1"))
                self.assertEqual(
                    set(rels),
                    {
                        "People/G8F/Pack/ItemA.duf",
                        "People/G8F/Pack/ItemA.duf.png",
                        "data/Artist/Pack/ItemA.dsf",
                    },
                )
            finally:
                widget.close()

    def test_catppuccin_mocha_palette_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "People").mkdir()
            window = DazManagerWindow(library=root, persist_library=False)
            try:
                stylesheet = window.styleSheet()
                self.assertIn("#1e1e2e", stylesheet)
                self.assertIn("#181825", stylesheet)
                self.assertIn("#cdd6f4", stylesheet)
                self.assertIn("#cba6f7", stylesheet)
                self.assertNotIn("#282a36", stylesheet)
            finally:
                window.close()

    def test_lucide_tab_icons_render_without_external_assets(self) -> None:
        expected = {
            "Instalar ZIP": "package-open",
            "Detección manual": "scan-search",
            "Productos": "boxes",
            "Cuarentena": "archive",
            "Texturas": "image",
            "Personalizar": "layers",
        }
        self.assertEqual(LUCIDE_TAB_ICONS, expected)
        for icon_name in expected.values():
            with self.subTest(icon=icon_name):
                self.assertFalse(_lucide_icon(icon_name, "#cba6f7").isNull())

    def test_settings_icon_uses_official_lucide_geometry(self) -> None:
        # Regresión: el path de `settings` había sido dibujado a mano y se veía
        # como un hexágono deformado, no como el engranaje oficial de Lucide.
        markup = LUCIDE_ICON_PATHS["settings"]
        self.assertTrue(markup.startswith('<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0'))
        self.assertEqual(markup.count("<path"), 1)
        self.assertIn('<circle cx="12" cy="12" r="3" />', markup)

    def test_settings_icon_renders_with_fixed_canvas_and_sixfold_symmetry(self) -> None:
        def alpha(rotation: float) -> list[int]:
            pixmap = _lucide_pixmap("settings", "#89dceb", 18, rotation)
            self.assertFalse(pixmap.isNull())
            # El lienzo lógico no crece al rotar: el icono no se encoge.
            self.assertEqual(pixmap.deviceIndependentSize().toSize(), QSize(18, 18))
            image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
            return [(image.pixel(x, y) >> 24) & 0xFF for y in range(image.height()) for x in range(image.width())]

        base = alpha(0.0)
        self.assertGreater(sum(base), 0)

        def difference(other: list[int]) -> int:
            return sum(abs(a - b) for a, b in zip(base, other))

        # El engranaje oficial tiene seis dientes: 60° coincide con 0°, 45° no.
        self.assertLess(difference(alpha(60.0)), difference(alpha(45.0)) // 4)

    def test_settings_button_keeps_icon_size_while_rotating(self) -> None:
        button = RotatingSettingsButton("", icon_name="settings", color="#89dceb", size=18)
        for rotation in (0.0, 22.5, 45.0, 0.0):
            button.setRotation(rotation)
            self.assertFalse(button.icon().isNull())
            self.assertEqual(button.iconSize(), QSize(18, 18))
            self.assertEqual(button.rotation, rotation)

    def test_window_initialisation_does_not_change_library_files(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "People").mkdir()
            (root / "data").mkdir()
            (root / "Runtime").mkdir()
            marker = root / "People" / "Keep.duf"
            marker.write_text("{}", encoding="utf-8")

            window = DazManagerWindow(library=root, persist_library=False)
            try:
                self.assertEqual(window.lib, root)
                self.assertTrue(marker.exists())
                self.assertEqual(marker.read_text(encoding="utf-8"), "{}")
            finally:
                window.close()

    def _wait_for_idle(self, window: DazManagerWindow, timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while window.busy and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.app.processEvents()

    def test_buttons_use_contextual_hand_cursor(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                buttons = window.findChildren(InteractiveButton)
                self.assertTrue(buttons)
                self.assertEqual(
                    len(buttons),
                    len(window.findChildren(QPushButton)),
                    "Todos los botones de la ventana deben usar el cursor contextual",
                )

                button = window.install_button
                button.setEnabled(True)
                self.app.sendEvent(button, QEvent(QEvent.Type.Enter))
                self.assertEqual(button.cursor().shape(), Qt.CursorShape.PointingHandCursor)

                button.setEnabled(False)
                self.app.sendEvent(button, QEvent(QEvent.Type.Enter))
                self.assertEqual(button.cursor().shape(), Qt.CursorShape.ArrowCursor)

                self.app.sendEvent(button, QEvent(QEvent.Type.Leave))
                self.assertEqual(button.cursor().shape(), Qt.CursorShape.ArrowCursor)
            finally:
                window.close()

    def test_install_button_invokes_install_action(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            window = DazManagerWindow(library=root, persist_library=False)
            try:
                window.zip_plan = [{
                    "counts": {"new": 1, "same": 0, "diff": 0},
                    "rows": [("People/Test/Test.duf", 2, "new")],
                    "name": "Test",
                    "path": str(root / "Test.zip"),
                    "entries": {},
                    "meta": {},
                }]
                window.refresh_buttons()
                self.assertTrue(window.install_button.isEnabled())
                with (
                    patch.object(window, "confirm", return_value=True),
                    patch.object(window, "run_bg") as run_bg,
                ):
                    window.install_button.click()
                    run_bg.assert_called_once()
            finally:
                window.close()

    def test_install_action_uses_transactional_manager_api(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            window = DazManagerWindow(library=root, persist_library=False)
            result = {
                "instalacion_id": "a" * 32,
                "nombre": "Test",
                "escritos": ["People/Test/Test.duf"],
                "identicos": [],
                "omitidos": [],
                "reemplazados": [],
                "errores": [],
                "reducidas": 0,
                "ahorro": 0,
                "tam": 2,
                "manifest": str(root / "manifest.json"),
            }
            window.zip_plan = [{
                "counts": {"new": 1, "same": 0, "diff": 0},
                "rows": [("People/Test/Test.duf", 2, "new")],
                "name": "Test",
                "path": str(root / "Test.zip"),
                "entries": {"People/Test/Test.duf": "Content/People/Test/Test.duf"},
                "meta": {"zip_nombre": "Test.zip", "global_id": "global-id"},
            }]
            try:
                with (
                    patch.object(window, "confirm", return_value=True),
                    patch.object(window, "run_bg", side_effect=lambda work, _done, *_args: work()),
                    patch.object(dm, "install_package_transaction", return_value=result) as transaction,
                ):
                    window.on_install()

                transaction.assert_called_once()
                args, kwargs = transaction.call_args
                self.assertEqual(args[0], root)
                self.assertEqual(
                    args[2],
                    [("People/Test/Test.duf", "Content/People/Test/Test.duf", "new")],
                )
                self.assertFalse(kwargs["overwrite"])
                self.assertEqual(kwargs["extra"]["global_id"], "global-id")
            finally:
                window.close()

    def test_product_tab_removal_quarantines_even_an_accepted_asset(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            window = DazManagerWindow(library=root, persist_library=False)
            products = {
                "Test": {
                    "nombre": "Test",
                    "estado": "conservado",
                    "instalacion_id": "b" * 32,
                    "archivos": ["People/Test/Test.duf"],
                }
            }
            rollback_result = {
                "restaurados": [],
                "eliminados": [],
                "cuarentena": ["People/Test/Test.duf"],
                "compartidos": [],
                "conflictos": [],
            }
            try:
                with (
                    patch.object(window, "root_of", return_value="Test"),
                    patch.object(window, "confirm", return_value=True),
                    patch.object(window, "daz_ok", return_value=True),
                    patch.object(dm, "load_products", return_value=products),
                    patch.object(window, "info"),
                    patch.object(window, "refresh_products"),
                    patch(
                        "ui.qt_main_window._refresh_daz_content_library",
                        return_value=("refreshed", ""),
                    ) as refresh_library,
                    patch.object(dm, "rollback_installation", return_value=rollback_result) as rollback,
                    patch.object(
                        window, "run_bg",
                        side_effect=lambda work, done, *_args: done(work()),
                    ),
                ):
                    window.on_prod_remove()

                rollback.assert_called_once_with(
                    root,
                    "b" * 32,
                    remove_product_record=True,
                    quarantine_new_files=True,
                )
                refresh_library.assert_called_once_with(root)
            finally:
                window.close()


    def test_identical_zip_disables_install_button_and_explains_why(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            window = DazManagerWindow(library=root, persist_library=False)
            try:
                window.zip_plan = [{
                    "path": str(root / "AlreadyInstalled.zip"),
                    "name": "Already Installed",
                    "meta": {"nombre": "Already Installed"},
                    "dims": [],
                    "rows": [("People/Test/Test.duf", 2, "same")],
                    "entries": {},
                    "counts": {"new": 0, "same": 5233, "diff": 0},
                }]
                window._render_zip()
                window.refresh_buttons()

                self.assertFalse(window.install_button.isEnabled())
                self.assertIn("ya está instalado", window.zip_info.text().casefold())
                self.assertIn("QPushButton#AccentButton:disabled", window.styleSheet())
                self.assertIn("ya existen iguales", window.install_button.toolTip().casefold())

                with patch.object(window, "info") as show_info:
                    window.on_install()
                    show_info.assert_called_once()
                    self.assertEqual(show_info.call_args.args[0], "Nada que instalar")
            finally:
                window.close()

    def test_zip_analysis_skips_texture_header_reads_in_original_mode(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            library = root / "library"
            library.mkdir()
            archive = root / "sample.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("Content/People/Test/Test.duf", "{}")

            window = DazManagerWindow(library=library, persist_library=False)
            try:
                with patch.object(window, "_save_cfg"):
                    window.tex_radios[0].setChecked(True)
                with (
                    patch.object(dm, "load_products", return_value={}),
                    patch.object(dm, "zip_texture_dims") as texture_dims,
                ):
                    window.load_zips([str(archive)])
                    self._wait_for_idle(window)
                    self.assertFalse(window.busy)
                    texture_dims.assert_not_called()
                    self.assertEqual(len(window.zip_plan), 1)
                    self.assertTrue(window.install_button.isEnabled())
            finally:
                if window.busy:
                    window.thread_pool.waitForDone(5000)
                    window.set_busy(False)
                window.close()

    def test_crc_cache_reuses_digest_until_file_changes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cached.bin"
            path.write_bytes(b"first")
            cache: dict[str, list[int]] = {}
            dirty: set[str] = set()
            with patch("ui.qt_main_window.crc32_file", return_value=123) as digest:
                first_stat = os.stat(path)
                self.assertEqual(_cached_crc32_file(path, first_stat, cache, dirty), 123)
                self.assertEqual(_cached_crc32_file(path, first_stat, cache, dirty), 123)
                self.assertEqual(digest.call_count, 1)

                path.write_bytes(b"second-content")
                second_stat = os.stat(path)
                self.assertEqual(_cached_crc32_file(path, second_stat, cache, dirty), 123)
                self.assertEqual(digest.call_count, 2)
            self.assertEqual(len(dirty), 1)

    def test_background_worker_finishes_on_gui_thread(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            window = DazManagerWindow(library=root, persist_library=False)
            results: list[int] = []
            callback_threads = []
            try:
                window.run_bg(
                    lambda: 42,
                    lambda value: (
                        results.append(value),
                        callback_threads.append(QThread.currentThread()),
                    ),
                )
                self._wait_for_idle(window)
                self.assertFalse(window.busy, "El trabajo en segundo plano no terminó")
                self.assertEqual(results, [42])
                self.assertEqual(callback_threads, [self.app.thread()])
                self.assertIsNone(window._active_worker)
            finally:
                if window.busy:
                    window.thread_pool.waitForDone(5000)
                    window.set_busy(False)
                window.close()

    def test_startup_checks_do_not_walk_quarantine_contents(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            library = root / "library"
            library.mkdir()
            quarantine = root / "quarantine"
            recent = quarantine / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_recent")
            recent.mkdir(parents=True)
            (recent / "placeholder.bin").write_bytes(b"x")

            window = DazManagerWindow(library=library, persist_library=False)
            try:
                with (
                    patch.object(dm, "QUARANTINE", quarantine),
                    patch.object(dm, "load_products", return_value={}),
                    patch.object(
                        dm,
                        "dir_stats",
                        side_effect=AssertionError("El inicio no debe recorrer la cuarentena"),
                    ),
                    patch.object(window, "_cfg_int", side_effect=lambda _key, default: default),
                ):
                    window._startup_checks()
                    self._wait_for_idle(window)
                    self.assertFalse(window.busy, "La comprobación inicial no terminó")
            finally:
                if window.busy:
                    window.thread_pool.waitForDone(5000)
                    window.set_busy(False)
                window.close()

    def test_saved_tab_order_keeps_each_page_attached_to_its_label(self) -> None:
        saved_order = [
            "Instalar ZIP",
            "Texturas",
            "Personalizar",
            "Detección manual",
            "Cuarentena",
            "Productos",
        ]
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(dm, "load_config", return_value={"tab_order": saved_order}):
                window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                expected_pages = [
                    window.zip_tab,
                    window.textures_tab,
                    window.customization_tab,
                    window.manual_tab,
                    window.quarantine_tab,
                    window.products_tab,
                ]
                self.assertEqual(
                    [window.tabs.tabText(i) for i in range(window.tabs.count())],
                    saved_order,
                )
                self.assertEqual(
                    [window.tabs.widget(i) for i in range(window.tabs.count())],
                    expected_pages,
                    "Restaurar el orden no debe separar las etiquetas de sus páginas.",
                )
                self.assertTrue(window.manual_tab.isAncestorOf(window.new_tree))
                self.assertTrue(window.products_tab.isAncestorOf(window.prod_tree))

                window.tabs.setCurrentWidget(window.manual_tab)
                self.assertIs(window.tabs.currentWidget(), window.manual_tab)
                window.tabs.setCurrentWidget(window.products_tab)
                self.assertIs(window.tabs.currentWidget(), window.products_tab)
            finally:
                self._wait_for_idle(window)
                window.close()

    def test_tabs_are_movable_have_icons_and_keep_handlers_after_reordering(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                self.assertFalse(window.tabs.isMovable())
                self.assertEqual(window.tabs.iconSize().width(), 20)
                self.assertFalse(window.settings_button.icon().isNull())
                window.tabs.setMovable(True)
                self.assertEqual(window.tabs.count(), len(LUCIDE_TAB_ICONS))
                self.assertTrue(
                    all(not window.tabs.tabIcon(i).isNull() for i in range(window.tabs.count()))
                )
                action_buttons = [
                    button for button in window.findChildren(QPushButton)
                    if button is not window.settings_button
                ]
                self.assertTrue(action_buttons)
                self.assertTrue(
                    all(button.icon().isNull() for button in action_buttons),
                    "El engranaje es la única excepción a los botones de acción sin icono.",
                )
                self.assertEqual(
                    {button.sizeHint().height() for button in action_buttons},
                    {34},
                    "Todos los botones de texto deben compartir la misma altura.",
                )
                with patch.object(window, "_save_cfg") as save_cfg:
                    window.tabs.tabBar().moveTab(2, 0)
                    save_cfg.assert_called_once_with(
                        tab_order=[
                            "Productos", "Instalar ZIP", "Detección manual",
                            "Cuarentena", "Texturas", "Personalizar",
                        ]
                    )
                with patch.object(window, "refresh_products") as refresh:
                    window._on_tab(window.tabs.indexOf(window.products_tab))
                    refresh.assert_called_once()
            finally:
                window.close()

    def test_settings_dialog_exposes_preview_and_interface_preferences(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                dialog = SettingsDialog(window, {}, window.lib)
                try:
                    values = dialog.values()
                    self.assertTrue(values["lock_tabs"])
                    self.assertTrue(values["preview_enabled"])
                    self.assertEqual(values["preview_delay_ms"], 2000)
                    self.assertEqual(dialog.preview_delay.minimum(), 0.5)
                    self.assertEqual(dialog.preview_delay.maximum(), 5.0)
                    self.assertEqual(dialog.close_button.text(), "×")
                    self.assertEqual(values["preview_size"], 280)
                    self.assertEqual(values["preview_resolution"], 512)
                    self.assertEqual(values["preview_quality"], 85)
                    self.assertEqual(values["preview_cache_limit_mb"], 32)
                    self.assertEqual(values["preview_switch_behavior"], "keep_previous")
                    self.assertEqual(values["dias_cuarentena"], 30)
                    self.assertTrue(values["warn_old_quarantine"])
                    self.assertTrue(values["show_install_summary"])
                    self.assertGreaterEqual(dialog.pages.count(), 5)
                finally:
                    dialog.close()
            finally:
                window.close()

    def test_library_path_and_change_button_live_in_settings(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            window = DazManagerWindow(library=library, persist_library=False)
            try:
                self.assertFalse(hasattr(window, "lib_label"))
                self.assertFalse(hasattr(window, "change_library_button"))
                dialog = SettingsDialog(window, {}, window.lib)
                try:
                    self.assertEqual(dialog.categories.item(0).text(), "Biblioteca")
                    self.assertEqual(dialog.library_path_label.text(), str(library))
                    self.assertEqual(dialog.change_library_button.text(), "Cambiar…")
                finally:
                    dialog.close()
            finally:
                window.close()

    def test_settings_change_library_updates_dialog_and_window(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = root / "first"
            second = root / "second"
            data_dir = root / "manager-data"
            first.mkdir()
            second.mkdir()
            with (
                patch.object(dm, "DATA_DIR", data_dir),
                patch.object(dm, "CONFIG", data_dir / "config.json"),
                patch.object(dm, "LIBRARY_DATA_DIR", data_dir),
                patch.object(dm, "BASELINE", data_dir / "base.json"),
                patch.object(dm, "PRODUCTS", data_dir / "productos"),
                patch.object(dm, "QUARANTINE", data_dir / "cuarentena"),
                patch.object(dm, "INSTALLATIONS", data_dir / "instalaciones"),
                patch.object(dm, "ASSET_DATABASE", data_dir / "AssetDatabase"),
                patch.object(dm, "PENDING", data_dir / "carpetas_pendientes.json"),
            ):
                window = DazManagerWindow(library=first, persist_library=False)
                try:
                    dialog = SettingsDialog(
                        window, {}, window.lib, on_change_library=window.on_change_lib
                    )
                    try:
                        with (
                            patch.object(window, "_ask_library", return_value=second),
                            patch.object(window, "confirm", return_value=True),
                        ):
                            dialog.change_library_button.click()
                        self.assertEqual(window.lib, second)
                        self.assertEqual(dialog.library_path_label.text(), str(second))
                    finally:
                        dialog.close()
                finally:
                    self._wait_for_idle(window)
                    window.close()

    def test_settings_dialog_uses_larger_text_and_uniform_buttons(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.show()
                self.app.processEvents()
                self.assertEqual(window.settings_button.size(), QSize(42, 40))
                dialog = SettingsDialog(window, {}, window.lib)
                try:
                    dialog.setGeometry(dialog._target_geometry())
                    dialog.show()
                    self.app.processEvents()
                    self.assertGreaterEqual(dialog.categories.font().pointSizeF(), 10.5)
                    self.assertGreaterEqual(dialog.categories.sizeHintForRow(0), 28)
                    first_page = dialog.pages.widget(0)
                    title = next(
                        label for label in first_page.findChildren(QLabel)
                        if label.objectName() == "TitleLabel"
                    )
                    hint = next(
                        label for label in first_page.findChildren(QLabel)
                        if label.objectName() == "HintLabel"
                    )
                    self.assertGreaterEqual(title.font().pointSizeF(), 12.0)
                    self.assertGreaterEqual(hint.font().pointSizeF(), 10.0)
                    self.assertEqual(
                        {button.sizeHint().height() for button in dialog.findChildren(QPushButton)},
                        {34},
                    )
                    self.assertEqual(dialog.close_button.size(), QSize(34, 34))
                finally:
                    dialog.close()
            finally:
                window.close()

    def test_refresh_current_refreshes_every_tab(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.pillow = True
                window.zip_paths = ["/tmp/a.zip"]

                def select(widget: QWidget) -> None:
                    window.tabs.blockSignals(True)
                    window.tabs.setCurrentWidget(widget)
                    window.tabs.blockSignals(False)

                select(window.zip_tab)
                with patch.object(window, "load_zips") as load_zips:
                    window._refresh_current()
                    load_zips.assert_called_once_with(["/tmp/a.zip"])

                select(window.manual_tab)
                with patch.object(window, "on_detect") as on_detect:
                    window._refresh_current()
                    on_detect.assert_called_once_with()

                select(window.products_tab)
                with patch.object(window, "refresh_products") as refresh_products:
                    window._refresh_current()
                    refresh_products.assert_called_once_with()

                select(window.quarantine_tab)
                with patch.object(window, "refresh_quarantine") as refresh_quarantine:
                    window._refresh_current()
                    refresh_quarantine.assert_called_once_with()

                select(window.textures_tab)
                with patch.object(window, "on_tex_scan") as on_tex_scan:
                    window._refresh_current()
                    on_tex_scan.assert_called_once_with()

                select(window.customization_tab)
                with patch.object(window, "refresh_products") as refresh_products:
                    window._refresh_current()
                    refresh_products.assert_called_once_with(rescan_customization=True)
            finally:
                window.close()

    def test_settings_popover_stays_inside_main_window_with_50px_margin(self) -> None:
        class FakeScreen:
            def availableGeometry(self):
                return QRect(0, 0, 1920, 1080)

        screen = FakeScreen()
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.resize(800, 600)
                window.show()
                self.app.processEvents()
                with patch.object(QApplication, "screenAt", return_value=screen):
                    for position in (QPoint(0, 100), QPoint(960, 100)):
                        window.move(position)
                        self.app.processEvents()
                        dialog = SettingsDialog(window, {}, window.lib)
                        try:
                            target = dialog._target_geometry()
                            parent_rect = QRect(
                                window.mapToGlobal(QPoint(0, 0)), window.size()
                            )
                            expected = parent_rect.adjusted(50, 50, -50, -50)
                            expected = expected.intersected(screen.availableGeometry())
                            self.assertEqual(target, expected)
                            self.assertGreaterEqual(target.left(), parent_rect.left() + 50)
                            self.assertGreaterEqual(target.top(), parent_rect.top() + 50)
                            self.assertLessEqual(target.right(), parent_rect.right() - 50)
                            self.assertLessEqual(target.bottom(), parent_rect.bottom() - 50)
                        finally:
                            dialog.close()
            finally:
                window.close()

    def test_settings_popover_clamps_to_visible_area_when_window_is_partly_offscreen(self) -> None:
        class FakeScreen:
            def availableGeometry(self):
                return QRect(0, 0, 1920, 1080)

        screen = FakeScreen()
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.resize(800, 600)
                window.move(-300, 100)
                window.show()
                self.app.processEvents()
                with patch.object(QApplication, "screenAt", return_value=screen):
                    dialog = SettingsDialog(window, {}, window.lib)
                    try:
                        target = dialog._target_geometry()
                        parent_rect = QRect(
                            window.mapToGlobal(QPoint(0, 0)), window.size()
                        )
                        inset = parent_rect.adjusted(50, 50, -50, -50)
                        self.assertEqual(
                            target, inset.intersected(screen.availableGeometry())
                        )
                        self.assertTrue(parent_rect.intersects(target))
                        self.assertTrue(screen.availableGeometry().contains(target))
                    finally:
                        dialog.close()
            finally:
                window.close()

    def test_settings_popover_uses_monitor_of_window_on_second_display(self) -> None:
        class FakeScreen:
            def availableGeometry(self):
                return QRect(1920, 0, 1920, 1080)

        second_screen = FakeScreen()
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.resize(800, 600)
                window.move(2100, 100)
                window.show()
                self.app.processEvents()
                with patch.object(QApplication, "screenAt", return_value=second_screen):
                    dialog = SettingsDialog(window, {}, window.lib)
                    try:
                        target = dialog._target_geometry()
                        parent_rect = QRect(
                            window.mapToGlobal(QPoint(0, 0)), window.size()
                        )
                        expected = parent_rect.adjusted(50, 50, -50, -50)
                        self.assertEqual(target, expected)
                        self.assertTrue(second_screen.availableGeometry().contains(target))
                    finally:
                        dialog.close()
            finally:
                window.close()

    def test_settings_popover_shrinks_and_scrolls_for_small_parent_window(self) -> None:
        class FakeScreen:
            def availableGeometry(self):
                return QRect(0, 0, 1920, 1080)

        screen = FakeScreen()
        parent = QWidget()
        parent.resize(460, 360)
        parent.move(100, 100)
        parent.show()
        self.app.processEvents()
        try:
            with patch.object(QApplication, "screenAt", return_value=screen):
                dialog = SettingsDialog(parent, {}, None)
                try:
                    target = dialog._target_geometry()
                    self.assertEqual(target.width(), parent.width() - 100)
                    self.assertEqual(target.height(), parent.height() - 100)
                    dialog._prepare_target_geometry(target)
                    self.assertEqual(
                        dialog.minimumSize(), QSize(target.width(), target.height())
                    )
                    self.assertIsNotNone(dialog.body_scroll_area.widget())
                    self.assertTrue(dialog.body_scroll_area.widgetResizable())
                finally:
                    dialog.close()
        finally:
            parent.close()

    def test_settings_popover_follows_parent_move_and_resize(self) -> None:
        class FakeScreen:
            def availableGeometry(self):
                return QRect(0, 0, 1920, 1080)

        screen = FakeScreen()
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.resize(800, 600)
                window.move(100, 100)
                window.show()
                self.app.processEvents()
                with patch.object(QApplication, "screenAt", return_value=screen):
                    dialog = SettingsDialog(window, {}, window.lib)
                    dialog.setGeometry(dialog._target_geometry())
                    dialog.show()
                    self.app.installEventFilter(dialog)
                    dialog._event_filter_installed = True
                    try:
                        window.move(300, 150)
                        dialog.eventFilter(window, QEvent(QEvent.Type.Move))
                        self.app.processEvents()
                        self.assertEqual(dialog.geometry(), dialog._target_geometry())

                        window.resize(700, 500)
                        dialog.eventFilter(window, QEvent(QEvent.Type.Resize))
                        self.app.processEvents()
                        self.assertEqual(dialog.geometry(), dialog._target_geometry())
                    finally:
                        dialog._remove_outside_click_filter()
                        dialog.close()
            finally:
                window.close()

    def test_settings_popover_only_closes_for_global_click_outside(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.show()
                self.app.processEvents()
                dialog = SettingsDialog(window, {}, window.lib)
                dialog.setGeometry(100, 100, 620, 480)
                dialog.show()
                self.app.processEvents()
                child = dialog.close_button
                local = QPointF(5.0, 5.0)
                inside = QPointF(child.mapToGlobal(QPoint(5, 5)))
                inside_event = QMouseEvent(
                    QEvent.Type.MouseButtonPress, local, local, inside,
                    Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                )
                with patch.object(dialog, "reject") as reject:
                    dialog.eventFilter(child, inside_event)
                    reject.assert_not_called()

                outside_event = QMouseEvent(
                    QEvent.Type.MouseButtonPress, local, local, QPointF(-20.0, -20.0),
                    Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                )
                with patch.object(dialog, "reject") as reject:
                    dialog.eventFilter(window, outside_event)
                    reject.assert_called_once()

                deactivate = QEvent(QEvent.Type.ApplicationDeactivate)
                with patch.object(dialog, "reject") as reject:
                    dialog.eventFilter(window, deactivate)
                    reject.assert_called_once()
                dialog.close()
            finally:
                window.close()

    def test_settings_gear_rotates_one_tooth_clockwise_and_returns(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window._animate_settings_button(True)
                self.assertEqual(window._settings_button_animation.endValue(), 60.0)
                self.assertEqual(window.settings_button.iconSize(), QSize(24, 24))
                self.assertEqual(window.settings_button.size(), QSize(42, 40))
                window._animate_settings_button(False)
                self.assertEqual(window._settings_button_animation.endValue(), 0.0)
            finally:
                window.close()

    def test_manual_product_preview_is_compressed_and_does_not_change_source(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                source = Path(folder) / "large-source.png"
                image = QImage(640, 480, QImage.Format.Format_RGB32)
                image.fill(QColor("#89b4fa"))
                self.assertTrue(image.save(str(source), "PNG"))
                source_bytes = source.read_bytes()
                saved = window._write_product_preview(
                    "internal-product", {"asset_record_id": "stable-asset-record"}, source
                )
                self.assertTrue(saved.is_file())
                self.assertEqual(saved.suffix, ".jpg")
                self.assertEqual(saved.parent.name, "previews")
                self.assertEqual(saved.parent.parent, dm.LIBRARY_DATA_DIR)
                self.assertEqual(source.read_bytes(), source_bytes)
                preview = QImage(str(saved))
                self.assertFalse(preview.isNull())
                self.assertEqual(preview.width(), 512)
                self.assertEqual(preview.height(), 512)
                self.assertLess(saved.stat().st_size, 30000)
            finally:
                window.close()

    def test_product_preview_hover_uses_configured_delay(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.fill_tree(
                    window.prod_tree,
                    [{
                        "key": "product-key",
                        "name": "Product Preview Test",
                        "rows": [("People/Artist/Asset.duf", 12, "present")],
                        "summary": "en prueba",
                        "meta": {"preview_identity": "asset-preview-test"},
                    }],
                )
                item = window.prod_tree.topLevelItem(0)
                window._schedule_product_preview(item)
                self.assertEqual(window._preview_timer.interval(), window.preview_delay_ms)
                self.assertEqual(window._hover_preview_identity, "asset-preview-test")
                window._cancel_product_preview()
                self.assertIsNone(window._hover_preview_item)
            finally:
                window.close()

    def test_product_preview_switch_behavior_can_be_selected(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.fill_tree(
                    window.prod_tree,
                    [
                        {"key": "first", "name": "First", "rows": [], "meta": {"preview_identity": "first-preview"}},
                        {"key": "second", "name": "Second", "rows": [], "meta": {"preview_identity": "second-preview"}},
                    ],
                )
                first = window.prod_tree.topLevelItem(0)
                second = window.prod_tree.topLevelItem(1)
                window._visible_preview_identity = "first-preview"
                window._preview_popup.show()
                window._preview_popup.setWindowOpacity(1.0)

                window.preview_switch_behavior = "keep_previous"
                with patch.object(window, "_animate_product_preview") as animate:
                    window._schedule_product_preview(second)
                    animate.assert_not_called()
                self.assertEqual(window._visible_preview_identity, "first-preview")
                self.assertEqual(window._hover_preview_identity, "second-preview")
                window._cancel_product_preview()

                window._visible_preview_identity = "first-preview"
                window._preview_popup.show()
                window.preview_switch_behavior = "hide_previous"
                with patch.object(window, "_animate_product_preview") as animate:
                    window._schedule_product_preview(second)
                    animate.assert_called_once_with(False)
                self.assertEqual(window._hover_preview_identity, "second-preview")
                window._cancel_product_preview()
            finally:
                window.close()

    def test_preview_settings_allow_half_second_minimum_and_both_switch_modes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                dialog = SettingsDialog(window, {
                    "preview_delay_ms": 500,
                    "preview_switch_behavior": "hide_previous",
                }, window.lib)
                try:
                    values = dialog.values()
                    self.assertEqual(values["preview_delay_ms"], 500)
                    self.assertEqual(values["preview_switch_behavior"], "hide_previous")
                    dialog.preview_delay.setValue(0.5)
                    self.assertEqual(dialog.values()["preview_delay_ms"], 500)
                    dialog.preview_delay.setValue(5.0)
                    self.assertEqual(dialog.values()["preview_delay_ms"], 5000)
                    dialog.preview_switch_behavior.setCurrentIndex(
                        dialog.preview_switch_behavior.findData("keep_previous")
                    )
                    self.assertEqual(dialog.values()["preview_switch_behavior"], "keep_previous")
                finally:
                    dialog.close()
            finally:
                window.close()

    def test_preview_popup_position_tracks_cursor_coordinates(self) -> None:
        from PySide6.QtCore import QPoint

        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.show()
                window._preview_popup.show()
                window._preview_cursor_global = QPoint(100, 100)
                window._position_product_preview()
                first = window._preview_popup.pos()
                window._preview_cursor_global = QPoint(160, 160)
                window._position_product_preview()
                second = window._preview_popup.pos()
                self.assertNotEqual(first, second)
            finally:
                window.close()

    def test_product_tree_items_are_collapsed_until_opened_manually(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.fill_tree(
                    window.prod_tree,
                    [{
                        "key": "product-id",
                        "name": "Commercial Product",
                        "rows": [("People/Artist/Asset.duf", 12, "present")],
                        "summary": "en prueba",
                    }],
                )
                root = window.prod_tree.topLevelItem(0)
                self.assertEqual(root.text(0), "Commercial Product")
                self.assertFalse(root.isExpanded())
                self.assertGreater(root.childCount(), 0)
                self.assertFalse(root.child(0).isExpanded())
            finally:
                window.close()

    def test_product_list_uses_commercial_names_and_prioritizes_trial_state(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            support = library / "Runtime" / "Support" / "DAZ_3D_12345_Internal_Name.dsx"
            support.parent.mkdir(parents=True)
            support.write_text(
                '<Metadata><Product VALUE="Commercial DSX"/></Metadata>',
                encoding="utf-8",
            )
            window = DazManagerWindow(library=library, persist_library=False)
            products = {
                "old-dsx-record": {
                    "nombre": "old-dsx-record",
                    "fecha": "2026-11-30 10:00",
                    "estado": None,
                    "archivos": ["Runtime/Support/DAZ_3D_12345_Internal_Name.dsx"],
                },
                "legacy-record": {
                    "nombre": "legacy-record", "nombre_comercial": "Commercial Legacy",
                    "fecha": "2026-12-01 10:00", "estado": None, "archivos": [],
                },
                "accepted-record": {
                    "nombre": "accepted-record", "nombre_comercial": "Commercial Accepted",
                    "fecha": "2026-12-02 10:00", "estado": "conservado", "archivos": [],
                },
                "trial-record": {
                    "nombre": "trial-record", "nombre_comercial": "Commercial Trial",
                    "fecha": "2026-12-03 10:00", "estado": "prueba", "archivos": [],
                },
            }
            try:
                with (
                    patch.object(dm, "load_products", return_value=products),
                    patch.object(
                        window, "run_bg",
                        side_effect=lambda work, done, *_args: done(work()),
                    ),
                ):
                    window.refresh_products()
                roots = [
                    window.prod_tree.topLevelItem(i)
                    for i in range(window.prod_tree.topLevelItemCount())
                ]
                self.assertEqual(
                    [root.text(0) for root in roots],
                    [
                        "Commercial Trial",
                        "Commercial Accepted",
                        "Commercial DSX",
                        "Commercial Legacy",
                    ],
                )
                self.assertEqual(
                    roots[0].data(0, Qt.ItemDataRole.UserRole),
                    "trial-record",
                )
            finally:
                window.close()

    def test_guess_name_uses_commercial_value_from_support_dsx(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            support = library / "Runtime" / "Support" / "DAZ_3D_12345_Internal_Name.dsx"
            support.parent.mkdir(parents=True)
            support.write_text(
                '<Metadata><Product VALUE="Commercial Product Name"/></Metadata>',
                encoding="utf-8",
            )
            self.assertEqual(
                guess_name(["Runtime/Support/DAZ_3D_12345_Internal_Name.dsx"], library),
                "Commercial Product Name",
            )

    def test_helper_functions(self) -> None:
        self.assertEqual(
            guess_name(["Runtime/Support/DAZ_3D_12345_Product.dsx"]),
            "Product",
        )
        self.assertIsNone(guess_name(["People/Genesis 9/Poses/Pose.duf"]))

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.bin"
            path.write_bytes(b"Daz Manager")
            self.assertGreater(crc32_file(path), 0)


    def test_manual_detection_ignores_files_owned_by_registered_assets(self) -> None:
        current = {
            "people/test/managed.duf": ("People/Test/Managed.duf", 10, 1),
            "people/test/manual.duf": ("People/Test/Manual.duf", 20, 2),
        }
        new = _new_unregistered_paths(
            current,
            {},
            {"people/test/managed.duf": ["Managed Asset"]},
        )
        self.assertEqual(new, ["People/Test/Manual.duf"])

    def test_manual_detection_calls_registry_filter_before_showing_new_files(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            window = DazManagerWindow(library=library, persist_library=False)
            current = {
                "people/test/managed.duf": ("People/Test/Managed.duf", 10, 1),
                "people/test/manual.duf": ("People/Test/Manual.duf", 20, 2),
            }
            try:
                with (
                    patch.object(dm, "load_baseline", return_value={}),
                    patch.object(dm, "scan", return_value=current),
                    patch.object(
                        dm, "registered_asset_path_owners",
                        return_value={"people/test/managed.duf": ["Managed Asset"]},
                    ),
                    patch.object(
                        window, "run_bg",
                        side_effect=lambda work, done, _message: done(work()),
                    ),
                ):
                    window.on_detect()
                self.assertEqual(
                    window.pending["new"],
                    ["People/Test/Manual.duf"],
                )
            finally:
                window.close()

    def test_manual_detection_does_not_fold_managed_file_changes_into_baseline(self) -> None:
        current = {
            "people/test/managed.duf": ("People/Test/Managed.duf", 10, 2),
            "people/test/manual.duf": ("People/Test/Manual.duf", 20, 2),
        }
        baseline = {
            "people/test/managed.duf": ("People/Test/Managed.duf", 10, 1),
            "people/test/manual.duf": ("People/Test/Manual.duf", 20, 1),
        }
        changed = _changed_unregistered_paths(
            current,
            baseline,
            {"people/test/managed.duf": ["Managed Asset"]},
        )
        self.assertEqual(changed, ["People/Test/Manual.duf"])

    def test_multiple_zip_selection_reports_case_insensitive_destination_conflicts(self) -> None:
        conflicts = _zip_destination_conflicts([
            {
                "name": "Package A",
                "rows": [
                    ("People/Genesis 8 Female/Figure.duf", 10, "new"),
                    ("Runtime/Textures/A.jpg", 20, "new"),
                ],
            },
            {
                "name": "Package B",
                "rows": [
                    ("people/genesis 8 female/figure.DUF", 10, "new"),
                    ("Runtime/Textures/B.jpg", 30, "new"),
                ],
            },
        ])
        self.assertEqual(
            conflicts,
            [(
                "people/genesis 8 female/figure.duf",
                ["Package A", "Package B"],
            )],
        )

    def test_duplicate_destination_is_detected_when_commercial_names_match(self) -> None:
        conflicts = _zip_destination_conflicts([
            {
                "name": "Same Commercial Name",
                "path": "C:/Downloads/package-one.zip",
                "rows": [("People/Test/Figure.duf", 10, "new")],
            },
            {
                "name": "Same Commercial Name",
                "path": "C:/Downloads/package-two.zip",
                "rows": [("People/Test/Figure.duf", 10, "new")],
            },
        ])
        self.assertEqual(len(conflicts), 1)
        self.assertIn("package-one.zip", conflicts[0][1][0])
        self.assertIn("package-two.zip", conflicts[0][1][1])


    def test_content_library_target_opens_the_native_asset_folder(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            asset = library / "People" / "Characters" / "Test Asset" / "Actor.duf"
            asset.parent.mkdir(parents=True)
            asset.write_text("{}", encoding="utf-8")
            self.assertEqual(
                _content_library_target(library, ["People/Characters/Test Asset/Actor.duf"]),
                ("native", "People/Characters/Test Asset"),
            )

    def test_content_library_target_opens_poser_runtime_library_folder(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            asset = library / "Runtime" / "Libraries" / "Character" / "Test" / "Figure.cr2"
            asset.parent.mkdir(parents=True)
            asset.write_text("figure", encoding="utf-8")
            self.assertEqual(
                _content_library_target(library, ["Runtime/Libraries/Character/Test/Figure.cr2"]),
                ("poser", "Character/Test"),
            )

    def test_content_library_target_does_not_open_support_only_assets(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            support = library / "Runtime" / "Textures" / "Test.jpg"
            support.parent.mkdir(parents=True)
            support.write_bytes(b"texture")
            self.assertIsNone(
                _content_library_target(library, ["Runtime/Textures/Test.jpg"])
            )

    def test_content_library_script_refreshes_and_navigates_without_file_browser(self) -> None:
        library = r"C:\Users\Public\Documents\My DAZ 3D Library"
        script = _build_daz_content_library_script(
            "native", "People/Characters/Test", library
        )
        self.assertIn("oContentMgr.refresh(false)", script)
        self.assertIn("getNumContentDirectories()", script)
        self.assertIn("getContentDirectoryPath(n)", script)
        self.assertIn("oPane.browseToIDPath(aIdPath)", script)
        self.assertIn("oPane.updateContainer(aIdPath)", script)
        self.assertIn("oPaneMgr.showPane(oPane)", script)
        self.assertIn("My DAZ 3D Library", script)
        self.assertNotIn("showInNativeBrowser", script)
        poser_script = _build_daz_content_library_script(
            "poser", "Character/Test", library
        )
        self.assertIn("getNumPoserDirectories()", poser_script)
        self.assertIn('"Runtime/Libraries/" + "Character/Test"', poser_script)
        self.assertIn("getPoserDirID()", poser_script)

    def test_content_library_script_rejects_unsafe_paths_and_unknown_modes(self) -> None:
        with self.assertRaises(ValueError):
            _build_daz_content_library_script("native", "../outside", r"C:\My Library")
        with self.assertRaises(ValueError):
            _build_daz_content_library_script("unknown", "People/Test", r"C:\My Library")


    def test_content_library_refresh_script_updates_folder_containers(self) -> None:
        script = _build_daz_content_library_refresh_script()
        self.assertIn("oContentMgr.refresh(false)", script)
        self.assertIn("oAssetMgr.updateFolderBasedContainers()", script)

        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            pose_dir = library / "People" / "Genesis 8 Female" / "Poses" / "Pack"
            pose_dir.mkdir(parents=True)
            targets = _extract_daz_content_folders(
                library,
                [
                    "People/Genesis 8 Female/Poses/Pack/Pose1.duf",
                    "People/Genesis 8 Female/Poses/Pack/Pose2.duf",
                    "data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Body.dsf",
                ],
            )
            self.assertEqual(targets, [("native", "People/Genesis 8 Female/Poses/Pack")])
            selective_script = _build_daz_content_library_refresh_script(library, targets)
            self.assertIn("oPane.updateContainer(aIdPath)", selective_script)
            self.assertIn("People/Genesis 8 Female/Poses/Pack", selective_script)

            morph_preview = _build_daz_preview_script(
                library / "data/DAZ 3D/Genesis 8/Female/Morphs/Pack/Morph.dsf",
                is_morph=True,
                modifier_names=["FBMTest"],
                desired_value=1.0,
            )
            self.assertIn("FBMTest", morph_preview)
            self.assertIn("selectBestFigure", morph_preview)
            self.assertIn("genesis 8 female", morph_preview)
            self.assertIn("oProp.setValue(nNext)", morph_preview)

            pose_preview = _build_daz_preview_script(
                library / "People/Genesis 8 Female/Poses/Pose.duf", is_morph=False
            )
            self.assertIn("selectBestFigure", pose_preview)
            self.assertIn("oContentMgr.openFile(", pose_preview)
            self.assertIn("genesis 8 female", _infer_daz_figure_hints("data/DAZ 3D/Genesis 8/Female/Morphs/A.dsf"))
        self.assertNotIn("browseToNativeFolder", script)

    def test_content_library_refresh_skips_when_daz_is_closed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            with (
                patch(
                    "ui.qt_main_window._find_daz_studio_launch_target",
                    return_value=(None, [], ""),
                ),
                patch("ui.qt_main_window.subprocess.Popen") as launch,
            ):
                result = _refresh_daz_content_library(folder)
                data_result = _refresh_daz_content_library(
                    folder, ["data/DAZ 3D/Genesis 8/Female/Morphs/Pack/Body.dsf"]
                )
        self.assertEqual(result, ("closed", ""))
        self.assertEqual(data_result, ("closed", ""))
        launch.assert_not_called()

    def test_content_library_refresh_reuses_open_daz_instance(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "DAZStudio.exe"
            executable.write_bytes(b"")
            with (
                patch(
                    "ui.qt_main_window._find_daz_studio_launch_target",
                    return_value=(executable, ["-instanceName", "MainInstance"], ""),
                ),
                patch("ui.qt_main_window.subprocess.Popen") as launch,
            ):
                result = _refresh_daz_content_library(folder)
                args, kwargs = launch.call_args
                script_path = Path(args[0][-1])
                script = script_path.read_text(encoding="utf-8")
                script_path.unlink()
        self.assertEqual(result, ("refreshed", ""))
        self.assertEqual(args[0][1:3], ["-instanceName", "MainInstance"])
        self.assertIn("oContentMgr.refresh(false)", script)
        self.assertIn("oAssetMgr.updateFolderBasedContainers()", script)
        self.assertIs(kwargs["stdin"], __import__("subprocess").DEVNULL)

    def test_content_library_refresh_note_is_only_shown_when_relevant(self) -> None:
        self.assertEqual(
            _content_library_refresh_note(("refreshed", "")),
            "Content Library se actualizó en DAZ Studio.",
        )
        self.assertEqual(_content_library_refresh_note(("closed", "")), "")
        self.assertIn(
            "No se pudo actualizar",
            _content_library_refresh_note(("error", "falló")),
        )

    def test_product_refresh_is_deferred_instead_of_showing_busy_dialog(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.busy = True
                with patch.object(window, "info") as info:
                    window.refresh_products()
                self.assertTrue(window._products_refresh_pending)
                info.assert_not_called()
                window.busy = False
                with patch("ui.qt_main_window.QTimer.singleShot") as single_shot:
                    window._flush_pending_products_refresh()
                single_shot.assert_called_once_with(0, window.refresh_products)
                self.assertFalse(window._products_refresh_pending)
            finally:
                window.close()

    def test_duplicate_product_uninstall_is_ignored_while_busy(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            window = DazManagerWindow(library=Path(folder), persist_library=False)
            try:
                window.busy = True
                with (
                    patch.object(window, "info") as info,
                    patch.object(window, "root_of") as root_of,
                ):
                    window.on_prod_remove()
                info.assert_not_called()
                root_of.assert_not_called()
            finally:
                window.busy = False
                window.close()

    def test_daz_instance_name_is_reused_when_launching_script(self) -> None:
        self.assertEqual(
            _daz_instance_args('"DAZStudio.exe" -instanceName Custom_2'),
            ["-instanceName", "Custom_2"],
        )
        self.assertEqual(_daz_instance_args('"DAZStudio.exe"'), [])

    def test_zip_remove_uses_direct_rollback_and_clears_the_zip_list(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            library = root / "library"
            library.mkdir()
            archive = root / "managed.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("People/Test/Managed.duf", b"asset")
            window = DazManagerWindow(library=library, persist_library=False)
            try:
                window.zip_paths = [str(archive)]
                window.zip_plan = [{
                    "path": str(archive),
                    "name": "Managed Product",
                    "rows": [("People/Test/Managed.duf", 5, "same")],
                }]
                rollback_result = {
                    "restaurados": [],
                    "eliminados": ["People/Test/Managed.duf"],
                    "cuarentena": [],
                    "compartidos": [],
                    "conflictos": [],
                }
                with (
                    patch.object(window, "confirm", return_value=True),
                    patch.object(window, "daz_ok", return_value=True),
                    patch.object(window, "info") as info,
                    patch.object(window, "refresh_products"),
                    patch(
                        "ui.qt_main_window._refresh_daz_content_library",
                        return_value=("refreshed", ""),
                    ),
                    patch.object(
                        dm, "find_registered_installations_for_zip",
                        return_value=["managed-installation"],
                    ),
                    patch.object(
                        dm, "rollback_installation", return_value=rollback_result
                    ) as rollback,
                    patch.object(window, "load_zips") as reload_zips,
                    patch.object(
                        window, "run_bg",
                        side_effect=lambda work, done, _message: done(work()),
                    ),
                ):
                    window.on_zip_remove()
                rollback.assert_called_once_with(
                    library, "managed-installation", remove_product_record=True
                )
                reload_zips.assert_not_called()
                self.assertEqual(window.zip_plan, [])
                self.assertEqual(window.zip_paths, [])
                info.assert_called_once()
                self.assertIn("Eliminación directa", info.call_args.args[0])
            finally:
                window.close()


    def test_zip_remove_refuses_to_quarantine_registered_files_without_matching_zip(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            library = root / "library"
            target = library / "People/Test/Managed.duf"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"managed")
            archive = root / "different.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("People/Test/Managed.duf", b"other")
            window = DazManagerWindow(library=library, persist_library=False)
            try:
                window.zip_plan = [{
                    "path": str(archive),
                    "name": "Different Package",
                    "rows": [("People/Test/Managed.duf", 7, "diff")],
                }]
                with (
                    patch.object(window, "info") as info,
                    patch.object(dm, "find_registered_installations_for_zip", return_value=[]),
                    patch.object(
                        dm, "asset_database_path_owners",
                        return_value={"people/test/managed.duf": ["Managed Asset"]},
                    ),
                    patch.object(dm, "quarantine") as quarantine,
                ):
                    window.on_zip_remove()
                info.assert_called_once()
                quarantine.assert_not_called()
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
