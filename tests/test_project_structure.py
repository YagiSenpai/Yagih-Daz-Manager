"""Pruebas básicas de estructura y compatibilidad del motor."""
from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class ProjectStructureTests(unittest.TestCase):
    def test_core_keeps_data_directory_at_project_root(self) -> None:
        manager = importlib.import_module("core.manager")
        self.assertEqual(manager.APP_DIR, ROOT)
        self.assertEqual(manager.DATA_DIR, ROOT / "daz_manager_datos")
        self.assertEqual(manager.CONFIG, ROOT / "daz_manager_datos" / "config.json")

    def test_library_data_scope_starts_at_the_application_data_root(self) -> None:
        manager = importlib.import_module("core.manager")
        self.assertEqual(manager.LIBRARY_DATA_DIR, manager.DATA_DIR)
        self.assertTrue(callable(manager.set_library_context))
        self.assertTrue(callable(manager.pending_installation_recovery))
        self.assertTrue(callable(manager.recover_incomplete_installations))

    def test_core_manager_exposes_primary_api_without_legacy_cli(self) -> None:
        implementation = importlib.import_module("core.manager")

        self.assertTrue(callable(implementation.ensure_dirs))
        self.assertTrue(callable(implementation.install_package_transaction))
        self.assertTrue(callable(implementation.rollback_installation))
        self.assertFalse(hasattr(implementation, "main"))
        self.assertFalse((ROOT / "daz_manager.py").exists())

    def test_core_utility_smoke_check(self) -> None:
        manager = importlib.import_module("core.manager")
        self.assertEqual(manager.human(0), "0 B")
        self.assertEqual(manager.human(1024), "1.0 KB")

    def test_new_clean_repository_includes_license_and_emergency_archive(self) -> None:
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)
        archive = ROOT / "archive" / "original-tkinter"
        self.assertTrue((ROOT / "archive" / "README.md").is_file())
        self.assertTrue((archive / "README.md").is_file())
        readme = (archive / "README.md").read_text(encoding="utf-8").casefold()
        self.assertIn("solo para emergencias", readme)
        self.assertTrue((archive / "daz_manager.py").is_file())
        self.assertFalse((ROOT / "archive" / "stable-baseline").exists())
        self.assertFalse((ROOT / "daz_manager.py").exists())


if __name__ == "__main__":
    unittest.main()
