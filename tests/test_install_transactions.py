"""Pruebas de instalación transaccional, respaldos y reversión."""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from core import manager as dm


class InstallationTransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.library = self.root / "library"
        self.library.mkdir()
        self.data = self.root / "manager-data"
        self.products = self.data / "productos"
        self.installations = self.data / "instalaciones"
        self.baseline = self.data / "base.json"
        self.quarantine = self.data / "cuarentena"
        self.patchers = [
            patch.object(dm, "DATA_DIR", self.data),
            patch.object(dm, "LIBRARY_DATA_DIR", self.data),
            patch.object(dm, "PRODUCTS", self.products),
            patch.object(dm, "INSTALLATIONS", self.installations),
            patch.object(dm, "ASSET_DATABASE", self.data / "AssetDatabase"),
            patch.object(dm, "BASELINE", self.baseline),
            patch.object(dm, "QUARANTINE", self.quarantine),
        ]
        for item in self.patchers:
            item.start()
        dm.ensure_dirs()

    def tearDown(self) -> None:
        for item in reversed(self.patchers):
            item.stop()
        self.temp.cleanup()

    def make_zip(self, files: dict[str, bytes]) -> Path:
        path = self.root / "package.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return path

    def install(self, archive: Path, entries, overwrite=False):
        return dm.install_package_transaction(
            self.library,
            archive,
            entries,
            "Test Product",
            "ZIP: package.zip",
            extra={"global_id": "test-global-id"},
            overwrite=overwrite,
        )

    def manifest(self, installation_id: str) -> dict:
        path = self.installations / installation_id / "manifest.json"
        return json.loads(path.read_text(encoding="utf-8"))


    def test_manually_detected_asset_also_gets_internal_dsx_registry(self) -> None:
        destination = self.library / "People" / "Genesis 8 Female" / "Test.duf"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"manually installed asset")

        name = dm.register_manual_asset(
            self.library,
            "Manual Product",
            ["People/Genesis 8 Female/Test.duf"],
            "instalación detectada",
            extra={"nombre_comercial": "Manual Product"},
        )

        product = dm.load_products()[name]
        installation_id = product["instalacion_id"]
        self.assertEqual(product["asset_record_id"], installation_id)
        self.assertEqual(product["estado"], "conservado")
        asset_dir = self.data / "AssetDatabase" / installation_id
        self.assertTrue((asset_dir / "Manifest.dsx").is_file())
        self.assertTrue((asset_dir / "Supplement.dsx").is_file())
        record = json.loads((asset_dir / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "conservado")
        self.assertEqual(record["files"][0]["rel"], "People/Genesis 8 Female/Test.duf")

        dm.rollback_installation(
            self.library, installation_id, remove_product_record=True
        )
        self.assertFalse(destination.exists())

    def test_new_files_are_registered_as_trial_without_updating_baseline(self) -> None:
        (self.library / "People").mkdir()
        dm.save_baseline(dm.scan(self.library))
        initial_baseline = dm.load_baseline()
        archive = self.make_zip({
            "Content/People/Test/New.duf": b"new asset",
        })

        result = self.install(
            archive,
            [("People/Test/New.duf", "Content/People/Test/New.duf", "new")],
        )

        installed = self.library / "People" / "Test" / "New.duf"
        self.assertEqual(installed.read_bytes(), b"new asset")
        self.assertEqual(dm.load_baseline(), initial_baseline)
        product = dm.load_products()[result["nombre"]]
        self.assertEqual(product["estado"], "prueba")
        self.assertEqual(product["instalacion_id"], result["instalacion_id"])
        self.assertEqual(product["archivos"], ["People/Test/New.duf"])
        record = self.manifest(result["instalacion_id"])
        asset_dir = self.data / "AssetDatabase" / result["instalacion_id"]
        self.assertTrue((asset_dir / "Manifest.dsx").is_file())
        self.assertTrue((asset_dir / "Supplement.dsx").is_file())
        asset_record = json.loads((asset_dir / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(asset_record["generated_by"], "Daz-Manager")
        self.assertEqual(asset_record["status"], "prueba")
        self.assertEqual(asset_record["files"][0]["status"], "installed")
        self.assertEqual(record["status"], "prueba")
        self.assertEqual(record["files"][0]["status"], "installed")
        self.assertEqual(
            record["files"][0]["installed_sha256"],
            hashlib.sha256(b"new asset").hexdigest(),
        )


    def test_asset_database_is_authoritative_for_rollback_file_selection(self) -> None:
        archive = self.make_zip({
            "Content/People/Test/Managed.duf": b"managed file",
        })
        result = self.install(
            archive,
            [("People/Test/Managed.duf", "Content/People/Test/Managed.duf", "new")],
        )
        journal_path = self.installations / result["instalacion_id"] / "manifest.json"
        journal = json.loads(journal_path.read_text(encoding="utf-8"))
        journal["files"][0]["status"] = "omitted"
        journal["files"][0]["installed_sha256"] = "deliberately-stale"
        journal_path.write_text(json.dumps(journal), encoding="utf-8")

        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )

        self.assertFalse((self.library / "People" / "Test" / "Managed.duf").exists())
        self.assertEqual(rollback["eliminados"], ["People/Test/Managed.duf"])
        self.assertFalse(
            (self.data / "AssetDatabase" / result["instalacion_id"]).exists()
        )


    def test_missing_central_record_blocks_managed_asset_deletion(self) -> None:
        archive = self.make_zip({
            "Content/People/Test/Protected.duf": b"managed file",
        })
        result = self.install(
            archive,
            [("People/Test/Protected.duf", "Content/People/Test/Protected.duf", "new")],
        )
        shutil.rmtree(self.data / "AssetDatabase" / result["instalacion_id"])

        with self.assertRaisesRegex(dm.InstallationTransactionError, "Falta el registro central"):
            dm.rollback_installation(
                self.library, result["instalacion_id"], remove_product_record=True
            )

        self.assertEqual(
            (self.library / "People" / "Test" / "Protected.duf").read_bytes(),
            b"managed file",
        )

    def test_replaced_files_have_verified_backup_and_rollback_restores_them(self) -> None:
        destination = self.library / "People" / "Test" / "Existing.duf"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"original content")
        archive = self.make_zip({
            "Content/People/Test/Existing.duf": b"replacement content",
        })

        result = self.install(
            archive,
            [("People/Test/Existing.duf", "Content/People/Test/Existing.duf", "diff")],
            overwrite=True,
        )

        self.assertEqual(destination.read_bytes(), b"replacement content")
        record = self.manifest(result["instalacion_id"])
        file_record = record["files"][0]
        backup = self.installations / result["instalacion_id"] / "backups" / "People" / "Test" / "Existing.duf"
        self.assertEqual(backup.read_bytes(), b"original content")
        self.assertEqual(
            hashlib.sha256(backup.read_bytes()).hexdigest(),
            file_record["original"]["sha256"],
        )
        self.assertEqual(result["reemplazados"], ["People/Test/Existing.duf"])

        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )

        self.assertEqual(destination.read_bytes(), b"original content")
        self.assertEqual(rollback["restaurados"], ["People/Test/Existing.duf"])
        self.assertFalse(dm.load_products())
        self.assertEqual(self.manifest(result["instalacion_id"])["status"], "rolled_back")

    def test_backup_failure_aborts_before_any_library_file_is_written(self) -> None:
        original = self.library / "People" / "Test" / "Existing.duf"
        original.parent.mkdir(parents=True)
        original.write_bytes(b"do not overwrite")
        archive = self.make_zip({
            "Content/People/Test/Existing.duf": b"replacement",
            "Content/People/Test/New.duf": b"new",
        })
        entries = [
            ("People/Test/Existing.duf", "Content/People/Test/Existing.duf", "diff"),
            ("People/Test/New.duf", "Content/People/Test/New.duf", "new"),
        ]

        with patch.object(dm.shutil, "copy2", side_effect=PermissionError("backup denied")):
            with self.assertRaisesRegex(dm.InstallationTransactionError, "revertidos"):
                self.install(archive, entries, overwrite=True)

        self.assertEqual(original.read_bytes(), b"do not overwrite")
        self.assertFalse((self.library / "People" / "Test" / "New.duf").exists())
        self.assertFalse(dm.load_products())

    def test_failure_during_second_commit_rolls_back_first_commit(self) -> None:
        original = self.library / "People" / "Test" / "Existing.duf"
        original.parent.mkdir(parents=True)
        original.write_bytes(b"old")
        archive = self.make_zip({
            "Content/People/Test/Existing.duf": b"new version",
            "Content/People/Test/New.duf": b"new file",
        })
        entries = [
            ("People/Test/Existing.duf", "Content/People/Test/Existing.duf", "diff"),
            ("People/Test/New.duf", "Content/People/Test/New.duf", "new"),
        ]
        real_commit = dm._commit_install_temp
        calls = 0

        def fail_second(tmp, dst):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated disk error")
            return real_commit(tmp, dst)

        with patch.object(dm, "_commit_install_temp", side_effect=fail_second):
            with self.assertRaisesRegex(dm.InstallationTransactionError, "revertidos"):
                self.install(archive, entries, overwrite=True)

        self.assertEqual(original.read_bytes(), b"old")
        self.assertFalse((self.library / "People" / "Test" / "New.duf").exists())
        self.assertFalse(dm.load_products())

    def test_external_modification_is_preserved_and_product_record_remains(self) -> None:
        archive = self.make_zip({
            "Content/People/Test/New.duf": b"installed",
        })
        result = self.install(
            archive,
            [("People/Test/New.duf", "Content/People/Test/New.duf", "new")],
        )
        destination = self.library / "People" / "Test" / "New.duf"
        destination.write_bytes(b"user changed this after install")

        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )

        self.assertEqual(destination.read_bytes(), b"user changed this after install")
        self.assertEqual(len(rollback["conflictos"]), 1)
        self.assertIn(result["nombre"], dm.load_products())
        self.assertEqual(
            self.manifest(result["instalacion_id"])["status"],
            "rollback_incomplete",
        )

    def test_acceptance_updates_baseline_and_uninstall_restores_accepted_state(self) -> None:
        existing = self.library / "People" / "Test" / "Existing.duf"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"old")
        dm.save_baseline(dm.scan(self.library))
        initial_baseline = dm.load_baseline()
        archive = self.make_zip({
            "Content/People/Test/Existing.duf": b"new version",
            "Content/People/Test/New.duf": b"new file",
        })
        result = self.install(
            archive,
            [
                ("People/Test/Existing.duf", "Content/People/Test/Existing.duf", "diff"),
                ("People/Test/New.duf", "Content/People/Test/New.duf", "new"),
            ],
            overwrite=True,
        )

        self.assertEqual(dm.load_baseline(), initial_baseline)
        self.assertTrue(dm.accept_product(self.library, result["nombre"]))
        accepted_baseline = dm.load_baseline()
        self.assertIn("people/test/new.duf", accepted_baseline)
        self.assertEqual(dm.load_products()[result["nombre"]]["estado"], "conservado")

        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )
        restored_baseline = dm.load_baseline()

        self.assertEqual(existing.read_bytes(), b"old")
        self.assertFalse((self.library / "People" / "Test" / "New.duf").exists())
        self.assertNotIn("people/test/new.duf", restored_baseline)
        self.assertEqual(restored_baseline["people/test/existing.duf"][1], len(b"old"))
        self.assertEqual(rollback["restaurados"], ["People/Test/Existing.duf"])
        self.assertFalse(dm.load_products())

    def test_internal_texture_transform_updates_hash_without_changing_trial_baseline(self) -> None:
        archive = self.make_zip({
            "Content/Runtime/Textures/Test/Texture.jpg": b"original texture bytes",
        })
        (self.library / "Runtime").mkdir()
        dm.save_baseline(dm.scan(self.library))
        baseline_before = dm.load_baseline()
        result = self.install(
            archive,
            [("Runtime/Textures/Test/Texture.jpg", "Content/Runtime/Textures/Test/Texture.jpg", "new")],
        )
        destination = self.library / "Runtime" / "Textures" / "Test" / "Texture.jpg"
        destination.write_bytes(b"texture reduced by Daz Manager")

        dm.refresh_baseline(self.library, ["Runtime/Textures/Test/Texture.jpg"])
        dm.sync_installation_hashes(self.library, ["Runtime/Textures/Test/Texture.jpg"])

        self.assertEqual(dm.load_baseline(), baseline_before)
        file_record = self.manifest(result["instalacion_id"])["files"][0]
        expected_hash = hashlib.sha256(destination.read_bytes()).hexdigest()
        self.assertEqual(file_record["installed_sha256"], expected_hash)
        asset_record = json.loads(
            (self.data / "AssetDatabase" / result["instalacion_id"] / "metadata.json")
            .read_text(encoding="utf-8")
        )
        self.assertEqual(asset_record["files"][0]["installed_sha256"], expected_hash)

        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )
        self.assertFalse(destination.exists())
        self.assertFalse(rollback["conflictos"])


    def test_registry_tracks_identical_dependencies_for_shared_file_protection(self) -> None:
        first_zip = self.make_zip({
            "Content/People/Test/Shared.duf": b"shared bytes",
        })
        first = self.install(
            first_zip,
            [("People/Test/Shared.duf", "Content/People/Test/Shared.duf", "new")],
        )
        second_zip = self.make_zip({
            "Content/People/Test/Shared.duf": b"shared bytes",
            "Content/People/Test/Other.duf": b"another asset file",
        })
        second = dm.install_package_transaction(
            self.library,
            second_zip,
            [
                ("People/Test/Shared.duf", "Content/People/Test/Shared.duf", "same"),
                ("People/Test/Other.duf", "Content/People/Test/Other.duf", "new"),
            ],
            "Second Product",
            "ZIP: second.zip",
            extra={"global_id": "second-id"},
        )

        second_record = json.loads(
            (self.data / "AssetDatabase" / second["instalacion_id"] / "metadata.json")
            .read_text(encoding="utf-8")
        )
        shared_entry = next(
            item for item in second_record["files"]
            if item["rel"] == "People/Test/Shared.duf"
        )
        self.assertEqual(shared_entry["status"], "identical")
        self.assertFalse(shared_entry["owned"])

        rollback = dm.rollback_installation(
            self.library, first["instalacion_id"], remove_product_record=True
        )

        shared = self.library / "People" / "Test" / "Shared.duf"
        self.assertEqual(shared.read_bytes(), b"shared bytes")
        self.assertEqual(rollback["compartidos"][0][0], "People/Test/Shared.duf")


    def test_shared_asset_adopts_file_ownership_and_original_backup(self) -> None:
        original = self.library / "People" / "Test" / "Shared.duf"
        original.parent.mkdir(parents=True)
        original.write_bytes(b"pre-existing original")

        first_zip = self.make_zip({
            "Content/People/Test/Shared.duf": b"managed replacement",
        })
        first = self.install(
            first_zip,
            [("People/Test/Shared.duf", "Content/People/Test/Shared.duf", "diff")],
            overwrite=True,
        )
        second_zip = self.make_zip({
            "Content/People/Test/Shared.duf": b"managed replacement",
            "Content/People/Test/Second.duf": b"second product file",
        })
        second = dm.install_package_transaction(
            self.library,
            second_zip,
            [
                ("People/Test/Shared.duf", "Content/People/Test/Shared.duf", "same"),
                ("People/Test/Second.duf", "Content/People/Test/Second.duf", "new"),
            ],
            "Second Product",
            "ZIP: second.zip",
            extra={"global_id": "second-id"},
        )

        first_rollback = dm.rollback_installation(
            self.library, first["instalacion_id"], remove_product_record=True
        )
        self.assertEqual(first_rollback["compartidos"][0][0], "People/Test/Shared.duf")
        self.assertEqual(original.read_bytes(), b"managed replacement")

        second_record_path = (
            self.data / "AssetDatabase" / second["instalacion_id"] / "metadata.json"
        )
        second_record = json.loads(second_record_path.read_text(encoding="utf-8"))
        adopted = next(
            item for item in second_record["files"]
            if item["rel"] == "People/Test/Shared.duf"
        )
        self.assertTrue(adopted["owned"])
        self.assertEqual(adopted["status"], "replaced")
        self.assertEqual(
            adopted["original"]["backup_installation_id"],
            first["instalacion_id"],
        )

        second_rollback = dm.rollback_installation(
            self.library, second["instalacion_id"], remove_product_record=True
        )
        self.assertEqual(original.read_bytes(), b"pre-existing original")
        self.assertIn("People/Test/Shared.duf", second_rollback["restaurados"])

    def test_shared_file_is_preserved_when_uninstalling_one_product(self) -> None:
        archive = self.make_zip({
            "Content/People/Test/Shared.duf": b"shared asset",
        })
        result = self.install(
            archive,
            [("People/Test/Shared.duf", "Content/People/Test/Shared.duf", "new")],
        )
        dm.save_product("Other Product", ["People/Test/Shared.duf"], "manual")

        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )

        shared_file = self.library / "People" / "Test" / "Shared.duf"
        self.assertEqual(shared_file.read_bytes(), b"shared asset")
        # El registro antiguo no tiene AssetDatabase para recibir la propiedad.
        # Se preserva el archivo y el rollback queda incompleto para revisión.
        self.assertEqual(len(rollback["conflictos"]), 1)
        self.assertIn(result["nombre"], dm.load_products())
        self.assertIn("Other Product", dm.load_products())
        self.assertEqual(
            dm._asset_record_for_installation(result["instalacion_id"])["status"],
            "rollback_incomplete",
        )


    def test_manual_registration_rejects_files_already_managed_by_asset_database(self) -> None:
        archive = self.make_zip({"People/Test/Managed.duf": b"managed"})
        result = self.install(
            archive,
            [("People/Test/Managed.duf", "People/Test/Managed.duf", "new")],
        )
        with self.assertRaisesRegex(dm.InstallationTransactionError, "ya pertenece"):
            dm.register_manual_asset(
                self.library, "Duplicate manual registration",
                ["People/Test/Managed.duf"],
            )
        self.assertEqual(
            len(dm._load_asset_records()),
            1,
        )
        self.assertTrue((self.library / "People/Test/Managed.duf").is_file())

    def test_stale_identical_preview_cannot_hide_changed_file(self) -> None:
        destination = self.library / "People/Test/Existing.duf"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"evil")
        archive = self.make_zip({"People/Test/Existing.duf": b"good"})
        with self.assertRaisesRegex(dm.InstallationTransactionError, "cambió o desapareció"):
            self.install(
                archive,
                [("People/Test/Existing.duf", "People/Test/Existing.duf", "same")],
            )
        self.assertEqual(destination.read_bytes(), b"evil")
        self.assertFalse(dm.load_products())

    def test_forget_refuses_to_desynchronize_asset_database(self) -> None:
        archive = self.make_zip({"People/Test/Protected.duf": b"managed"})
        self.install(
            archive,
            [("People/Test/Protected.duf", "People/Test/Protected.duf", "new")],
        )
        with self.assertRaisesRegex(dm.InstallationTransactionError, "AssetDatabase"):
            dm.forget(["People/Test/Protected.duf"])
        self.assertTrue((self.library / "People/Test/Protected.duf").is_file())
        self.assertEqual(len(dm._load_asset_records()), 1)

    def test_registered_installation_can_be_found_by_exact_zip_hash(self) -> None:
        archive = self.make_zip({"People/Test/Find.duf": b"managed"})
        result = self.install(
            archive,
            [("People/Test/Find.duf", "People/Test/Find.duf", "new")],
        )
        self.assertEqual(
            dm.find_registered_installations_for_zip(archive),
            [result["instalacion_id"]],
        )

    def test_exact_zip_hash_finds_legacy_transaction_without_asset_database(self) -> None:
        archive = self.make_zip({"People/Test/LegacyManaged.duf": b"legacy"})
        result = self.install(
            archive,
            [("People/Test/LegacyManaged.duf", "People/Test/LegacyManaged.duf", "new")],
        )
        product = dm.load_products()[result["nombre"]]
        product_path = product["_path"]
        data = json.loads(product_path.read_text(encoding="utf-8"))
        data.pop("asset_record_id", None)
        product_path.write_text(json.dumps(data), encoding="utf-8")
        dm._delete_asset_record(result["instalacion_id"])

        self.assertEqual(
            dm.find_registered_installations_for_zip(archive),
            [result["instalacion_id"]],
        )
        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )
        self.assertFalse(rollback["conflictos"])
        self.assertFalse(
            (self.library / "People/Test/LegacyManaged.duf").exists()
        )
        self.assertFalse(dm.load_products())

    def test_nonpersistent_library_context_never_migrates_global_legacy_data(self) -> None:
        legacy_products = self.data / "productos"
        legacy_products.mkdir(parents=True, exist_ok=True)
        sentinel = legacy_products / "Legacy User Product.json"
        sentinel.write_text(
            json.dumps({"nombre": "Legacy User Product", "archivos": []}),
            encoding="utf-8",
        )
        marker = self.data / "legacy_library_scope_migration.json"

        scope = dm.set_library_context(self.library, migrate_legacy=False)

        self.assertTrue(sentinel.is_file())
        self.assertFalse(marker.exists())
        self.assertFalse((scope / "productos" / sentinel.name).exists())

    def test_interrupted_installation_is_detected_and_recovered(self) -> None:
        archive = self.make_zip({"People/Test/Interrupted.duf": b"managed"})
        result = self.install(
            archive,
            [("People/Test/Interrupted.duf", "People/Test/Interrupted.duf", "new")],
        )
        manifest_path, manifest = dm._load_installation_manifest(
            result["instalacion_id"]
        )
        manifest["status"] = "installing"
        dm._save_installation_manifest(manifest_path, manifest)
        pending = dm.pending_installation_recovery()
        self.assertEqual(len(pending), 1)
        self.assertTrue(pending[0]["recoverable"])
        self.assertEqual(
            pending[0]["installation_id"], result["instalacion_id"]
        )
        recovered = dm.recover_incomplete_installations(
            self.library, [result["instalacion_id"]]
        )
        self.assertTrue(recovered[0]["success"])
        self.assertFalse(
            (self.library / "People/Test/Interrupted.duf").exists()
        )
        self.assertFalse(dm.load_products())
        self.assertFalse(dm._load_asset_records())

    def test_library_context_migrates_legacy_data_once_and_isolates_libraries(self) -> None:
        names = (
            "LIBRARY_DATA_DIR", "BASELINE", "PRODUCTS", "QUARANTINE",
            "INSTALLATIONS", "ASSET_DATABASE", "PENDING",
        )
        original = {name: getattr(dm, name) for name in names}
        try:
            (self.data / "productos").mkdir(parents=True, exist_ok=True)
            (self.data / "productos" / "Legacy Product.json").write_text(
                json.dumps({"nombre": "Legacy Product", "archivos": ["People/Legacy.duf"]}),
                encoding="utf-8",
            )
            (self.data / "base.json").write_text("{}", encoding="utf-8")
            first_library = self.root / "library-one"
            second_library = self.root / "library-two"
            first_library.mkdir()
            second_library.mkdir()

            first_scope = dm.set_library_context(first_library)
            self.assertTrue((first_scope / "base.json").is_file())
            self.assertIn("Legacy Product", dm.load_products())
            dm.save_baseline({
                "people/test/legacy.duf": ("People/Test/Legacy.duf", 12, 34)
            })
            self.assertTrue((first_scope / "base.anterior.json").is_file())
            self.assertFalse((self.data / "base.anterior.json").exists())

            dm.set_library_context(second_library)
            self.assertEqual(dm.load_products(), {})
            self.assertFalse(dm.BASELINE.exists())

            dm.set_library_context(first_library)
            self.assertIn("Legacy Product", dm.load_products())
            self.assertEqual(dm.BASELINE, first_scope / "base.json")
        finally:
            for name, value in original.items():
                setattr(dm, name, value)


    def test_shared_ownership_transfer_recovers_from_partial_registry_write(self) -> None:
        original = self.library / "People/Test/Shared.duf"
        original.parent.mkdir(parents=True)
        original.write_bytes(b"original bytes")

        first_zip = self.make_zip({"People/Test/Shared.duf": b"managed bytes"})
        first = self.install(
            first_zip,
            [("People/Test/Shared.duf", "People/Test/Shared.duf", "diff")],
            overwrite=True,
        )
        second_zip = self.root / "second.zip"
        with zipfile.ZipFile(second_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("People/Test/Shared.duf", b"managed bytes")
            archive.writestr("People/Test/Other.duf", b"second asset")
        second = self.install(
            second_zip,
            [
                ("People/Test/Shared.duf", "People/Test/Shared.duf", "same"),
                ("People/Test/Other.duf", "People/Test/Other.duf", "new"),
            ],
        )
        second_id = second["instalacion_id"]
        real_atomic_write = dm._atomic_write_json

        def fail_receiver_metadata(path, data):
            path = Path(path)
            if path.name == "metadata.json" and path.parent.name == second_id:
                raise OSError("simulated AssetDatabase write failure")
            return real_atomic_write(path, data)

        with patch.object(dm, "_atomic_write_json", side_effect=fail_receiver_metadata):
            first_rollback = dm.rollback_installation(
                self.library, first["instalacion_id"], remove_product_record=True
            )
        self.assertEqual(
            len(first_rollback["conflictos"]),
            1,
            msg=(
                f"rollback={first_rollback}; "
                f"owners={dm.asset_database_path_owners()}; "
                f"records={dm._load_asset_records()}"
            ),
        )
        self.assertEqual(original.read_bytes(), b"managed bytes")
        self.assertIn(first["nombre"], dm.load_products())

        retry = dm.rollback_installation(
            self.library, first["instalacion_id"], remove_product_record=True
        )
        self.assertFalse(retry["conflictos"])
        self.assertIn(
            ("People/Test/Shared.duf", [second["nombre"]]),
            retry["compartidos"],
        )
        self.assertNotIn(first["nombre"], dm.load_products())
        self.assertEqual(original.read_bytes(), b"managed bytes")

        final = dm.rollback_installation(
            self.library, second_id, remove_product_record=True
        )
        self.assertFalse(final["conflictos"])
        self.assertEqual(original.read_bytes(), b"original bytes")



    def test_trial_uninstall_sends_new_files_to_quarantine_and_restores_replaced_files(self) -> None:
        existing = self.library / "People" / "Test" / "Existing.duf"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"original bytes")
        archive = self.make_zip({
            "Content/People/Test/New.duf": b"new trial asset",
            "Content/People/Test/Existing.duf": b"trial replacement",
        })
        result = self.install(
            archive,
            [
                ("People/Test/New.duf", "Content/People/Test/New.duf", "new"),
                ("People/Test/Existing.duf", "Content/People/Test/Existing.duf", "diff"),
            ],
            overwrite=True,
        )
        installation_id = result["instalacion_id"]
        new_asset = self.library / "People" / "Test" / "New.duf"
        self.assertEqual(dm.load_products()[result["nombre"]]["estado"], "prueba")

        rollback = dm.rollback_installation(
            self.library,
            installation_id,
            remove_product_record=True,
            quarantine_new_files=True,
        )

        manifest = self.manifest(installation_id)
        quarantine_root = self.quarantine / manifest["quarantine_root"]
        quarantined_asset = quarantine_root / "People" / "Test" / "New.duf"
        self.assertFalse(new_asset.exists())
        self.assertEqual(quarantined_asset.read_bytes(), b"new trial asset")
        self.assertEqual(existing.read_bytes(), b"original bytes")
        self.assertEqual(rollback["cuarentena"], ["People/Test/New.duf"])
        self.assertEqual(rollback["restaurados"], ["People/Test/Existing.duf"])
        self.assertEqual(rollback["eliminados"], [])
        self.assertFalse(dm.load_products())
        self.assertFalse((self.data / "AssetDatabase" / installation_id).exists())
        file_states = {item["rel"]: item["status"] for item in manifest["files"]}
        self.assertEqual(file_states["People/Test/New.duf"], "quarantined")
        self.assertEqual(file_states["People/Test/Existing.duf"], "rolled_back")

    def test_trial_quarantine_rollback_preserves_conflicts_and_can_be_retried(self) -> None:
        archive = self.make_zip({
            "Content/People/Test/First.duf": b"first asset",
            "Content/People/Test/Second.duf": b"second asset",
        })
        result = self.install(
            archive,
            [
                ("People/Test/First.duf", "Content/People/Test/First.duf", "new"),
                ("People/Test/Second.duf", "Content/People/Test/Second.duf", "new"),
            ],
        )
        installation_id = result["instalacion_id"]
        first = self.library / "People" / "Test" / "First.duf"
        second = self.library / "People" / "Test" / "Second.duf"
        first.write_bytes(b"external modification")

        partial = dm.rollback_installation(
            self.library,
            installation_id,
            remove_product_record=True,
            quarantine_new_files=True,
        )

        self.assertEqual(partial["cuarentena"], ["People/Test/Second.duf"])
        self.assertEqual(len(partial["conflictos"]), 1)
        self.assertEqual(first.read_bytes(), b"external modification")
        self.assertFalse(second.exists())
        self.assertIn(result["nombre"], dm.load_products())

        first.write_bytes(b"first asset")
        final = dm.rollback_installation(
            self.library, installation_id, remove_product_record=True
        )

        manifest = self.manifest(installation_id)
        quarantine_root = self.quarantine / manifest["quarantine_root"]
        self.assertFalse(final["conflictos"])
        self.assertEqual(
            set(final["cuarentena"]),
            {"People/Test/First.duf", "People/Test/Second.duf"},
        )
        self.assertEqual(
            (quarantine_root / "People" / "Test" / "First.duf").read_bytes(),
            b"first asset",
        )
        self.assertEqual(
            (quarantine_root / "People" / "Test" / "Second.duf").read_bytes(),
            b"second asset",
        )
        self.assertFalse(dm.load_products())

    def test_quarantine_option_requires_product_record_removal(self) -> None:
        archive = self.make_zip({"Content/People/Test/Trial.duf": b"trial asset"})
        result = self.install(
            archive,
            [("People/Test/Trial.duf", "Content/People/Test/Trial.duf", "new")],
        )
        target = self.library / "People" / "Test" / "Trial.duf"

        with self.assertRaisesRegex(dm.InstallationTransactionError, "retire el registro"):
            dm.rollback_installation(
                self.library,
                result["instalacion_id"],
                remove_product_record=False,
                quarantine_new_files=True,
            )

        self.assertEqual(target.read_bytes(), b"trial asset")
        self.assertIn(result["nombre"], dm.load_products())

    def test_trial_rollback_without_explicit_quarantine_deletes_files_directly(self) -> None:
        archive = self.make_zip({"Content/People/Test/Trial.duf": b"trial asset"})
        result = self.install(
            archive,
            [("People/Test/Trial.duf", "Content/People/Test/Trial.duf", "new")],
        )
        target = self.library / "People" / "Test" / "Trial.duf"

        rollback = dm.rollback_installation(
            self.library, result["instalacion_id"], remove_product_record=True
        )

        self.assertFalse(target.exists())
        self.assertEqual(rollback["eliminados"], ["People/Test/Trial.duf"])
        self.assertEqual(rollback["cuarentena"], [])
        self.assertFalse(self.quarantine.exists() and any(self.quarantine.iterdir()))
        self.assertFalse(dm.load_products())


    def test_direct_delete_removes_unmanaged_files_and_prunes_only_empty_asset_dirs(self) -> None:
        first = self.library / "People" / "Test" / "Sub" / "First.duf"
        second = self.library / "People" / "Test" / "Second.duf"
        unrelated = self.library / "People" / "Keep" / "Keep.duf"
        first.parent.mkdir(parents=True)
        second.parent.mkdir(parents=True, exist_ok=True)
        unrelated.parent.mkdir(parents=True)
        first.write_bytes(b"first")
        second.write_bytes(b"second")
        unrelated.write_bytes(b"keep")

        removed, errors = dm.delete_files(
            self.library,
            ["People/Test/Sub/First.duf", "People/Test/Second.duf"],
        )

        self.assertEqual(
            set(removed),
            {"People/Test/Sub/First.duf", "People/Test/Second.duf"},
        )
        self.assertFalse(errors)
        self.assertFalse(first.exists())
        self.assertFalse(second.exists())
        self.assertFalse((self.library / "People" / "Test").exists())
        self.assertTrue(unrelated.is_file())
        self.assertFalse(self.quarantine.exists() and any(self.quarantine.iterdir()))

    def test_direct_delete_refuses_asset_database_owned_paths(self) -> None:
        archive = self.make_zip({"People/Test/Managed.duf": b"managed"})
        self.install(
            archive,
            [("People/Test/Managed.duf", "People/Test/Managed.duf", "new")],
        )

        with self.assertRaisesRegex(dm.InstallationTransactionError, "AssetDatabase"):
            dm.delete_files(self.library, ["People/Test/Managed.duf"])

        self.assertTrue((self.library / "People/Test/Managed.duf").is_file())

    def test_accepted_product_can_be_quarantined_when_removed_from_products(self) -> None:
        archive = self.make_zip({
            "Content/People/Test/New.duf": b"accepted new asset",
            "Content/People/Test/Existing.duf": b"replacement",
        })
        existing = self.library / "People" / "Test" / "Existing.duf"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"original")
        result = self.install(
            archive,
            [
                ("People/Test/New.duf", "Content/People/Test/New.duf", "new"),
                ("People/Test/Existing.duf", "Content/People/Test/Existing.duf", "diff"),
            ],
            overwrite=True,
        )
        dm.save_baseline(dm.scan(self.library))
        self.assertTrue(dm.accept_product(self.library, result["nombre"]))
        installation_id = result["instalacion_id"]

        rollback = dm.rollback_installation(
            self.library,
            installation_id,
            remove_product_record=True,
            quarantine_new_files=True,
        )

        manifest = self.manifest(installation_id)
        quarantined = self.quarantine / manifest["quarantine_root"] / "People" / "Test" / "New.duf"
        self.assertEqual(quarantined.read_bytes(), b"accepted new asset")
        self.assertEqual(existing.read_bytes(), b"original")
        self.assertEqual(rollback["cuarentena"], ["People/Test/New.duf"])
        self.assertEqual(rollback["restaurados"], ["People/Test/Existing.duf"])
        baseline = dm.load_baseline()
        self.assertNotIn("people/test/new.duf", baseline)
        self.assertIn("people/test/existing.duf", baseline)
        self.assertFalse(dm.load_products())

    def test_quarantine_refuses_paths_owned_by_asset_database(self) -> None:
        archive = self.make_zip({"People/Test/Protected.duf": b"managed"})
        self.install(
            archive,
            [("People/Test/Protected.duf", "People/Test/Protected.duf", "new")],
        )
        with self.assertRaisesRegex(dm.InstallationTransactionError, "AssetDatabase"):
            dm.quarantine(
                self.library, ["People/Test/Protected.duf"], "unsafe legacy removal"
            )
        self.assertTrue((self.library / "People/Test/Protected.duf").is_file())
        self.assertFalse(any(dm.QUARANTINE.iterdir()))

    def test_quarantine_product_files_and_restore_keep_asset_database_and_base_in_sync(self) -> None:
        archive = self.make_zip({
            "People/Test/Keep.duf": b'{"asset_info":{"id":"/People/Test/Keep.duf"}}',
            "People/Test/Remove.duf": b'{"asset_info":{"id":"/People/Test/Remove.duf"}}',
            "People/Test/Remove.duf.png": b"thumb-bytes",
        })
        result = self.install(
            archive,
            [
                ("People/Test/Keep.duf", "People/Test/Keep.duf", "new"),
                ("People/Test/Remove.duf", "People/Test/Remove.duf", "new"),
                ("People/Test/Remove.duf.png", "People/Test/Remove.duf.png", "new"),
            ],
        )
        product_key = result["nombre"]
        installation_id = result["instalacion_id"]
        dm.accept_product(self.library, product_key)
        dm.save_baseline(dm.scan(self.library))

        dest, moved, errors = dm.quarantine_product_files(
            self.library,
            product_key,
            ["People/Test/Remove.duf", "People/Test/Remove.duf.png"],
        )
        self.assertEqual(errors, [])
        self.assertEqual(set(moved), {"People/Test/Remove.duf", "People/Test/Remove.duf.png"})
        self.assertFalse((self.library / "People/Test/Remove.duf").exists())
        self.assertFalse((self.library / "People/Test/Remove.duf.png").exists())
        self.assertTrue((self.library / "People/Test/Keep.duf").is_file())
        self.assertEqual(dm.dir_stats(dest)[0], 2)
        personalizar_entries = dm.list_personalizar_quarantines()
        self.assertEqual(len(personalizar_entries), 1)
        self.assertEqual(personalizar_entries[0]["folder_name"], dest.name)
        self.assertEqual(personalizar_entries[0]["count"], 2)

        product_after = dm.load_products()[product_key]
        self.assertEqual(product_after["archivos"], ["People/Test/Keep.duf"])
        record_after = dm._load_asset_records()[installation_id]
        status_by_rel = {item["rel"]: item["status"] for item in record_after["files"]}
        self.assertEqual(status_by_rel["People/Test/Keep.duf"], "installed")
        self.assertEqual(status_by_rel["People/Test/Remove.duf"], "quarantined")
        self.assertEqual(status_by_rel["People/Test/Remove.duf.png"], "quarantined")
        self.assertNotIn("people/test/remove.duf", dm.load_baseline())
        self.assertNotIn("people/test/remove.duf", dm.asset_database_path_owners())

        restored_part, skipped_part, err_part = dm.restore_quarantine(
            self.library, dest, only_rels=["People/Test/Remove.duf"]
        )
        self.assertEqual(skipped_part, [])
        self.assertEqual(err_part, [])
        self.assertEqual(restored_part, ["People/Test/Remove.duf"])
        self.assertTrue((self.library / "People/Test/Remove.duf").is_file())
        self.assertFalse((self.library / "People/Test/Remove.duf.png").exists())
        self.assertTrue(dest.is_dir())
        self.assertEqual(dm.dir_stats(dest)[0], 1)
        remaining_entries = dm.list_personalizar_quarantines()
        self.assertEqual(len(remaining_entries), 1)
        self.assertEqual(remaining_entries[0]["files"], ["People/Test/Remove.duf.png"])

        restored, skipped, restore_errors = dm.restore_quarantine(self.library, dest)
        self.assertEqual(skipped, [])
        self.assertEqual(restore_errors, [])
        self.assertEqual(restored, ["People/Test/Remove.duf.png"])
        self.assertTrue((self.library / "People/Test/Remove.duf").is_file())
        self.assertTrue((self.library / "People/Test/Remove.duf.png").is_file())
        self.assertFalse((self.library / dm.QUARANTINE_META_NAME).exists())
        self.assertFalse(dest.exists())

        product_restored = dm.load_products()[product_key]
        self.assertEqual(
            set(product_restored["archivos"]),
            {"People/Test/Keep.duf", "People/Test/Remove.duf", "People/Test/Remove.duf.png"},
        )
        record_restored = dm._load_asset_records()[installation_id]
        restored_status = {item["rel"]: item["status"] for item in record_restored["files"]}
        self.assertEqual(restored_status["People/Test/Remove.duf"], "installed")
        self.assertIn("people/test/remove.duf", dm.load_baseline())
        self.assertIn("people/test/remove.duf", dm.asset_database_path_owners())
        self.assertEqual(dm.list_personalizar_quarantines(), [])


if __name__ == "__main__":
    unittest.main()
