"""Executable coverage, explicit unsupported mechanics and offline parity."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from divisions.gaming_studio.genre_matrix import UniversalGenreEngine, UnsupportedGenreError


class UniversalGenreTests(unittest.TestCase):
    def test_catalog_and_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = UniversalGenreEngine(Path(tmp))
            catalog = engine.list_supported_genres()
            self.assertGreaterEqual(len(catalog), 53)
            self.assertEqual(len({g["id"] for g in catalog}), len(catalog))
            for item in catalog:
                with self.subTest(genre=item["id"]):
                    self.assertIn(item["status"], {"local_playable", "local_prototype", "custom_required"})
                    if item["status"] == "custom_required":
                        self.assertIsNone(item["kind"])
                        self.assertTrue(item["missing"])
            self.assertEqual(engine.detect_genre("128 BPM rhythm dance game")["id"], "rhythm_music")
            with self.assertRaises(UnsupportedGenreError):
                engine.detect_genre("completely imaginary genre")
            for genre in ("rhythm_music", "engineering_digital_twin", "moba"):
                with self.assertRaises(UnsupportedGenreError):
                    engine.build_genre_project("Create an original prototype", genre)

    def test_explicit_genres_export_and_execute(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = UniversalGenreEngine(Path(tmp))
            for genre, kind in (("puzzle_logic", "puzzle"), ("precision_sports", "target"),
                                ("racing_vehicle", "race")):
                with self.subTest(genre=genre):
                    ir, artifacts = engine.build_genre_project(
                        "Create an original 4D prototype", genre)
                    self.assertEqual(ir["world"]["kind"], kind)
                    self.assertEqual(ir["world"]["dims"], 4)
                    self.assertEqual(ir["provenance"]["genre_ids"], [genre])
                    self.assertTrue(ir["playtest"]["won"])
                    self.assertEqual(len(ir["ir_sha256"]), 64)
                    self.assertTrue(artifacts["web_bundle"].is_file())
                    report = json.loads(subprocess.check_output(
                        ["node", str(artifacts["headless_node"])], timeout=60))
                    self.assertEqual(report["kind"], kind)
                    self.assertTrue(report["won"])
