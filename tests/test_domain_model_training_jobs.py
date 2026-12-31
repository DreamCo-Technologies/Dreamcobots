import tempfile
import unittest
from pathlib import Path

from buddy.datasets.domain_training_jobs import (
    TARGET_PARAMETERS,
    create_domain_training_job,
    get_domain_model_identity,
)
from buddy.datasets.hub import DatasetPolicyError


class FakeHub:
    def __init__(self, cards):
        self.cards = cards
        self.home = Path(tempfile.gettempdir())

    def get(self, dataset_id):
        return self.cards.get(dataset_id)


def sha(ch):
    return ch * 64


class DomainTrainingJobTests(unittest.TestCase):
    def cards(self, domain_id="dreamfinance"):
        train = {
            "dataset_id": "domain-train",
            "domain_id": domain_id,
            "version": "1.0.0",
            "training_approved": True,
            "rights_status": "VERIFIED",
            "content_sha256": sha("a"),
            "object_path": "objects/domain-train",
            "split_manifest": {
                "train_sha256": sha("b"),
                "validation_sha256": sha("c"),
                "test_sha256": sha("d"),
            },
            "private_holdout_dataset_id": "domain-holdout",
        }
        holdout = {
            "dataset_id": "domain-holdout",
            "domain_id": domain_id,
            "version": "1.0.0",
            "training_approved": False,
            "evaluation_approved": True,
            "rights_status": "VERIFIED",
            "privacy_review": "PASSED",
            "rights_evidence": "rights-review:domain-holdout",
            "data_plane": "evaluation_only_holdout",
            "holdout": True,
            "content_sha256": sha("e"),
            "object_path": "objects/domain-holdout",
            "split_manifest": {"test_sha256": sha("f")},
        }
        return {"domain-train": train, "domain-holdout": holdout}


class DomainModelTrainingTests(DomainTrainingJobTests):
    def test_all_55_domains_have_independent_54342144_targets(self):
        import json

        from buddy.datasets.domain_training_jobs import DOMAIN_REGISTRY

        payload = json.loads(DOMAIN_REGISTRY.read_text(encoding="utf-8"))
        self.assertEqual(payload["canonical_count"], 55)
        self.assertEqual(len(payload["domains"]), 55)
        self.assertEqual(len({x["model_id"] for x in payload["domains"]}), 55)
        self.assertTrue(
            all(
                x["parameter_count_target"] == TARGET_PARAMETERS
                for x in payload["domains"]
            )
        )
        self.assertTrue(
            all(x["shared_trainable_weights"] is False for x in payload["domains"])
        )

    def test_domain_training_job_is_independent_and_not_executed(self):
        identity = get_domain_model_identity("dreamfinance")
        self.assertEqual(identity["parameter_count_target"], TARGET_PARAMETERS)
        with tempfile.TemporaryDirectory() as temp:
            job = create_domain_training_job(
                FakeHub(self.cards()),
                "domain-train",
                "dreamfinance",
                compute_approval_id="budget-approval-001",
                output_dir=temp,
            )
            self.assertEqual(job["target_parameter_count"], 54_342_144)
            self.assertEqual(job["training_scope"], "all_model_parameters_full_weight")
            self.assertEqual(job["execution_status"], "NOT_EXECUTED")
            self.assertFalse(job["weights_updated"])
            self.assertTrue(Path(job["manifest_path"]).is_file())

    def test_wrong_domain_dataset_is_rejected(self):
        with self.assertRaisesRegex(DatasetPolicyError, "not assigned to this domain"):
            create_domain_training_job(
                FakeHub(self.cards("dreamretail")),
                "domain-train",
                "dreamfinance",
                compute_approval_id="budget-approval-001",
            )

    def test_missing_private_holdout_is_rejected(self):
        cards = self.cards()
        cards["domain-train"].pop("private_holdout_dataset_id")
        with self.assertRaisesRegex(DatasetPolicyError, "separate private holdout"):
            create_domain_training_job(
                FakeHub(cards),
                "domain-train",
                "dreamfinance",
                compute_approval_id="budget-approval-001",
            )


if __name__ == "__main__":
    unittest.main()
