"""Pruebas del lector DSON y localización de miniaturas DAZ."""
from __future__ import annotations

import json
import tempfile
import unittest
import zlib
from pathlib import Path

from core.dson import (
    DsonReadError,
    build_product_dependency_graph,
    decode_dson_bytes,
    dson_presentation,
    dson_summary,
    find_dson_preview_image,
    find_thumbnail,
    is_daz_morph_path,
    is_protected_daz_path,
    is_quarantinable_daz_path,
    normalize_dson_reference,
    plan_product_quarantine,
    read_dson,
    resolve_dson_references,
    sidecar_thumbnail_paths,
    thumbnail_candidates,
)


class DsonReaderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = {
            "asset_info": {
                "id": "/People/Test/Character.duf",
                "type": "Modifier/Shape",
                "contributor": "Test Artist",
                "revision": "1.0",
                "label": "Character",
            },
            "scene": {
                "nodes": [{"url": "/data/Test/Character/Character.dsf#geometry"}],
                "materials": [{"url": "/Runtime/Textures/Test/albedo.jpg"}],
            },
        }

    def test_reads_plain_json_dson(self) -> None:
        decoded = decode_dson_bytes(json.dumps(self.payload).encode("utf-8"))
        self.assertEqual(decoded["asset_info"]["label"], "Character")

    def test_reads_zlib_compressed_dson(self) -> None:
        raw = json.dumps(self.payload).encode("utf-8")
        decoded = decode_dson_bytes(zlib.compress(raw))
        self.assertEqual(decoded["asset_info"]["id"], self.payload["asset_info"]["id"])

    def test_rejects_non_dson_json(self) -> None:
        with self.assertRaises(DsonReadError):
            decode_dson_bytes(b'{"ordinary":"json"}')

    def test_reads_duf_from_disk(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Character.duf"
            path.write_text(json.dumps(self.payload), encoding="utf-8")
            self.assertEqual(read_dson(path)["asset_info"]["label"], "Character")

    def test_summary_collects_asset_info_and_file_references(self) -> None:
        summary = dson_summary(self.payload)
        self.assertEqual(summary["type"], "Modifier/Shape")
        self.assertEqual(
            summary["references"],
            [
                "/data/Test/Character/Character.dsf#geometry",
                "/Runtime/Textures/Test/albedo.jpg",
            ],
        )

    def test_thumbnail_lookup_supports_discrete_and_inclusive_names(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "Pose.duf"
            discrete, inclusive = thumbnail_candidates(asset)
            self.assertEqual(discrete.name, "Pose.duf.png")
            self.assertEqual(inclusive.name, "Pose.png")
            inclusive.write_bytes(b"png")
            self.assertEqual(find_thumbnail(asset), inclusive)
            discrete.write_bytes(b"png")
            self.assertEqual(find_thumbnail(asset), discrete)

    def test_summary_collects_windows_style_file_references(self) -> None:
        payload = {"scene": {"materials": [{"url": r"Runtime\Textures\Test\albedo.jpg"}]}}
        summary = dson_summary(payload)
        self.assertEqual(summary["references"], [r"Runtime\Textures\Test\albedo.jpg"])

    def test_thumbnail_lookup_ignores_other_extensions(self) -> None:
        self.assertEqual(thumbnail_candidates("readme.txt"), ())

    def test_is_protected_daz_path_recognizes_data_and_runtime_case_insensitively(self) -> None:
        self.assertTrue(is_protected_daz_path("data/Artist/Prop/Prop.dsf"))
        self.assertTrue(is_protected_daz_path("/DATA/Artist/Prop.dsf"))
        self.assertTrue(is_protected_daz_path(r"Runtime\Textures\Artist\diffuse.jpg"))
        self.assertFalse(is_protected_daz_path("People/Genesis 9/Character.duf"))
        self.assertFalse(is_protected_daz_path("Props/Room/Chair.duf"))

    def test_normalize_dson_reference_decodes_url_strips_fragment_and_rejects_unsafe(self) -> None:
        self.assertEqual(
            normalize_dson_reference("/data/My%20Artist/My%20Prop.dsf#geometry"),
            "data/My Artist/My Prop.dsf",
        )
        self.assertEqual(
            normalize_dson_reference(r"Runtime\Textures\Test\albedo.jpg"),
            "Runtime/Textures/Test/albedo.jpg",
        )
        self.assertIsNone(normalize_dson_reference("#local_node"))
        self.assertIsNone(normalize_dson_reference("../outside/secret.dsf"))
        self.assertIsNone(normalize_dson_reference("C:/Windows/win.ini"))
        self.assertIsNone(normalize_dson_reference("https://example.com/file.dsf"))

    def test_resolve_dson_references_classifies_existing_missing_protected_and_external(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            geom = library / "data" / "My Artist" / "Prop.dsf"
            geom.parent.mkdir(parents=True)
            geom.write_text('{"asset_info":{"id":"/data/My%20Artist/Prop.dsf"}}', encoding="utf-8")

            resolved = resolve_dson_references(
                library,
                [
                    "/data/My%20Artist/Prop.dsf#geometry",
                    "/Runtime/Textures/Missing.jpg",
                    "https://example.com/remote.png",
                    "#local_only",
                ],
            )
            by_raw = {item["raw"]: item for item in resolved}
            self.assertEqual(len(resolved), 3)
            self.assertEqual(by_raw["/data/My%20Artist/Prop.dsf#geometry"]["status"], "exists")
            self.assertTrue(by_raw["/data/My%20Artist/Prop.dsf#geometry"]["protected"])
            self.assertEqual(
                by_raw["/data/My%20Artist/Prop.dsf#geometry"]["relative"],
                "data/My Artist/Prop.dsf",
            )
            self.assertEqual(by_raw["/Runtime/Textures/Missing.jpg"]["status"], "missing")
            self.assertTrue(by_raw["/Runtime/Textures/Missing.jpg"]["protected"])
            self.assertEqual(by_raw["https://example.com/remote.png"]["status"], "external")

    def test_build_product_dependency_graph_tracks_outgoing_and_incoming_references(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            geom = library / "data" / "Artist" / "Item.dsf"
            preset = library / "People" / "Genesis 9" / "Item.duf"
            material = library / "People" / "Genesis 9" / "Materials" / "Red.duf"
            for path in (geom, preset, material):
                path.parent.mkdir(parents=True, exist_ok=True)
            geom.write_text(json.dumps({"asset_info": {"id": "/data/Artist/Item.dsf"}}), encoding="utf-8")
            preset.write_text(
                json.dumps({
                    "asset_info": {"id": "/People/Genesis%209/Item.duf"},
                    "scene": {"nodes": [{"url": "/data/Artist/Item.dsf#geo"}]},
                }),
                encoding="utf-8",
            )
            material.write_text(
                json.dumps({
                    "asset_info": {"id": "/People/Genesis%209/Materials/Red.duf"},
                    "scene": {"nodes": [{"url": "/People/Genesis%209/Item.duf#node"}]},
                }),
                encoding="utf-8",
            )

            graph = build_product_dependency_graph(
                library,
                [
                    "data/Artist/Item.dsf",
                    "People/Genesis 9/Item.duf",
                    "People/Genesis 9/Materials/Red.duf",
                ],
            )
            self.assertTrue(graph["data/Artist/Item.dsf"]["protected"])
            self.assertFalse(graph["People/Genesis 9/Item.duf"]["protected"])
            self.assertEqual(
                graph["data/Artist/Item.dsf"]["incoming"],
                ["People/Genesis 9/Item.duf"],
            )
            self.assertEqual(
                graph["People/Genesis 9/Item.duf"]["incoming"],
                ["People/Genesis 9/Materials/Red.duf"],
            )
            self.assertEqual(graph["People/Genesis 9/Materials/Red.duf"]["incoming"], [])

    def test_sidecar_thumbnail_paths_collects_png_and_tip_variants(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "Pose.duf"
            asset.write_text('{"asset_info":{"id":"/Pose.duf"}}', encoding="utf-8")
            thumb = Path(folder) / "Pose.duf.png"
            tip = Path(folder) / "Pose.tip.png"
            thumb.write_bytes(b"png")
            tip.write_bytes(b"tip")

            found = {p.name for p in sidecar_thumbnail_paths(asset)}
            self.assertEqual(found, {"Pose.duf.png", "Pose.tip.png"})

    def test_plan_product_quarantine_protects_cross_product_refs_and_finds_orphan_chain(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            files_content = {
                "People/G8F/Pack/OutfitA.duf": json.dumps({
                    "asset_info": {"id": "/People/G8F/Pack/OutfitA.duf"},
                    "scene": {"nodes": [{"url": "/data/Artist/Pack/OutfitA.dsf#geo"}]},
                }),
                "People/G8F/Pack/OutfitA.duf.png": "png",
                "People/G8F/Pack/OutfitA.tip.png": "tip",
                "data/Artist/Pack/OutfitA.dsf": json.dumps({
                    "asset_info": {"id": "/data/Artist/Pack/OutfitA.dsf"},
                    "scene": {"materials": [{"image": "/Runtime/Textures/Artist/OutfitA_diff.jpg"}]},
                }),
                "Runtime/Textures/Artist/OutfitA_diff.jpg": "jpg",
                "People/G8F/Pack/BasePose.duf": json.dumps({
                    "asset_info": {"id": "/People/G8F/Pack/BasePose.duf"},
                    "scene": {"nodes": [{"url": "/data/Artist/Pack/SharedMorph.dsf#morph"}]},
                }),
                "data/Artist/Pack/SharedMorph.dsf": json.dumps({
                    "asset_info": {"id": "/data/Artist/Pack/SharedMorph.dsf"},
                }),
                "People/G8F/OtherPack/UsesBasePose.duf": json.dumps({
                    "asset_info": {"id": "/People/G8F/OtherPack/UsesBasePose.duf"},
                    "scene": {"nodes": [{"url": "/People/G8F/Pack/BasePose.duf#pose"}]},
                }),
            }
            for rel, content in files_content.items():
                target = library / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")

            all_products = [
                {
                    "key": "pack-a",
                    "name": "Pack A",
                    "files": [
                        "People/G8F/Pack/OutfitA.duf",
                        "People/G8F/Pack/OutfitA.duf.png",
                        "People/G8F/Pack/OutfitA.tip.png",
                        "data/Artist/Pack/OutfitA.dsf",
                        "Runtime/Textures/Artist/OutfitA_diff.jpg",
                        "People/G8F/Pack/BasePose.duf",
                        "data/Artist/Pack/SharedMorph.dsf",
                    ],
                },
                {
                    "key": "pack-b",
                    "name": "Pack B",
                    "files": ["People/G8F/OtherPack/UsesBasePose.duf"],
                },
            ]

            plan = plan_product_quarantine(
                library,
                "pack-a",
                [
                    "People/G8F/Pack/OutfitA.duf",
                    "People/G8F/Pack/BasePose.duf",
                    "data/Artist/Pack/SharedMorph.dsf",
                ],
                all_products,
            )
            self.assertEqual([i["rel"] for i in plan["primary_files"]], ["People/G8F/Pack/OutfitA.duf"])
            self.assertEqual(
                {i["rel"] for i in plan["sidecar_files"]},
                {"People/G8F/Pack/OutfitA.duf.png", "People/G8F/Pack/OutfitA.tip.png"},
            )
            self.assertEqual(
                {i["rel"] for i in plan["orphan_resources"]},
                {
                    "data/Artist/Pack/OutfitA.dsf",
                    "Runtime/Textures/Artist/OutfitA_diff.jpg",
                },
            )
            blocked_by_rel = {item["rel"]: item for item in plan["blocked"]}
            self.assertEqual(blocked_by_rel["data/Artist/Pack/SharedMorph.dsf"]["reason"], "protected")
            self.assertEqual(blocked_by_rel["People/G8F/Pack/BasePose.duf"]["reason"], "referenced")
            self.assertIn("Pack B", blocked_by_rel["People/G8F/Pack/BasePose.duf"]["details"])

    def test_morph_paths_and_erc_formula_dependencies_in_quarantine_plan(self) -> None:
        self.assertTrue(is_daz_morph_path("data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Pack/Body.dsf"))
        self.assertTrue(is_daz_morph_path("data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Pack"))
        self.assertFalse(is_daz_morph_path("data/DAZ 3D/Genesis 8/Female/Genesis8Female.dsf"))
        self.assertFalse(is_daz_morph_path("Runtime/Textures/Artist/map.jpg"))
        self.assertTrue(is_quarantinable_daz_path("data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Body.dsf"))
        self.assertFalse(is_quarantinable_daz_path("data/DAZ 3D/Genesis 8/Female/Genesis8Female.dsf"))
        self.assertEqual(
            normalize_dson_reference(
                "Genesis8Female:/data/DAZ%203D/Genesis%208/Female/Morphs/Artist/BaseMorph.dsf#BaseMorph?value"
            ),
            "data/DAZ 3D/Genesis 8/Female/Morphs/Artist/BaseMorph.dsf",
        )

        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            free_morph = "data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Pack/FreeMorph.dsf"
            base_morph = "data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Pack/BaseMorph.dsf"
            ctrl_morph = "data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Pack/CtrlMorph.dsf"
            geom = "data/DAZ 3D/Genesis 8/Female/Genesis8Female.dsf"
            files_content = {
                free_morph: json.dumps({
                    "asset_info": {"id": f"/{free_morph}"},
                    "modifier_library": [{"id": "FreeMorph", "morph": {"vertex_count": 1}}],
                }),
                base_morph: json.dumps({
                    "asset_info": {"id": f"/{base_morph}"},
                    "modifier_library": [{"id": "BaseMorph", "morph": {"vertex_count": 1}}],
                }),
                ctrl_morph: json.dumps({
                    "asset_info": {"id": f"/{ctrl_morph}"},
                    "modifier_library": [{
                        "id": "CtrlMorph",
                        "formulas": [{
                            "output": f"Genesis8Female:/{base_morph}#BaseMorph?value",
                            "operations": [{"op": "push", "url": "Genesis8Female:#CtrlMorph?value"}],
                        }],
                    }],
                }),
                geom: json.dumps({"asset_info": {"id": f"/{geom}"}}),
            }
            for rel, content in files_content.items():
                p = library / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")

            products = [{
                "key": "morph-pack",
                "name": "Morph Pack",
                "files": [free_morph, base_morph, ctrl_morph, geom],
            }]
            plan = plan_product_quarantine(
                library,
                "morph-pack",
                [free_morph, base_morph, geom],
                products,
            )
            self.assertEqual([i["rel"] for i in plan["primary_files"]], [free_morph])
            blocked_by_rel = {item["rel"]: item for item in plan["blocked"]}
            self.assertEqual(blocked_by_rel[base_morph]["reason"], "referenced")
            self.assertIn("CtrlMorph.dsf", blocked_by_rel[base_morph]["details"])
            self.assertEqual(blocked_by_rel[geom]["reason"], "protected")

    def test_dson_presentation_and_property_card_preview_lookup(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder)
            icon_rel = "data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Bodybuilder.png"
            morph_rel = "data/DAZ 3D/Genesis 8/Female/Morphs/Artist/Bodybuilder.dsf"
            (library / icon_rel).parent.mkdir(parents=True, exist_ok=True)
            (library / icon_rel).write_bytes(b"fake-png")
            data = {
                "asset_info": {"id": f"/{morph_rel}"},
                "modifier_library": [{
                    "id": "FBMBodybuilder",
                    "name": "FBMBodybuilder",
                    "label": "Bodybuilder",
                    "presentation": {
                        "icon_large": f"/{icon_rel}",
                        "colors": [[1.0, 0.5, 0.75], [0.5, 0.25, 0.5]],
                    },
                }],
            }
            (library / morph_rel).write_text(json.dumps(data), encoding="utf-8")

            pres = dson_presentation(data)
            self.assertEqual(pres["modifier_names"], ["FBMBodybuilder"])
            self.assertEqual(pres["label"], "Bodybuilder")
            self.assertEqual(pres["colors"], [(255, 128, 191), (128, 64, 128)])
            preview = find_dson_preview_image(library / morph_rel, library, data=data)
            self.assertIsNotNone(preview)
            self.assertEqual(preview.resolve(), (library / icon_rel).resolve())

            channel_data = {
                "modifier_library": [{
                    "id": "FBMChannel",
                    "channel": {
                        "label": "Channel Label",
                        "presentation": {"icon_small": f"/{icon_rel}"},
                    },
                }],
            }
            channel_pres = dson_presentation(channel_data)
            self.assertEqual(channel_pres["label"], "Channel Label")
            self.assertEqual(channel_pres["icon_small"], f"/{icon_rel}")


if __name__ == "__main__":
    unittest.main()
