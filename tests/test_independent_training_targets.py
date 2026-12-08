import copy
import unittest

from scripts.validate_independent_training_targets import (
    ContractError,
    _load,
    validate_documents,
    validate_repository,
    ROOT,
    MASTERBOTS_PATH,
    MASTERBOT_MODELS_PATH,
    DOMAIN_MODELS_PATH,
    CROSSWALK_PATH,
)


class IndependentTrainingTargetContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = (
            _load(MASTERBOTS_PATH),
            _load(MASTERBOT_MODELS_PATH),
            _load(DOMAIN_MODELS_PATH),
            _load(CROSSWALK_PATH),
        )

    def test_repository_has_65_masterbot_plus_55_domain_targets(self):
        report = validate_repository()
        self.assertEqual(report["independent_training_targets"], 120)
        self.assertEqual(report["masterbot_model_records"], 65)
        self.assertEqual(report["domain_model_records"], 55)
        self.assertEqual(report["training_executed"], 0)
        self.assertFalse(report["production_ready"])

    def test_approved_crosswalk_is_45_primary_10_collaborator_20_platform(self):
        report = validate_repository()
        crosswalk = report["crosswalk"]
        self.assertEqual(crosswalk["approved_primary_domain_mappings"], 45)
        self.assertEqual(crosswalk["approved_collaborator_mappings"], 10)
        self.assertEqual(crosswalk["approved_shared_platform_services"], 20)
        self.assertEqual(crosswalk["unresolved_domain_divisions"], 0)
        self.assertEqual(crosswalk["unresolved_masterbots"], 0)
        self.assertEqual(crosswalk["domains_without_primary_owner"], 10)

    def test_domain_models_cannot_share_model_identity_or_artifact_root(self):
        docs = copy.deepcopy(self.documents)
        docs[2]["domains"][1]["model_id"] = docs[2]["domains"][0]["model_id"]
        with self.assertRaisesRegex(ContractError, "Domain IDs, model IDs, and artifact roots"):
            validate_documents(*docs)

    def test_masterbot_models_cannot_share_checkpoint_namespace(self):
        docs = copy.deepcopy(self.documents)
        docs[1]["records"][1]["training"]["checkpoint_key_template"] = (
            docs[1]["records"][0]["training"]["checkpoint_key_template"]
        )
        with self.assertRaisesRegex(ContractError, "checkpoint namespaces must be unique"):
            validate_documents(*docs)

    def test_domain_models_cannot_be_adapter_only(self):
        docs = copy.deepcopy(self.documents)
        docs[2]["domains"][0]["adapter_only_qualifies"] = True
        with self.assertRaisesRegex(ContractError, "full-weight training"):
            validate_documents(*docs)

    def test_crosswalk_must_have_zero_unresolved_mappings(self):
        docs = copy.deepcopy(self.documents)
        docs[3]["counts"]["unresolved_domain_divisions"] = 1
        with self.assertRaisesRegex(ContractError, "unresolved_domain_divisions must be 0"):
            validate_documents(*docs)

    def test_collaborator_domain_is_not_promoted_to_primary_owner(self):
        docs = copy.deepcopy(self.documents)
        collaborator = next(
            row for row in docs[3]["domains"]
            if row["mapping_status"] == "approved_collaborator_mapping"
        )
        collaborator["masterbot_id"] = collaborator["collaborator_masterbot_ids"][0]
        with self.assertRaisesRegex(ContractError, "cannot be counted as a second primary link"):
            validate_documents(*docs)

    def test_legacy_mapping_artifacts_cannot_override_approved_crosswalk(self):
        report = validate_repository()
        alignment = report["mapping_artifact_alignment"]
        self.assertEqual(alignment["approved_crosswalk_status"], "owner_approved_github_identity_attested")
        self.assertEqual(alignment["reconciliation_status"], "owner_approved_crosswalk_aligned_zero_unresolved")
        self.assertTrue(alignment["training_policy_aligned"])
        self.assertTrue(alignment["legacy_45_domain_crosswalk_superseded"])
        self.assertTrue(alignment["historical_owner_review_queue_superseded"])
        self.assertEqual(alignment["unresolved_domain_mappings"], 0)
        self.assertEqual(alignment["unresolved_masterbot_mappings"], 0)

    def test_no_training_or_production_claim_is_derived_from_inventory(self):
        report = validate_repository()
        self.assertEqual(report["status"], "INVENTORY_CONTRACT_VALIDATED_NOT_TRAINED")
        self.assertEqual(report["training_executed"], 0)
        self.assertFalse(report["production_ready"])


if __name__ == "__main__":
    unittest.main()
