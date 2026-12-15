import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "eval" / "edu_benchmark" / "gen_packets.py"
SPEC = importlib.util.spec_from_file_location("dreamco_edu_gen_packets", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PacketGenerationIsolationTests(unittest.TestCase):
    def test_generation_writes_only_to_requested_temporary_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            self.assertEqual(MODULE.main(["--output-dir", str(output)]), 0)
            expected = [
                "bootcamp/BC-universal-1000-smoke.packet.json",
                "school_college/SC-example.packet.json",
                "frontier/F0.packet.json",
            ]
            for relative in expected:
                packet = output / relative
                self.assertTrue(packet.is_file(), relative)
                self.assertIsInstance(json.loads(packet.read_text(encoding="utf-8")), dict)
            self.assertFalse((MODULE.HERE / "bootcamp" / "BC-universal-1000-smoke.packet.json").exists()
                             and output != MODULE.HERE)

    def test_module_import_has_no_packet_generation_side_effect(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn('if __name__ == "__main__":', source)
        self.assertNotIn('out = HERE\nfor p, d in', source)


if __name__ == "__main__":
    unittest.main()
