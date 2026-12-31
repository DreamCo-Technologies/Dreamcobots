import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.datasets.training_jobs import create_training_job
from buddy.datasets.transformers_runner import TrainingExecutionError, validate_job
from buddy.models.division_model_registry import get_division_model_identity


class FakeHub:
    def __init__(self, home, card):
        self.home = Path(home)
        self.card = card

    def get(self, dataset_id, version=None):
        if dataset_id == self.card["dataset_id"] and (
            version is None or version == self.card["version"]
        ):
            return self.card
        return None


def make_rows():
    return [
        {"masterbot_id": 1, "split": "train", "text": "training example one"},
        {"masterbot_id": 1, "split": "validation", "text": "validation example two"},
    ]


def make_holdout_rows():
    return [{"masterbot_id": 1, "split": "test", "text": "held out example three"}]


def split_hash(rows, split):
    canonical = "".join(
        json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n"
        for row in rows
        if row["split"] == split
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


class TrainingJobEvidenceTests(unittest.TestCase):
    def test_training_job_pins_shared_tokenizer_and_tested_commit(self):
        with tempfile.TemporaryDirectory() as temp:
            card = {
                "dataset_id": "finance.dataset",
                "version": 1,
                "training_approved": True,
                "rights_status": "VERIFIED",
                "holdout": False,
                "content_sha256": "a" * 64,
                "object_path": "objects/dataset.jsonl",
                "split_manifest": {
                    "train_sha256": "b" * 64,
                    "validation_sha256": "c" * 64,
                    "test_sha256": "d" * 64,
                },
                "primary_masterbot_id": 1,
                "collaborating_masterbot_ids": [],
            }
            hub = FakeHub(temp, card)
            job = create_training_job(
                hub,
                "finance.dataset",
                1,
                "base/model",
                "a" * 40,
                compute_approval_id="compute-1",
                model_license="Apache-2.0",
                model_license_url="https://example.org/license",
                model_license_status="VERIFIED",
                model_license_evidence="review-1",
                tested_commit_sha="b" * 40,
                output_dir=Path(temp) / "jobs",
            )
            self.assertEqual(job["tokenizer_revision"], "a" * 40)
            self.assertEqual(job["tested_commit_sha"], "b" * 40)
            self.assertEqual(
                job["division_model"]["database_schema"], "dreamco_division_001"
            )
            self.assertEqual(job["status"], "BLOCKED_MISSING_PRIVATE_HOLDOUT_BINDING")
            self.assertFalse(job["ready_for_explicit_run"])
            self.assertEqual(
                job["readiness_blockers"], ["MISSING_PRIVATE_HOLDOUT_BINDING"]
            )
            self.assertEqual(job["execution_status"], "NOT_EXECUTED")
            self.assertFalse(job["weights_updated"])

    def test_validate_job_requires_immutable_commit_and_tokenizer(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = Path(temp)
            objects = hub / "objects"
            objects.mkdir()
            rows = make_rows()
            source = objects / "dataset.jsonl"
            source.write_text(
                "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
            )
            holdout_rows = make_holdout_rows()
            holdout_source = objects / "holdout.jsonl"
            holdout_source.write_text(
                "".join(json.dumps(row) + "\n" for row in holdout_rows),
                encoding="utf-8",
            )
            content_sha = hashlib.sha256(source.read_bytes()).hexdigest()
            holdout_content_sha = hashlib.sha256(
                holdout_source.read_bytes()
            ).hexdigest()
            split_manifest = {
                f"{name}_sha256": split_hash(rows, name)
                for name in ("train", "validation")
            }
            split_manifest["test_sha256"] = split_hash(holdout_rows, "test")
            card = {
                "dataset_id": "finance.dataset",
                "version": 1,
                "training_approved": True,
                "rights_status": "VERIFIED",
                "holdout": False,
                "content_sha256": content_sha,
                "object_path": "objects/dataset.jsonl",
                "split_manifest": split_manifest,
                "primary_masterbot_id": 1,
                "collaborating_masterbot_ids": [],
            }
            holdout_card = {
                "dataset_id": "finance.holdout",
                "version": 1,
                "training_approved": False,
                "evaluation_approved": True,
                "holdout": True,
                "data_plane": "evaluation_only_holdout",
                "rights_status": "VERIFIED",
                "privacy_review": "PASSED",
                "rights_evidence": "review-2",
                "content_sha256": holdout_content_sha,
                "object_path": "objects/holdout.jsonl",
                "split_manifest": {"test_sha256": split_hash(holdout_rows, "test")},
                "primary_masterbot_id": 1,
            }

            def hub_get(dataset_id, version=None):
                if dataset_id == card["dataset_id"] and version in (
                    None,
                    card["version"],
                ):
                    return card
                if dataset_id == holdout_card["dataset_id"] and version in (
                    None,
                    holdout_card["version"],
                ):
                    return holdout_card
                return None

            canonical = get_division_model_identity(1)
            job = {
                "schema": "dreamco.model_training_job.v1",
                "job_id": "train-1111111111111111",
                "execution_status": "NOT_EXECUTED",
                "compute_approval_id": "compute-1",
                "status": "APPROVED_REQUEST_READY_FOR_EXPLICIT_RUN",
                "ready_for_explicit_run": True,
                "base_model_revision": "a" * 40,
                "tokenizer_revision": "b" * 40,
                "tested_commit_sha": "c" * 40,
                "model_license": "Apache-2.0",
                "model_license_url": "https://example.org/license",
                "model_license_status": "VERIFIED",
                "model_license_evidence": "review-1",
                "training_method": "full_weight_sft",
                "dataset_hub_path": str(hub),
                "dataset_id": "finance.dataset",
                "dataset_version": 1,
                "dataset_object_path": "objects/dataset.jsonl",
                "dataset_sha256": content_sha,
                "dataset_card_sha256": hashlib.sha256(
                    json.dumps(card, sort_keys=True).encode()
                ).hexdigest(),
                "split_manifest": split_manifest,
                "masterbot_id": 1,
                "model_id": "base/model",
                "division_model": {
                    "model_name": canonical["model_name"],
                    "model_version": canonical["model_version"],
                    "division_slug": canonical["division_slug"],
                    "artifact_root": canonical["artifacts"]["root"],
                    "database_schema": canonical["data"]["database_schema"],
                    "tokenizer_strategy": canonical["tokenizer"]["strategy"],
                    "target_parameter_count": 54342144,
                    "trainable_weight_scope": "all_model_parameters",
                    "adapter_only_qualifies": False,
                },
                "training_config": {
                    "target_parameter_count": 54342144,
                    "train_all_parameters": True,
                    "adapter_only": False,
                },
                "independent_evaluation": {
                    "status": "REGISTERED_SEPARATE_HOLDOUT_PENDING_SIGNED_EVALUATION_AUTHORIZATION",
                    "training_worker_receives_holdout_path": False,
                    "evaluator_only": True,
                    "data_plane": "evaluation_only_holdout",
                    "dataset_id": "finance.holdout",
                    "dataset_version": 1,
                    "dataset_card_sha256": hashlib.sha256(
                        json.dumps(holdout_card, sort_keys=True).encode()
                    ).hexdigest(),
                    "content_sha256": holdout_content_sha,
                    "test_sha256": split_manifest["test_sha256"],
                },
            }
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value.get.side_effect = hub_get
                obj, lane = validate_job(job, "compute-1")
            self.assertEqual(obj, source)
            self.assertEqual(len(lane), 2)
            bad = dict(job)
            bad["training_method"] = "lora"
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value.get.side_effect = hub_get
                with self.assertRaisesRegex(
                    TrainingExecutionError, "all model weights"
                ):
                    validate_job(bad, "compute-1")
            bad = dict(job)
            bad["division_model"] = dict(job["division_model"])
            bad["division_model"]["target_parameter_count"] = 25000000
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value.get.side_effect = hub_get
                with self.assertRaisesRegex(
                    TrainingExecutionError, "independent 54M full-weight"
                ):
                    validate_job(bad, "compute-1")
            bad = dict(job)
            bad["tested_commit_sha"] = ""
            with (
                patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls,
                patch.dict("os.environ", {"GITHUB_SHA": ""}),
            ):
                hub_cls.return_value.get.side_effect = hub_get
                with self.assertRaisesRegex(
                    TrainingExecutionError, "tested commit SHA"
                ):
                    validate_job(bad, "compute-1")
            bad = dict(job)
            bad["tokenizer_revision"] = "not-a-revision"
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value.get.side_effect = hub_get
                with self.assertRaisesRegex(
                    TrainingExecutionError, "Tokenizer revision"
                ):
                    validate_job(bad, "compute-1")

    def test_validate_job_rejects_blocked_manifest_before_dataset_access(self):
        job = {
            "schema": "dreamco.model_training_job.v1",
            "execution_status": "NOT_EXECUTED",
            "compute_approval_id": "compute-1",
            "status": "BLOCKED_MISSING_PRIVATE_HOLDOUT_BINDING",
            "ready_for_explicit_run": False,
        }
        with self.assertRaisesRegex(
            TrainingExecutionError, "not ready for explicit run"
        ):
            validate_job(job, "compute-1")

    def test_training_data_object_cannot_contain_test_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            objects = root / "objects"
            objects.mkdir()
            training_rows = [
                {"masterbot_id": 1, "split": "train", "text": "training example"},
                {
                    "masterbot_id": 1,
                    "split": "validation",
                    "text": "validation example",
                },
                {
                    "masterbot_id": 1,
                    "split": "test",
                    "text": "must not be in training object",
                },
            ]
            source = objects / "dataset.jsonl"
            source.write_text(
                "".join(json.dumps(row) + "\n" for row in training_rows),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                TrainingExecutionError, "train/validation only"
            ):
                from buddy.datasets.transformers_runner import _load_rows

                _load_rows(source)


if __name__ == "__main__":
    unittest.main()
