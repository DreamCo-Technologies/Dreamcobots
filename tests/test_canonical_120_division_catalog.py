"""Regression tests for the canonical 120 first-class division catalog."""

from __future__ import annotations

import copy
import unittest

from tools.build_canonical_120_division_catalog import (
    CROSSWALK,
    DOMAINS,
    MASTERBOTS,
    build_catalog,
    load_json,
)


class Canonical120DivisionCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = (
            load_json(MASTERBOTS),
            load_json(DOMAINS),
            load_json(CROSSWALK),
        )
        cls.catalog = build_catalog(*cls.documents)

    def test_every_model_is_a_first_class_division(self):
        rows = self.catalog["divisions"]
        self.assertEqual(120, len(rows))
        self.assertEqual(120, len({row["division_id"] for row in rows}))
        self.assertEqual(120, len({row["model_id"] for row in rows}))

    def test_masterbot_and_domain_divisions_remain_separate(self):
        rows = self.catalog["divisions"]
        self.assertEqual(65, sum(row["division_type"] == "masterbot" for row in rows))
        self.assertEqual(55, sum(row["division_type"] == "domain" for row in rows))
        self.assertTrue(
            all(
                row["division_id"].startswith("masterbot-")
                for row in rows
                if row["division_type"] == "masterbot"
            )
        )
        self.assertTrue(
            all(
                row["division_id"].startswith("domain-")
                for row in rows
                if row["division_type"] == "domain"
            )
        )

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
        self.assertEqual(
            {
                "masterbot_divisions": 65,
                "domain_divisions": 55,
                "total_independent_training_targets": 120,
                "approved_primary_links": 45,
                "approved_collaborator_links": 10,
                "shared_platform_masterbots": 20,
                "unresolved_domain_mappings": 0,
                "unresolved_masterbot_mappings": 0,
            },
            self.catalog["counts"],
        )

    def test_biomedical_domain_numbers_are_separate_from_masterbot_ids(self):
        rows = {
            row["division_name"]: row
            for row in self.catalog["divisions"]
            if row["division_type"] == "domain"
        }
        self.assertEqual(48, rows["DreamHealth"]["crosswalk"]["domain_division_number"])
        self.assertEqual(
            47, rows["DreamScience"]["crosswalk"]["domain_division_number"]
        )

    def test_all_records_keep_independent_full_weight_requirements(self):
        for row in self.catalog["divisions"]:
            with self.subTest(division=row["division_id"]):
                self.assertEqual(
                    "all_model_parameters_full_weight", row["training_scope"]
                )
                self.assertTrue(row["independent_initialization"])
                self.assertFalse(row["shared_trainable_weights"])
                self.assertFalse(row["adapter_only_qualifies"])
                self.assertIn("weights", row["artifacts"])

    def test_shared_platform_masterbots_are_not_domain_divisions(self):
        platform = [
            row
            for row in self.catalog["divisions"]
            if row["division_type"] == "masterbot"
            and row["crosswalk"]["shared_platform_service"]
        ]
        self.assertEqual(20, len(platform))
        self.assertTrue(
            all(
                row["crosswalk"]["available_to_all_domain_divisions"]
                for row in platform
            )
        )
        self.assertFalse(
            any(
                row["division_type"] == "domain"
                and row["crosswalk"].get("shared_platform_service")
                for row in self.catalog["divisions"]
            )
        )

    def test_model_ids_are_unique_across_all_120_records(self):
        docs = copy.deepcopy(self.documents)
        duplicate_id = docs[0]["domain_models"][0]["model_id"]
        docs[0]["masterbot_models"][0]["model_id"] = duplicate_id
        with self.assertRaisesRegex(
            ValueError, "model_id must be non-empty and unique across all 120 targets"
        ):
            build_catalog(*docs)

    def test_masterbot_and_domain_parameter_targets_are_family_specific(self):
        masterbots = [
            row
            for row in self.catalog["divisions"]
            if row["division_type"] == "masterbot"
        ]
        domains = [
            row for row in self.catalog["divisions"] if row["division_type"] == "domain"
        ]
        self.assertEqual(
            {54_342_144}, {row["parameter_count_target"] for row in masterbots}
        )
        self.assertEqual(
            {45_038_208}, {row["parameter_count_target"] for row in domains}
        )

    def test_builder_rejects_noncanonical_family_parameter_targets(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["parameter_count_target"] = 45_038_208
        with self.assertRaisesRegex(ValueError, "APR-021 54,342,144"):
            build_catalog(*docs)

        docs = copy.deepcopy(self.documents)
        docs[1]["parameter_count_target"] = 54_342_144
        with self.assertRaisesRegex(ValueError, "separate 45,038,208"):
            build_catalog(*docs)

    def test_every_model_requires_lineage_optimizer_checkpoint_and_holdout_paths(self):
        for field in ("lineage", "optimizer_state", "checkpoint", "private_holdout"):
            with self.subTest(field=field):
                docs = copy.deepcopy(self.documents)
                docs[0]["masterbot_models"][0]["artifacts"].pop(field)
                with self.assertRaisesRegex(
                    ValueError, "incomplete independent artifact manifest"
                ):
                    build_catalog(*docs)

    def test_all_120_artifact_roots_must_be_unique(self):
        docs = copy.deepcopy(self.documents)
        docs[1]["domains"][0]["artifacts"]["root"] = docs[0]["masterbot_models"][0][
            "artifacts"
        ]["root"]
        with self.assertRaisesRegex(
            ValueError, "artifact root must be unique across all 120 targets"
        ):
            build_catalog(*docs)

    def test_all_independence_flags_are_mandatory(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["independence"]["independent_optimizer_state"] = False
        with self.assertRaisesRegex(
            ValueError,
            "enable every independent full-weight training and artifact flag",
        ):
            build_catalog(*docs)

    def test_domain_registry_must_keep_55_independent_model_identities(self):
        docs = copy.deepcopy(self.documents)
        docs[1]["independent_models"] = False
        with self.assertRaisesRegex(
            ValueError, "55-domain registry must declare independent model identities"
        ):
            build_catalog(*docs)

    def test_artifact_paths_must_remain_planned_until_training_evidence_exists(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["masterbot_models"][0]["artifacts"]["status"] = "MATERIALIZED"
        with self.assertRaisesRegex(
            ValueError, "artifact manifest must remain planned, not created"
        ):
            build_catalog(*docs)

    def test_model_inventory_cannot_claim_training_has_completed(self):
        docs = copy.deepcopy(self.documents)
        docs[1]["domains"][0]["model_status"] = "TRAINED"
        with self.assertRaisesRegex(
            ValueError, "inventory must not claim that weights have been trained"
        ):
            build_catalog(*docs)

    def test_artifact_paths_reject_absolute_and_parent_traversal(self):
        for value in ("/tmp/checkpoint", "../shared/checkpoint"):
            with self.subTest(value=value):
                docs = copy.deepcopy(self.documents)
                docs[0]["masterbot_models"][0]["artifacts"]["checkpoint"] = value
                with self.assertRaisesRegex(
                    ValueError, "artifact path must be safe and repository-relative"
                ):
                    build_catalog(*docs)


if __name__ == "__main__":
    unittest.main()
