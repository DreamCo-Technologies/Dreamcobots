from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from tools.sync_freecodecamp_learning_inventory import build_payloads

ROOT = Path(__file__).resolve().parents[1]


class OptionalExternalReferenceInventoryTests(unittest.TestCase):
    def test_inventory_is_metadata_only_and_separate_from_canonical_policy(self):
        learning, optional = build_payloads()
        source = optional["sources"]["freeCodeCamp"]
        self.assertEqual(learning["youtube_video_inventory"]["observed_video_count"], source["observed_video_count"])
        self.assertIn(source["inventory_status"], {"complete", "partial"})
        self.assertTrue(source["reference_only"])
        self.assertTrue(source["not_part_of_canonical_taxonomy"])
        self.assertTrue(source["not_a_course_track"])
        self.assertTrue(source["not_a_curriculum_dependency"])
        self.assertFalse(source["training_permission"])
        self.assertFalse(source["learner_visible"])
        policy = json.loads((ROOT / "config/buddy-continuous-study-policy.json").read_text(encoding="utf-8"))
        self.assertNotIn("freecodecamp_video_count", policy["study_assets"])
        self.assertNotIn("freecodecamp_video_inventory_status", policy["study_assets"])
        self.assertNotIn("freeCodeCamp", policy["study_assets"]["course_track_rule"])
        self.assertNotIn("Hugging Face", policy["study_assets"]["course_track_rule"])

    def test_partial_inventory_never_claims_complete(self):
        learning, optional = build_payloads()
        if learning["youtube_video_inventory"]["expected_entry_count"] is None:
            self.assertFalse(learning["youtube_video_inventory"]["inventory_complete"])
            self.assertEqual(learning["youtube_video_inventory"]["inventory_status"], "partial")
            self.assertEqual(optional["sources"]["freeCodeCamp"]["inventory_status"], "partial")

    def test_cli_imports_repository_packages_when_run_from_tools_path(self):
        result = subprocess.run(
            [sys.executable, "tools/sync_freecodecamp_learning_inventory.py", "--check"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
