"""Tests for Buddy's canonical eight-school and six-technical-tier curriculum scope."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class UniversalDepartmentsAndTechnicalTiersTests(unittest.TestCase):
    def test_exact_school_and_technical_tier_inventory(self):
        manifest = json.loads(
            (ROOT / "config/buddy-universal-departments-and-technical-tiers.json").read_text(encoding="utf-8")
        )
        schools = manifest["universal_departments"]
        tiers = manifest["technical_tiers"]
        self.assertEqual(manifest["schema"], "dreamco.ai_college_universal_departments_and_technical_tiers.v1")
        self.assertEqual(len(schools), 8)
        self.assertEqual(len(tiers), 6)
        self.assertEqual(len({row["id"] for row in schools}), 8)
        self.assertEqual(len({row["id"] for row in tiers}), 6)
        self.assertTrue(all(row["name"] and row["id"] for row in schools))
        self.assertTrue(all(row["name"] and row["id"] and row["scope"] for row in tiers))

    def test_curriculum_keeps_source_rights_and_coverage_gates(self):
        manifest = json.loads(
            (ROOT / "config/buddy-universal-departments-and-technical-tiers.json").read_text(encoding="utf-8")
        )
        sources = {row["name"] for row in manifest["source_integrations"]}
        self.assertTrue({"O*NET", "Hugging Face", "freeCodeCamp"}.issubset(sources))
        self.assertEqual(manifest["coverage_policy"]["course_and_lesson_coverage"], "not_yet_verified")
        self.assertEqual(manifest["coverage_policy"]["holdout_assessment_coverage"], "not_yet_verified")
        self.assertTrue(manifest["coverage_policy"]["owner_review_required"])
        self.assertEqual(manifest["competency_progression"]["levels_count"], 6)


if __name__ == "__main__":
    unittest.main()
