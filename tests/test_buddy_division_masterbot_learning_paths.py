import json
import unittest
from pathlib import Path

from tools.validate_buddy_division_masterbot_learning_paths import validate

ROOT = Path(__file__).resolve().parents[1]


class DivisionMasterbotLearningPathTests(unittest.TestCase):
    def setUp(self):
        approval = {
            "approval_record_id": "approved-1",
            "repository_permission": "admin",
        }
        counts = {
            "masterbots": 2,
            "domain_divisions": 2,
            "approved_primary_domain_mappings": 1,
            "approved_collaborator_mappings": 1,
            "approved_shared_platform_services": 1,
            "domains_without_primary_owner": 1,
            "unresolved_domain_divisions": 0,
            "unresolved_masterbots": 0,
        }
        self.registry = {
            "divisions": [{"id": 1, "name": "MB1"}, {"id": 2, "name": "MB2"}]
        }
        self.crosswalk = {
            "status": "owner_approved_github_identity_attested",
            "counts": counts,
            "domains": [
                {
                    "domain_id": "alpha",
                    "domain_name": "Alpha",
                    "masterbot_id": 1,
                    "masterbot_name": "MB1",
                    "mapping_status": "approved_exact_name_match",
                    "collaborator_masterbot_ids": [],
                    "collaborator_masterbot_names": [],
                    "related_primary_domain": None,
                    "review_required": False,
                    "owner_approval": approval,
                },
                {
                    "domain_id": "beta",
                    "domain_name": "Beta",
                    "masterbot_id": None,
                    "masterbot_name": None,
                    "mapping_status": "approved_collaborator_mapping",
                    "collaborator_masterbot_ids": [1],
                    "collaborator_masterbot_names": ["MB1"],
                    "related_primary_domain": "Alpha",
                    "review_required": False,
                    "owner_approval": approval,
                },
            ],
            "masterbots": [
                {
                    "masterbot_id": 1,
                    "masterbot_name": "MB1",
                    "primary_domain_id": "alpha",
                    "primary_domain_name": "Alpha",
                    "mapping_status": "approved_primary_domain_owner",
                    "collaborator_domain_ids": ["beta"],
                    "shared_platform_service": False,
                    "available_to_all_domain_divisions": False,
                    "review_required": False,
                    "owner_approval": approval,
                },
                {
                    "masterbot_id": 2,
                    "masterbot_name": "MB2",
                    "primary_domain_id": None,
                    "primary_domain_name": None,
                    "mapping_status": "approved_shared_platform_service",
                    "collaborator_domain_ids": [],
                    "shared_platform_service": True,
                    "available_to_all_domain_divisions": True,
                    "review_required": False,
                    "owner_approval": approval,
                },
            ],
        }
        self.contract = """export const DIVISION_DOMAIN_PROFILES: Record<string, DivisionDomainProfile> = {
  Alpha: {
    purpose: "Purpose", serves: ["users"], outcome: "Outcome", boundary: "Boundary", focusAreas: ["area"],
  },
  Beta: {
    purpose: "Purpose", serves: ["users"], outcome: "Outcome", boundary: "Boundary", focusAreas: ["area"],
  },
};"""
        stages = [
            "mission_and_boundaries",
            "domain_fundamentals",
            "tools_and_software",
            "professional_workflows",
            "specialist_capabilities",
            "benchmark_and_transfer",
            "instructor_and_improvement",
        ]
        self.paths = {
            "schema": "dreamco.division_masterbot_ordered_learning_paths.v1",
            "crosswalk_ref": "config/generated/masterbot-55-domain-crosswalk.json",
            "crosswalk_status": self.crosswalk["status"],
            "crosswalk_counts": counts,
            "approval_record_ref": "config/review/division-owner-conversation-approval.json",
            "stage_template": [{"id": x} for x in stages],
            "divisions": [
                {
                    "division_id": "alpha",
                    "division_name": "Alpha",
                    "purpose": "P",
                    "outcome": "O",
                    "boundary": "B",
                    "focus_areas": ["x"],
                    "masterbot_mapping": {
                        "primary_masterbot_id": 1,
                        "primary_masterbot_name": "MB1",
                        "status": "approved_exact_name_match",
                        "collaborator_masterbot_ids": [],
                        "collaborator_masterbot_names": [],
                        "related_primary_domain": None,
                        "review_required": False,
                        "owner_approval": approval,
                    },
                },
                {
                    "division_id": "beta",
                    "division_name": "Beta",
                    "purpose": "P",
                    "outcome": "O",
                    "boundary": "B",
                    "focus_areas": ["x"],
                    "masterbot_mapping": {
                        "primary_masterbot_id": None,
                        "primary_masterbot_name": None,
                        "status": "approved_collaborator_mapping",
                        "collaborator_masterbot_ids": [1],
                        "collaborator_masterbot_names": ["MB1"],
                        "related_primary_domain": "Alpha",
                        "review_required": False,
                        "owner_approval": approval,
                    },
                },
            ],
            "masterbot_lanes": [
                {
                    "masterbot_id": 1,
                    "masterbot_name": "MB1",
                    "mapping_truth": self.crosswalk["status"],
                    "division_mapping": {
                        "domain_id": "alpha",
                        "domain_name": "Alpha",
                        "status": "approved_primary_domain_owner",
                        "review_required": False,
                        "owner_approval": approval,
                        "collaborator_domain_ids": ["beta"],
                        "shared_platform_service": False,
                        "available_to_all_domain_divisions": False,
                    },
                },
                {
                    "masterbot_id": 2,
                    "masterbot_name": "MB2",
                    "mapping_truth": self.crosswalk["status"],
                    "division_mapping": {
                        "domain_id": None,
                        "domain_name": None,
                        "status": "approved_shared_platform_service",
                        "review_required": False,
                        "owner_approval": approval,
                        "collaborator_domain_ids": [],
                        "shared_platform_service": True,
                        "available_to_all_domain_divisions": True,
                    },
                },
            ],
            "ownership_policy": {
                "exact_name_match_is_proposal_only": True,
                "explicit_owner_approval_overrides_proposal_only": True,
                "approved_crosswalk_required": True,
                "owner_approval_required_before_privileged_routing": True,
                "unresolved_mappings_remain_unresolved": True,
            },
        }

    def test_exact_canonical_coverage_matches_approved_crosswalk(self):
        self.assertEqual(
            validate(self.paths, self.registry, self.crosswalk, self.contract), []
        )

    def test_missing_division_is_detected(self):
        self.paths["divisions"].pop()
        self.assertTrue(
            any(
                "division coverage mismatch" in e
                for e in validate(
                    self.paths, self.registry, self.crosswalk, self.contract
                )
            )
        )

    def test_duplicate_masterbot_lane_is_rejected(self):
        self.paths["masterbot_lanes"][1]["masterbot_id"] = 1
        self.assertTrue(
            any(
                "unique" in e
                for e in validate(
                    self.paths, self.registry, self.crosswalk, self.contract
                )
            )
        )

    def test_learning_path_cannot_revert_approved_mapping_to_proposal(self):
        self.paths["masterbot_lanes"][0]["division_mapping"]["review_required"] = True
        self.assertTrue(
            any(
                "review_required does not match" in e
                for e in validate(
                    self.paths, self.registry, self.crosswalk, self.contract
                )
            )
        )

    def test_unapproved_crosswalk_is_rejected(self):
        self.crosswalk["status"] = "proposed_requires_owner_review"
        self.assertTrue(
            any(
                "not owner-approved" in e
                for e in validate(
                    self.paths, self.registry, self.crosswalk, self.contract
                )
            )
        )

    def test_repository_learning_paths_match_the_approved_crosswalk(self):
        paths = json.loads(
            (ROOT / "config/buddy-division-masterbot-learning-paths.json").read_text()
        )
        registry = json.loads((ROOT / "config/masterbot-65-registry.json").read_text())
        crosswalk = json.loads(
            (ROOT / "config/generated/masterbot-55-domain-crosswalk.json").read_text()
        )
        contract = (ROOT / "shared/division-production-contract.ts").read_text()
        self.assertEqual(validate(paths, registry, crosswalk, contract), [])

    def test_120_model_targets_remain_independent_65_plus_55_records(self):
        fleet = json.loads((ROOT / "config/model-fleet-120-registry.json").read_text())
        crosswalk = json.loads(
            (ROOT / "config/generated/masterbot-55-domain-crosswalk.json").read_text()
        )
        masterbots = fleet["masterbot_models"]
        domains = fleet["domain_models"]
        masterbot_ids = {row["model_id"] for row in masterbots}
        domain_ids = {row["model_id"] for row in domains}
        self.assertEqual(len(masterbots), 65)
        self.assertEqual(len(domains), 55)
        self.assertEqual(len(masterbot_ids | domain_ids), 120)
        self.assertFalse(masterbot_ids & domain_ids)
        self.assertTrue(
            all(
                row["model_status"] == "SPECIFIED_NOT_TRAINED"
                for row in masterbots + domains
            )
        )
        all_targets = masterbots + domains
        self.assertTrue(
            all(row["shared_trainable_weights"] is False for row in all_targets)
        )
        self.assertTrue(
            all(row["adapter_only_qualifies"] is False for row in all_targets)
        )
        self.assertTrue(
            all(row["parameter_count_target"] == 54342144 for row in all_targets)
        )
        self.assertTrue(
            all(row["parameter_count_tolerance"] == 0 for row in all_targets)
        )
        self.assertTrue(
            all(row["independent_initialization"] is True for row in all_targets)
        )
        self.assertTrue(
            all(
                row["training_scope"] == "all_model_parameters_full_weight"
                for row in all_targets
            )
        )
        artifact_roots = [row["artifacts"]["root"] for row in all_targets]
        self.assertEqual(len(artifact_roots), 120)
        self.assertEqual(len(set(artifact_roots)), 120)
        for row in all_targets:
            self.assertTrue(row["artifacts"]["weights"])
            self.assertTrue(row["artifacts"]["tokenizer"])
            self.assertTrue(row["artifacts"]["training_receipt"])
            self.assertTrue(row["artifacts"]["private_holdout"])
            self.assertIn("rights-cleared", " ".join(row["requirements"]))
        self.assertEqual(crosswalk["counts"]["masterbots"], 65)
        self.assertEqual(crosswalk["counts"]["domain_divisions"], 55)
        self.assertEqual(crosswalk["counts"]["approved_primary_domain_mappings"], 45)
        self.assertEqual(crosswalk["counts"]["approved_collaborator_mappings"], 10)
        self.assertEqual(crosswalk["counts"]["approved_shared_platform_services"], 20)
        self.assertEqual(crosswalk["counts"]["unresolved_domain_divisions"], 0)
        self.assertEqual(crosswalk["counts"]["unresolved_masterbots"], 0)
        domain_crosswalk = {row["domain_id"]: row for row in crosswalk["domains"]}
        for model in domains:
            approved = domain_crosswalk[model["domain_id"]]
            mapping = model["masterbot_mapping"]
            self.assertEqual(mapping["mapping_status"], approved["mapping_status"])
            self.assertEqual(mapping.get("masterbot_id"), approved.get("masterbot_id"))
            self.assertEqual(
                mapping.get("collaborator_masterbot_ids", []),
                approved.get("collaborator_masterbot_ids", []),
            )


if __name__ == "__main__":
    unittest.main()
