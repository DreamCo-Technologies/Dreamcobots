"""Tests for deterministic, non-overwriting specialist manifest generation."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.generate_specialist_manifests import generate_manifests

ROOT = Path(__file__).resolve().parents[1]


class SpecialistManifestGeneratorTests(unittest.TestCase):
    def test_generates_fourteen_catalog_only_templates_and_skips_media_by_default(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "out"
            paths = generate_manifests(output_dir=output)
            self.assertEqual(len(paths), 14)
            self.assertFalse(any("dreamco-media-studio" in str(path) for path in paths))
            for path in paths:
                manifest = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(manifest["status"], "catalogued")
                self.assertEqual(manifest["implementation_status"], "not_verified")
                self.assertFalse(manifest["verification"]["runtime_verified"])
                self.assertFalse(manifest["integration"]["local_orchestration"])
                self.assertEqual(manifest["integration"]["entrypoints"], [])
                self.assertEqual(manifest["integration"]["supported_operations"], [])

    def test_check_mode_validates_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "out"
            paths = generate_manifests(output_dir=output, check_only=True)
            self.assertEqual(len(paths), 14)
            self.assertFalse(output.exists())

    def test_existing_nonidentical_manifest_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "out"
            target = output / "dreamco-game-simulation" / ".dreamco" / "capability.json"
            target.parent.mkdir(parents=True)
            target.write_text('{"owner-edited": true}', encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "refusing_to_overwrite"):
                generate_manifests(output_dir=output)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"owner-edited": True})


if __name__ == "__main__":
    unittest.main()
