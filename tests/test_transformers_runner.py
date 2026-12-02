import unittest
from buddy.datasets.transformers_runner import TrainingExecutionError, validate_job


def valid_job():
    return {
        "schema": "dreamco.model_training_job.v1",
        "job_id": "train-transformers-runner-001",
        "execution_status": "NOT_EXECUTED",
        "compute_approval_id": "compute-approval-1",
        "base_model_revision": "a" * 40,
        "tokenizer_revision": "a" * 40,
        "tested_commit_sha": "b" * 40,
        "model_license": "Apache-2.0",
        "model_license_url": "https://example.org/model-license",
        "model_license_status": "VERIFIED",
        "model_license_evidence": "review-1",
        "training_method": "full_weight_sft",
        "training_config": {
            "target_parameter_count": 45000000,
            "train_all_parameters": True,
            "adapter_only": False,
        },
        "division_model": {
            "model_name": "dreamco/dreamfinance-mini",
            "model_version": "0.1.0",
            "division_slug": "dreamfinance",
            "artifact_root": "artifacts/division-models/dreamfinance",
            "database_schema": "dreamco_division_001",
            "target_parameter_count": 45000000,
            "trainable_weight_scope": "all_model_parameters",
            "adapter_only_qualifies": False,
        },
    }


class TransformersRunnerContractTests(unittest.TestCase):
    def test_adapter_only_method_is_rejected_before_dataset_access(self):
        job = valid_job()
        job["training_method"] = "lora"
        with self.assertRaisesRegex(TrainingExecutionError, "all model weights"):
            validate_job(job, "compute-approval-1")

    def test_wrong_parameter_count_is_rejected_before_dataset_access(self):
        job = valid_job()
        job["division_model"]["target_parameter_count"] = 25000000
        with self.assertRaisesRegex(TrainingExecutionError, "independent 45M full-weight"):
            validate_job(job, "compute-approval-1")

    def test_frozen_or_adapter_only_configuration_is_rejected(self):
        job = valid_job()
        job["training_config"]["train_all_parameters"] = False
        with self.assertRaisesRegex(TrainingExecutionError, "all 45M parameters"):
            validate_job(job, "compute-approval-1")


if __name__ == "__main__":
    unittest.main()
