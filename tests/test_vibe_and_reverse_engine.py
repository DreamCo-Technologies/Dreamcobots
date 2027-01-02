"""End-to-end contract tests for the original GameTitan compiler."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from divisions.gaming_studio.vibe_and_reverse_engine import (
    AuthorizationReceipt,
    VibeAndReverseEngine,
    canonical_json,
    sha256,
    source_manifest_sha256,
)


def frames():
    return [
        {"t": t, "entities": [{"id": "private_actor", "type": "player",
         "pos": [6*t, 10-4.905*t*t, 0], "vel": [6, -9.81*t, 0]}]}
        for t in (0, .5, 1)
    ]


class VibeReverseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.engine = VibeAndReverseEngine(self.root / "output")

    def test_vibe_compiler_and_offline_artifacts_run(self):
        for label, kind in (("Need for Speed", "race"), ("Call of Duty", "shooter"),
                            ("Grand Theft Auto", "city")):
            prompt = f"Build an original 4D game inspired by {label}"
            ir = self.engine.compile_vibe_prompt(prompt)
            self.assertEqual(ir["world"]["kind"], kind)
            self.assertEqual(ir["world"]["dims"], 4)
            self.assertTrue(ir["playtest"]["won"])
            self.assertEqual(ir, self.engine.compile_vibe_prompt(prompt))
            out = self.engine.build_all_targets(ir)
            self.assertTrue(out["web_bundle"].is_file())
            text = out["web_bundle"].read_text()
            self.assertIn("DreamPlay.attach", text)
            self.assertNotIn('src="http', text)
            report = json.loads(subprocess.check_output([sys.executable, str(out["python_runtime"])], timeout=60))
            self.assertTrue(report["won"])
            self.assertEqual(report["kind"], kind)
            self.assertEqual(report["project_id"], ir["project_id"])
            with self.assertRaises(FileExistsError):
                self.engine.build_all_targets(ir)

    def test_telemetry_requires_attestation_and_builds_original(self):
        data = frames()
        with self.assertRaises(PermissionError):
            self.engine.reverse_engineer_from_telemetry("mission", data, original_prompt="city sandbox game")
        receipt = AuthorizationReceipt("PROPRIETARY_USER_OWNED", "owner test fixture",
                                       sha256(canonical_json(data)))
        starter = self.engine.reverse_engineer_from_telemetry("starter", data, receipt)
        self.assertEqual(starter["world"]["kind"], "collect")
        self.assertEqual(starter["world"]["moveSpeed"], 6)
        ir = self.engine.reverse_engineer_from_telemetry(
            "mission", data, receipt, original_prompt="4D city sandbox game with 3 missions")
        self.assertEqual(ir["origin"], "authorized_telemetry_study")
        self.assertEqual(ir["analysis"]["maxObservedHorizontalSpeed"], 6)
        self.assertAlmostEqual(ir["analysis"]["meanObservedVerticalAcceleration"], -9.81)
        self.assertEqual(ir["provenance"]["authorization_status"], "user_attested_not_independently_verified")
        serialized = canonical_json(ir).decode()
        self.assertNotIn("private_actor", serialized)
        self.assertNotIn("owner test fixture", serialized)
        self.assertTrue(ir["playtest"]["won"])
        out = self.engine.build_all_targets(ir)
        self.assertTrue(json.loads(subprocess.check_output(["node", str(out["headless_node"])], timeout=60))["won"])
        data[0]["entities"][0]["vel"][0] = 7
        with self.assertRaises(PermissionError):
            self.engine.reverse_engineer_from_telemetry("changed", data, receipt, original_prompt="race game")

    def test_unauthorized_license_and_malformed_telemetry(self):
        data = frames()
        receipt = AuthorizationReceipt("UNLICENSED_COMMERCIAL_RIP", "invalid source",
                                       sha256(canonical_json(data)))
        with self.assertRaises(PermissionError):
            self.engine.reverse_engineer_from_telemetry("bad", data, receipt, original_prompt="race game")
        data[1]["t"] = 0
        receipt = AuthorizationReceipt("MIT", "synthetic fixture",
                                       sha256(canonical_json(data)))
        with self.assertRaises(ValueError):
            self.engine.reverse_engineer_from_telemetry("bad", data, receipt, original_prompt="race game")

    def test_static_source_is_not_executed_or_copied(self):
        src = self.root / "source"
        src.mkdir()
        sentinel = self.root / "EXECUTED"
        (src / "input.py").write_text(
            f"from pathlib import Path\nPath({str(sentinel)!r}).touch()\n"
            "class ConfidentialActor:\n    def update(self):\n        if True:\n            return 1\n"
        )
        receipt = AuthorizationReceipt("MIT", "synthetic test fixture", source_manifest_sha256(src))
        ir = self.engine.reverse_engineer_authorized_source(
            "fresh_game", src, receipt, original_prompt="original racing game")
        self.assertEqual(ir["analysis"]["classes"], 1)
        self.assertEqual(ir["analysis"]["functions"], 1)
        self.assertNotIn("ConfidentialActor", canonical_json(ir).decode())
        self.assertFalse(sentinel.exists())
        self.assertTrue(ir["playtest"]["won"])
        (src / "link.py").symlink_to(src / "input.py")
        with self.assertRaises(ValueError):
            source_manifest_sha256(src)
        self.assertFalse(sentinel.exists())

    def test_ir_tampering_and_traversal_are_rejected(self):
        with self.assertRaises(ValueError):
            self.engine.compile_vibe_prompt("race game", "../outside")
        ir = self.engine.compile_vibe_prompt("race game")
        ir["world"]["title"] = "tampered"
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.engine.build_all_targets(ir)
        self.assertFalse((self.root / "output").exists())

    def test_unknown_game_is_explicitly_prototype_only(self):
        ir = self.engine.compile_vibe_prompt("make a multiplayer racing game")
        self.assertIn("local prototype only", ir["note"])


if __name__ == "__main__":
    unittest.main()
