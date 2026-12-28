import json
import tempfile
import unittest
from pathlib import Path

from buddy.datasets.transformers_runner import (
    TrainingExecutionError,
    _hash_tree,
    _load_rows,
    _require_legacy_execution_authorization,
    validate_job,
)


def valid_job():
    return {
        "schema": "dreamco.model_training_job.v1",
        "job_id": "train-transformers-runner-001",
        "execution_status": "NOT_EXECUTED",
        "compute_approval_id": "compute-approval-1",
        "status": "APPROVED_REQUEST_READY_FOR_EXPLICIT_RUN",
        "ready_for_explicit_run": True,
        "base_model_revision": "a" * 40,
        "tokenizer_revision": "a" * 40,
        "tested_commit_sha": "b" * 40,
        "model_license": "Apache-2.0",
        "model_license_url": "https://example.org/model-license",
        "model_license_status": "VERIFIED",
        "model_license_evidence": "review-1",
        "training_method": "full_weight_sft",
        "training_config": {
            "target_parameter_count": 54342144,
            "train_all_parameters": True,
            "adapter_only": False,
        },
        "division_model": {
            "model_name": "dreamco/dreamfinance-mini",
            "model_version": "0.1.0",
            "division_slug": "dreamfinance",
            "artifact_root": "artifacts/division-models/dreamfinance",
            "database_schema": "dreamco_division_001",
            "target_parameter_count": 54342144,
            "trainable_weight_scope": "all_model_parameters",
            "adapter_only_qualifies": False,
        },
    }


class TransformersRunnerContractTests(unittest.TestCase):
    def test_legacy_execution_cannot_bypass_signed_native_run(self):
        with self.assertRaisesRegex(
            TrainingExecutionError, "signed per-model authorization"
        ):
            _require_legacy_execution_authorization()

    def test_training_worker_rejects_private_test_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            dataset = Path(temp) / "training.jsonl"
            dataset.write_text(
                json.dumps({"split": "test", "masterbot_id": 1, "text": "private"})
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(TrainingExecutionError, "private holdout"):
                _load_rows(dataset)

    def test_artifact_hashing_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "artifacts"
            root.mkdir()
            outside = Path(temp) / "outside.txt"
            outside.write_text("outside", encoding="utf-8")
            (root / "linked.txt").symlink_to(outside)
            with self.assertRaisesRegex(TrainingExecutionError, "Symlink artifacts"):
                _hash_tree(root)

    def test_adapter_only_method_is_rejected_before_dataset_access(self):
        job = valid_job()
        job["training_method"] = "lora"
        with self.assertRaisesRegex(TrainingExecutionError, "all model weights"):
            validate_job(job, "compute-approval-1")

    def test_wrong_parameter_count_is_rejected_before_dataset_access(self):
        job = valid_job()
        job["division_model"]["target_parameter_count"] = 25000000
        with self.assertRaisesRegex(
            TrainingExecutionError, "independent 54.342M full-weight"
        ):
            validate_job(job, "compute-approval-1")

    def test_frozen_or_adapter_only_configuration_is_rejected(self):
        job = valid_job()
        job["training_config"]["train_all_parameters"] = False
        with self.assertRaisesRegex(TrainingExecutionError, "54,342,144-parameter"):
            validate_job(job, "compute-approval-1")


if __name__ == "__main__":
    unittest.main()
