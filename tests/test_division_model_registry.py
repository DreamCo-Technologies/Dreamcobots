import json
import tempfile
import unittest
from pathlib import Path

from buddy.datasets.training_jobs import create_training_job
from buddy.models.division_model_registry import (
    get_division_model_identity,
    load_division_model_registry,
    validate_division_model_registry,
)


class FakeHub:
    def __init__(self, home, card):
        self.home = Path(home)
        self.card = card

    def get(self, dataset_id):
        return self.card if dataset_id == self.card["dataset_id"] else None


class DivisionModelRegistryTests(unittest.TestCase):
    def test_all_65_divisions_have_independent_model_identities(self):
        payload = load_division_model_registry()
        self.assertEqual(payload["canonical_division_count"], 65)
        self.assertEqual(len(payload["divisions"]), 65)
        self.assertEqual(len({x["model_name"] for x in payload["divisions"]}), 65)
        self.assertEqual(
            len({x["artifacts"]["weights_path"] for x in payload["divisions"]}), 65
        )
        self.assertEqual(
            len({x["artifacts"]["checkpoints_path"] for x in payload["divisions"]}), 65
        )
        self.assertEqual(
            len({x["tokenizer"]["artifact_path"] for x in payload["divisions"]}), 65
        )
        self.assertTrue(
            all(x["parameter_count_target"] == 54_342_144 for x in payload["divisions"])
        )
        self.assertTrue(
            all(
                x["training_scope"] == "all_model_parameters_full_weight"
                for x in payload["divisions"]
            )
        )
        self.assertTrue(
            all(
                x["training_methods"]
                == ["from_scratch", "sft", "continued_pretraining"]
                for x in payload["divisions"]
            )
        )
        self.assertTrue(
            all(
                x["tokenizer"]["strategy"] == "division_owned_native_byte_fallback"
                for x in payload["divisions"]
            )
        )
        self.assertTrue(
            all(x["tokenizer"]["division_owned"] is True for x in payload["divisions"])
        )
        self.assertTrue(
            all(x["tokenizer"]["vocab_size"] == 32000 for x in payload["divisions"])
        )
        self.assertTrue(
            all(x["tokenizer"]["learned_merges"] == 31732 for x in payload["divisions"])
        )
        self.assertTrue(
            all(
                x["tokenizer"]["requires_corpus_learned_tokenizer"] is True
                for x in payload["divisions"]
            )
        )
        self.assertTrue(
            all(x["tokenizer"]["fit_split"] == "train" for x in payload["divisions"])
        )
        self.assertTrue(
            all(x["adapter_only_qualifies"] is False for x in payload["divisions"])
        )
        self.assertTrue(
            all(x["parameter_count_tolerance"] == 0 for x in payload["divisions"])
        )

    def test_owner_approved_crosswalk_is_reconciled_without_inventing_primary_owners(
        self,
    ):
        root = Path(__file__).resolve().parents[1]
        policy = json.loads(
            (root / "config/division-model-training-policy.json").read_text(
                encoding="utf-8"
            )
        )
        crosswalk = json.loads(
            (root / "config/generated/masterbot-55-domain-crosswalk.json").read_text(
                encoding="utf-8"
            )
        )
        approval = json.loads(
            (
                root / "config/review/division-owner-conversation-approval.json"
            ).read_text(encoding="utf-8")
        )
        dataset = policy["dataset_policy"]
        self.assertEqual(approval["status"], "user_approved_github_identity_attested")
        self.assertEqual(approval["approval_record_id"], "chat-approval-2026-12-07-01")
        self.assertEqual(len(approval["exact_name_matches"]), 45)
        self.assertEqual(len(approval["supplemental_collaborators"]), 10)
        self.assertEqual(crosswalk["status"], "owner_approved_github_identity_attested")
        self.assertEqual(crosswalk["counts"]["approved_primary_domain_mappings"], 45)
        self.assertEqual(crosswalk["counts"]["approved_collaborator_mappings"], 10)
        self.assertEqual(crosswalk["counts"]["approved_shared_platform_services"], 20)
        self.assertEqual(crosswalk["counts"]["unresolved_domain_divisions"], 0)
        self.assertEqual(crosswalk["counts"]["unresolved_masterbots"], 0)
        self.assertEqual(dataset["approved_exact_name_primary_mappings"], 45)
        self.assertEqual(dataset["approved_collaborator_mappings"], 10)
        self.assertEqual(dataset["collaborator_only_domain_profiles"], 10)
        self.assertEqual(
            dataset["exact_name_crosswalk_proposals_pending_attestation"], 0
        )
        self.assertEqual(dataset["unassigned_domain_profiles_pending_owner_review"], 0)
        self.assertFalse(dataset["owner_review_required_for_pending_crosswalks"])
        self.assertEqual(
            dataset["owner_approval_record_id"], approval["approval_record_id"]
        )
        primary = [
            row
            for row in crosswalk["domains"]
            if row["mapping_status"] == "approved_exact_name_match"
        ]
        collaborators = [
            row
            for row in crosswalk["domains"]
            if row["mapping_status"] == "approved_collaborator_mapping"
        ]
        self.assertEqual(len(primary), 45)
        self.assertEqual(len(collaborators), 10)
        self.assertTrue(
            all(
                row["masterbot_id"] is None
                and row["collaborator_masterbot_ids"]
                and not row["review_required"]
                for row in collaborators
            )
        )
        self.assertTrue(
            all(
                row["owner_approval"]["approval_record_id"]
                == approval["approval_record_id"]
                for row in crosswalk["domains"]
            )
        )

    def test_identity_contains_versioned_artifacts_and_runtime_gate(self):
        model = get_division_model_identity(1)
        self.assertEqual(model["model_name"], "dreamco/dreamfinance-mini")
        self.assertEqual(model["model_version"], "0.1.0")
        self.assertIn("checkpoints", model["artifacts"]["checkpoints_path"])
        self.assertFalse(model["runtime_policy"]["production_serving_enabled"])
        self.assertEqual(model["model_status"], "SPECIFIED_NOT_TRAINED")

    def test_validator_rejects_shared_weights_directory(self):
        payload = load_division_model_registry()
        payload["divisions"][1]["artifacts"]["weights_path"] = payload["divisions"][0][
            "artifacts"
        ]["weights_path"]
        with self.assertRaisesRegex(ValueError, "weights_path"):
            validate_division_model_registry(payload)

    def test_validator_rejects_shared_tokenizer_runtime(self):
        payload = load_division_model_registry()
        payload["divisions"][0]["tokenizer"]["shared_tokenizer_runtime"] = True
        with self.assertRaisesRegex(
            ValueError, "division requires its own native byte-level BPE tokenizer"
        ):
            validate_division_model_registry(payload)

    def test_validator_rejects_adapter_only_model_contract(self):
        payload = load_division_model_registry()
        payload["divisions"][0]["training_methods"] = ["sft", "lora"]
        with self.assertRaisesRegex(ValueError, "full-weight"):
            validate_division_model_registry(payload)

    def test_validator_rejects_missing_full_weight_scope(self):
        payload = load_division_model_registry()
        payload["divisions"][0]["training_scope"] = "adapter_only"
        with self.assertRaisesRegex(ValueError, "full-weight"):
            validate_division_model_registry(payload)

    def test_validator_rejects_fabricated_training_state(self):
        payload = load_division_model_registry()
        payload["divisions"][0]["model_status"] = "TRAINED"
        with self.assertRaisesRegex(ValueError, "fabricate"):
            validate_division_model_registry(payload)

    def test_training_job_carries_isolated_model_identity_and_database_namespace(self):
        card = {
            "dataset_id": "fixture.dataset",
            "version": 1,
            "content_sha256": "a" * 64,
            "object_path": "objects/fixture.jsonl",
            "split_manifest": {
                "train_sha256": "1" * 64,
                "validation_sha256": "2" * 64,
                "test_sha256": "3" * 64,
            },
            "training_approved": True,
            "rights_status": "VERIFIED",
            "holdout": False,
            "data_plane": "licensed_training",
            "primary_masterbot_id": 1,
            "collaborating_masterbot_ids": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            hub = FakeHub(Path(tmp) / "hub", card)
            job = create_training_job(
                hub,
                "fixture.dataset",
                1,
                "owner/approved-base-model",
                "b" * 40,
                compute_approval_id="compute-approval-1",
                model_license="Apache-2.0",
                model_license_url="https://example.org/license",
                model_license_status="VERIFIED",
                model_license_evidence="model-rights-review-1",
                output_dir=Path(tmp) / "jobs",
            )
            self.assertEqual(
                job["division_model"]["model_name"], "dreamco/dreamfinance-mini"
            )
            self.assertEqual(
                job["division_model"]["database_schema"], "dreamco_division_001"
            )
            self.assertEqual(job["division_model"]["model_version"], "0.1.0")
            self.assertTrue(job["reproducibility"]["checkpoint_hashes_required"])

    def test_training_job_requires_compute_approval(self):
        card = {
            "dataset_id": "fixture.dataset",
            "version": 1,
            "content_sha256": "a" * 64,
            "object_path": "objects/fixture.jsonl",
            "split_manifest": {
                "train_sha256": "1" * 64,
                "validation_sha256": "2" * 64,
                "test_sha256": "3" * 64,
            },
            "training_approved": True,
            "rights_status": "VERIFIED",
            "holdout": False,
            "data_plane": "licensed_training",
            "primary_masterbot_id": 1,
            "collaborating_masterbot_ids": [],
        }
        with tempfile.TemporaryDirectory() as tmp:  # noqa: SIM117
            with self.assertRaisesRegex(Exception, "compute budget approval"):
                create_training_job(
                    FakeHub(Path(tmp) / "hub", card),
                    "fixture.dataset",
                    1,
                    "owner/base",
                    "b" * 40,
                    model_license="Apache-2.0",
                    model_license_url="https://example.org/license",
                    model_license_status="VERIFIED",
                    model_license_evidence="review",
                    output_dir=Path(tmp) / "jobs",
                )


if __name__ == "__main__":
    unittest.main()
