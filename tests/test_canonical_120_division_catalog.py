"""Regression tests for the canonical 120 first-class division catalog."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.build_canonical_120_division_catalog import (
    CROSSWALK, DOMAINS, MASTERBOTS, build_catalog, load_json,
)


class Canonical120DivisionCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = build_catalog(load_json(MASTERBOTS), load_json(DOMAINS), load_json(CROSSWALK))

    def test_every_model_is_a_first_class_division(self):
        rows = self.catalog["divisions"]
        self.assertEqual(120, len(rows))
        self.assertEqual(120, len({row["division_id"] for row in rows}))
        self.assertEqual(120, len({row["model_id"] for row in rows}))

    def test_masterbot_and_domain_divisions_remain_separate(self):
        rows = self.catalog["divisions"]
        self.assertEqual(65, sum(row["division_type"] == "masterbot" for row in rows))
        self.assertEqual(55, sum(row["division_type"] == "domain" for row in rows))
        self.assertTrue(all(row["division_id"].startswith("masterbot-") for row in rows if row["division_type"] == "masterbot"))
        self.assertTrue(all(row["division_id"].startswith("domain-") for row in rows if row["division_type"] == "domain"))

    def test_builder_rejects_non_independent_or_falsely_trained_rows(self):
        masterbots = load_json(MASTERBOTS)
        domains = load_json(DOMAINS)
        crosswalk = load_json(CROSSWALK)
        masterbots["masterbot_models"][0]["shared_trainable_weights"] = True
        with self.assertRaisesRegex(ValueError, "shared trainable"):
            build_catalog(masterbots, domains, crosswalk)

        masterbots = load_json(MASTERBOTS)
        masterbots["masterbot_models"][0]["model_status"] = "TRAINED"
        with self.assertRaisesRegex(ValueError, "must not claim"):
            build_catalog(masterbots, domains, crosswalk)

    def test_approved_crosswalk_counts_are_preserved(self):
        self.assertEqual({
            "masterbot_divisions": 65,
            "domain_divisions": 55,
            "total_independent_training_targets": 120,
            "approved_primary_links": 45,
            "approved_collaborator_links": 10,
            "shared_platform_masterbots": 20,
            "unresolved_domain_mappings": 0,
            "unresolved_masterbot_mappings": 0,
        }, self.catalog["counts"])

    def test_biomedical_domain_numbers_are_separate_from_masterbot_ids(self):
        rows = {row["division_name"]: row for row in self.catalog["divisions"] if row["division_type"] == "domain"}
        self.assertEqual(48, rows["DreamHealth"]["crosswalk"]["domain_division_number"])
        self.assertEqual(47, rows["DreamScience"]["crosswalk"]["domain_division_number"])

    def test_all_records_keep_independent_full_weight_requirements(self):
        for row in self.catalog["divisions"]:
            with self.subTest(division=row["division_id"]):
                self.assertEqual("all_model_parameters_full_weight", row["training_scope"])
                self.assertTrue(row["independent_initialization"])
                self.assertFalse(row["shared_trainable_weights"])
                self.assertFalse(row["adapter_only_qualifies"])
                self.assertIn("weights", row["artifacts"])

    def test_shared_platform_masterbots_are_not_domain_divisions(self):
        platform = [
            row for row in self.catalog["divisions"]
            if row["division_type"] == "masterbot" and row["crosswalk"]["shared_platform_service"]
        ]
        self.assertEqual(20, len(platform))
        self.assertTrue(all(row["crosswalk"]["available_to_all_domain_divisions"] for row in platform))
        self.assertFalse(any(row["division_type"] == "domain" and row["crosswalk"].get("shared_platform_service") for row in self.catalog["divisions"]))


if __name__ == "__main__":
    unittest.main()
