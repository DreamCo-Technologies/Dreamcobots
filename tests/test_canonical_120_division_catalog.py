"""Regression tests for the canonical 120 first-class division catalog."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from tools.build_canonical_120_division_catalog import (
    CROSSWALK, DOMAINS, MASTERBOTS, build_catalog, load_json,
)


class Canonical120DivisionCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = (load_json(MASTERBOTS), load_json(DOMAINS), load_json(CROSSWALK))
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
        self.assertTrue(all(row["division_id"].startswith("masterbot-") for row in rows if row["division_type"] == "masterbot"))
        self.assertTrue(all(row["division_id"].startswith("domain-") for row in rows if row["division_type"] == "domain"))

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

    def test_model_ids_must_be_unique_across_masterbots_and_domains(self):
        docs = copy.deepcopy(self.documents)
        shared_id = docs[0]["masterbot_models"][0]["model_id"]
        docs[0]["domain_models"][0]["model_id"] = shared_id
        docs[1]["domains"][0]["model_id"] = shared_id
        with self.assertRaisesRegex(ValueError, "model_id must be non-empty and unique"):
            build_catalog(*docs)

    def test_parameter_count_target_cannot_drift_from_45m_contract(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["parameter_count_target"] = 45038209
        with self.assertRaisesRegex(ValueError, "canonical 45,038,208-parameter target"):
            build_catalog(*docs)

    def test_lineage_optimizer_checkpoint_and_dataset_paths_are_required(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["masterbot_models"][0]["artifacts"].pop("lineage")
        with self.assertRaisesRegex(ValueError, "missing independent lineage artifact path"):
            build_catalog(*docs)

        docs = copy.deepcopy(self.documents)
        docs[1]["domains"][0]["artifacts"].pop("optimizer_state")
        with self.assertRaisesRegex(ValueError, "missing independent optimizer_state artifact path"):
            build_catalog(*docs)

        docs = copy.deepcopy(self.documents)
        docs[0]["domain_models"][0]["artifacts"].pop("checkpoint")
        with self.assertRaisesRegex(ValueError, "missing independent checkpoint artifact path"):
            build_catalog(*docs)

    def test_all_fleet_independence_flags_are_required(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["independence"]["independent_optimizer_state"] = False
        with self.assertRaisesRegex(ValueError, "fleet independence contract"):
            build_catalog(*docs)

        docs = copy.deepcopy(self.documents)
        docs[0]["independence"]["shared_trainable_weights_allowed"] = True
        with self.assertRaisesRegex(ValueError, "shared trainable backbones"):
            build_catalog(*docs)

    def test_domain_registry_must_declare_independent_models(self):
        docs = copy.deepcopy(self.documents)
        docs[1]["independent_models"] = False
        with self.assertRaisesRegex(ValueError, "55-domain registry must declare independent"):
            build_catalog(*docs)

    def test_artifact_paths_remain_planned_until_real_training_evidence_exists(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["masterbot_models"][0]["artifacts"]["status"] = "MATERIALIZED"
        with self.assertRaisesRegex(ValueError, "must remain explicitly uncreated"):
            build_catalog(*docs)

    def test_all_120_model_artifact_roots_are_unique(self):
        docs = copy.deepcopy(self.documents)
        docs[1]["domains"][0]["artifacts"]["root"] = docs[0]["masterbot_models"][0]["artifacts"]["root"]
        with self.assertRaisesRegex(ValueError, "artifact root must be non-empty and unique"):
            build_catalog(*docs)

    def test_masterbot_records_require_full_weight_and_not_trained_state(self):
        docs = copy.deepcopy(self.documents)
        docs[0]["masterbot_models"][0]["training_scope"] = "adapter_only"
        with self.assertRaisesRegex(ValueError, "full-weight training is required"):
            build_catalog(*docs)

        docs = copy.deepcopy(self.documents)
        docs[0]["masterbot_models"][0]["model_status"] = "TRAINED"
        with self.assertRaisesRegex(ValueError, "must not claim that weights have been trained"):
            build_catalog(*docs)

    def test_domain_crosswalk_must_match_domain_registry(self):
        docs = copy.deepcopy(self.documents)
        docs[1]["domains"][0]["masterbot_mapping"]["masterbot_id"] = 999
        with self.assertRaisesRegex(ValueError, "domain registry/crosswalk masterbot_id mismatch"):
            build_catalog(*docs)

    def test_primary_domain_links_must_be_unique_and_owned_by_masterbots_1_to_45(self):
        docs = copy.deepcopy(self.documents)
        primary = [row for row in docs[2]["domains"] if row["mapping_status"] == "approved_exact_name_match"]
        primary[1]["masterbot_id"] = primary[0]["masterbot_id"]
        with self.assertRaisesRegex(ValueError, "45 primary domain links must map uniquely"):
            build_catalog(*docs)

    def test_shared_platform_services_must_be_masterbots_46_through_65(self):
        docs = copy.deepcopy(self.documents)
        primary = next(item for item in docs[2]["masterbots"] if item["masterbot_id"] == 45)
        platform = next(item for item in docs[2]["masterbots"] if item["masterbot_id"] == 65)
        primary["shared_platform_service"] = True
        platform["shared_platform_service"] = False
        with self.assertRaisesRegex(ValueError, "MasterBots 46..65 must be the 20 shared-platform services"):
            build_catalog(*docs)

    def test_crosswalk_must_be_owner_approved_and_fully_resolved(self):
        docs = copy.deepcopy(self.documents)
        docs[2]["status"] = "pending_review"
        with self.assertRaisesRegex(ValueError, "owner-approved identity-attested status"):
            build_catalog(*docs)

        docs = copy.deepcopy(self.documents)
        docs[2]["domains"][0]["review_required"] = True
        with self.assertRaisesRegex(ValueError, "still requires review"):
            build_catalog(*docs)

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
