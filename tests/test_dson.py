"""Pruebas del lector DSON y localización de miniaturas DAZ."""
from __future__ import annotations

import json
import tempfile
import unittest
import zlib
from pathlib import Path

from core.dson import (
    DsonReadError,
    decode_dson_bytes,
    dson_summary,
    find_thumbnail,
    read_dson,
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


if __name__ == "__main__":
    unittest.main()
