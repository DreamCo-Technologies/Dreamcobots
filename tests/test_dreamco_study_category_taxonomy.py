"""Contract tests for DreamCo's independently authored study-category taxonomy."""
from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TAXONOMY_PATH = ROOT / "data" / "sources" / "category_taxonomy.json"
EXPECTED_COUNTS = {
    "software_engineering": 14,
    "occupational_domains": 12,
    "ai_modalities": 8,
}


class DreamCoStudyCategoryTaxonomyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))

    def test_schema_version_and_exact_pillar_set(self) -> None:
        self.assertEqual(self.taxonomy.get("schema_version"), "DREAMCO-TAXONOMY-v1")
        self.assertEqual(set(self.taxonomy.get("pillars", {})), set(EXPECTED_COUNTS))

    def test_each_pillar_has_expected_nonempty_category_count(self) -> None:
        pillars = self.taxonomy["pillars"]
        for pillar, expected_count in EXPECTED_COUNTS.items():
            with self.subTest(pillar=pillar):
                categories = pillars[pillar]
                self.assertIsInstance(categories, list)
                self.assertEqual(len(categories), expected_count)
                self.assertTrue(all(isinstance(item, str) and item.strip() for item in categories))

    def test_category_labels_are_unique_after_normalization(self) -> None:
        labels = [
            label.strip().casefold()
            for categories in self.taxonomy["pillars"].values()
            for label in categories
        ]
        self.assertEqual(len(labels), len(set(labels)), "Category labels must not be duplicated.")

    def test_provenance_and_commercial_claim_gates_are_explicit(self) -> None:
        self.assertIn("provenance_policy", self.taxonomy)
        policy = self.taxonomy["provenance_policy"]
        for field in (
            "authoring_method",
            "external_source_use",
            "commercial_release_gate",
            "course_content_rule",
        ):
            with self.subTest(field=field):
                self.assertTrue(str(policy.get(field, "")).strip())
        self.assertIn("legal approval", policy["commercial_release_gate"].lower())
        self.assertIn("do not copy", policy["external_source_use"].lower())

    def test_taxonomy_does_not_claim_unreviewed_exclusive_ownership(self) -> None:
        ownership = self.taxonomy.get("ip_ownership", "").lower()
        self.assertIn("legal review required", ownership)
        self.assertNotIn("100% proprietary", ownership)


if __name__ == "__main__":
    unittest.main()
