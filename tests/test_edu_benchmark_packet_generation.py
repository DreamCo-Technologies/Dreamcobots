import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "eval" / "edu_benchmark" / "gen_packets.py"
SPEC = importlib.util.spec_from_file_location("dreamco_edu_gen_packets", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PacketGenerationIsolationTests(unittest.TestCase):
    def test_generation_writes_only_to_requested_temporary_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            tracked = [
                MODULE.HERE / "bootcamp" / "BC-universal-1000-smoke.packet.json",
                MODULE.HERE / "school_college" / "SC-example.packet.json",
                MODULE.HERE / "frontier" / "F0.packet.json",
            ]
            before = {
                path: (
                    hashlib.sha256(path.read_bytes()).hexdigest()
                    if path.exists()
                    else None
                )
                for path in tracked
            }
            self.assertEqual(MODULE.main(["--output-dir", str(output)]), 0)
            after = {
                path: (
                    hashlib.sha256(path.read_bytes()).hexdigest()
                    if path.exists()
                    else None
                )
                for path in tracked
            }
            self.assertEqual(after, before)
            expected = [
                "bootcamp/BC-universal-1000-smoke.packet.json",
                "school_college/SC-example.packet.json",
                "frontier/F0.packet.json",
            ]
            for relative in expected:
                packet = output / relative
                self.assertTrue(packet.is_file(), relative)
                self.assertIsInstance(
                    json.loads(packet.read_text(encoding="utf-8")), dict
                )

    def test_module_import_has_no_packet_generation_side_effect(self):
        tracked = [
            MODULE.HERE / "bootcamp" / "BC-universal-1000-smoke.packet.json",
            MODULE.HERE / "school_college" / "SC-example.packet.json",
            MODULE.HERE / "frontier" / "F0.packet.json",
        ]
        before = {
            path: hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked
        }
        spec = importlib.util.spec_from_file_location(
            "dreamco_edu_gen_packets_reimport", MODULE_PATH
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        after = {
            path: hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked
        }
        self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
