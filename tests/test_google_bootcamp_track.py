"""Integrity tests for the independent DreamCo Google Bootcamp track."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "registry" / "google_bootcamp_track.json"


class GoogleBootcampTrackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_exact_fifteen_modules(self):
        modules = self.data["modules"]
        expected = [f"GCAP-{i:03d}" for i in range(1, 16)]
        self.assertEqual([m["id"] for m in modules], expected)
        self.assertEqual([m["capability_id"] for m in modules], expected)
        self.assertEqual(len({m["requested_division_id"] for m in modules}), 11)

    def test_dreamco_taxonomy_and_no_external_category_dependency(self):
        ownership = self.data["curriculum_ownership"]
        self.assertEqual(
            ownership["taxonomy_path"], "data/sources/category_taxonomy.json"
        )
        self.assertEqual(ownership["external_category_dependencies"], [])
        self.assertTrue(ownership["preserve_existing_bootcamp"])

    def test_missing_300_base_is_not_fabricated(self):
        target = self.data["capability_target"]
        self.assertEqual(target["base_capability_ids"]["verified_count"], 0)
        self.assertEqual(target["additive_capability_ids"]["registered_count"], 15)
        self.assertEqual(target["target_total"], 315)
        self.assertEqual(target["current_registered_total"], 15)
        self.assertEqual(target["current_verified_total"], 0)
        self.assertEqual(
            target["release_status"],
            "blocked_until_CAP_001_to_300_source_is_imported_and_validated",
        )

    def test_division_mappings_are_not_guessed(self):
        policy = self.data["division_mapping_policy"]
        self.assertEqual(
            policy["current_main_registry_resolution"], "pending_owner_crosswalk"
        )
        self.assertTrue(
            all(m["canonical_division"] is None for m in self.data["modules"])
        )

    def test_study_plan_and_acceptance_fields_exist(self):
        self.assertTrue((ROOT / self.data["study_plan_document"]).is_file())
        for module in self.data["modules"]:
            for field in (
                "objective",
                "technical_scope",
                "practice_lab",
                "acceptance_evidence",
                "safety_boundary",
            ):
                self.assertTrue(
                    module[field].strip(), f"{module['id']} missing {field}"
                )


if __name__ == "__main__":
    unittest.main()
