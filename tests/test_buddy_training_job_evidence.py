from __future__ import annotations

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
    def __init__(self, home, cards):
        self.home = Path(home)
        self.cards = cards

    def get(self, dataset_id, version=None):
        card = self.cards.get(dataset_id)
        if card and (version is None or version == card["version"]):
            return card
        return None


def rows_hash(rows, split):
    canonical = "".join(
        json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n"
        for row in rows if row["split"] == split
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def card_hash(card):
    return hashlib.sha256(json.dumps(card, sort_keys=True).encode()).hexdigest()


class TrainingJobEvidenceTests(unittest.TestCase):
    def test_training_job_without_holdout_is_created_but_not_ready(self):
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
            hub = FakeHub(temp, {"finance.dataset": card})
            job = create_training_job(
                hub, "finance.dataset", 1, "base/model", "a" * 40,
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
            self.assertEqual(job["division_model"]["database_schema"], "dreamco_division_001")
            self.assertEqual(job["status"], "BLOCKED_MISSING_PRIVATE_HOLDOUT_BINDING")
            self.assertFalse(job["ready_for_explicit_run"])
            self.assertEqual(job["readiness_blockers"], ["MISSING_PRIVATE_HOLDOUT_BINDING"])
            self.assertEqual(job["execution_status"], "NOT_EXECUTED")
            self.assertFalse(job["weights_updated"])

    def test_validate_job_requires_separate_holdout_immutable_commit_and_tokenizer(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            objects = root / "objects"
            objects.mkdir()
            training_rows = [
                {"masterbot_id": 1, "split": "train", "text": "training example one"},
                {"masterbot_id": 1, "split": "validation", "text": "validation example two"},
            ]
            holdout_rows = [
                {"masterbot_id": 1, "split": "test", "text": "held out example three"},
            ]
            source = objects / "dataset.jsonl"
            source.write_text("".join(json.dumps(row) + "\n" for row in training_rows), encoding="utf-8")
            holdout_source = objects / "holdout.jsonl"
            holdout_source.write_text("".join(json.dumps(row) + "\n" for row in holdout_rows), encoding="utf-8")
            content_sha = hashlib.sha256(source.read_bytes()).hexdigest()
            holdout_content_sha = hashlib.sha256(holdout_source.read_bytes()).hexdigest()
            holdout_test_sha = rows_hash(holdout_rows, "test")
            split_manifest = {
                "train_sha256": rows_hash(training_rows, "train"),
                "validation_sha256": rows_hash(training_rows, "validation"),
                "test_sha256": holdout_test_sha,
            }
            holdout_card = {
                "dataset_id": "finance.holdout",
                "version": 1,
                "training_approved": False,
                "evaluation_approved": True,
                "rights_status": "VERIFIED",
                "rights_evidence": "review-holdout-1",
                "privacy_review": "PASSED",
                "holdout": True,
                "data_plane": "evaluation_only_holdout",
                "content_sha256": holdout_content_sha,
                "object_path": "objects/holdout.jsonl",
                "split_manifest": {"test_sha256": holdout_test_sha},
                "primary_masterbot_id": 1,
            }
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
                "private_holdout_dataset_id": "finance.holdout",
            }
            cards = {"finance.dataset": card, "finance.holdout": holdout_card}
            registered_identity = get_division_model_identity(1)
            job = {
                "schema": "dreamco.model_training_job.v1",
                "job_id": "train-1111111111111111",
                "status": "APPROVED_REQUEST_READY_FOR_EXPLICIT_RUN",
                "ready_for_explicit_run": True,
                "execution_status": "NOT_EXECUTED",
                "compute_approval_id": "compute-1",
                "base_model_revision": "a" * 40,
                "tokenizer_revision": "b" * 40,
                "tested_commit_sha": "c" * 40,
                "model_license": "Apache-2.0",
                "model_license_url": "https://example.org/license",
                "model_license_status": "VERIFIED",
                "model_license_evidence": "review-1",
                "training_method": "full_weight_sft",
                "dataset_hub_path": str(root),
                "dataset_id": "finance.dataset",
                "dataset_version": 1,
                "dataset_object_path": "objects/dataset.jsonl",
                "dataset_sha256": content_sha,
                "dataset_card_sha256": card_hash(card),
                "split_manifest": split_manifest,
                "masterbot_id": 1,
                "model_id": "base/model",
                "division_model": {
                    "model_name": "dreamco/dreamfinance-mini",
                    "model_version": "0.1.0",
                    "division_slug": "dreamfinance",
                    "artifact_root": registered_identity["artifacts"]["root"],
                    "tokenizer_strategy": registered_identity["tokenizer"]["strategy"],
                    "database_schema": "dreamco_division_001",
                    "target_parameter_count": 45000000,
                    "trainable_weight_scope": "all_model_parameters",
                    "adapter_only_qualifies": False,
                },
                "training_config": {
                    "target_parameter_count": 45000000,
                    "train_all_parameters": True,
                    "adapter_only": False,
                },
                "independent_evaluation": {
                    "status": "REGISTERED_SEPARATE_HOLDOUT_PENDING_SIGNED_EVALUATION_AUTHORIZATION",
                    "data_plane": "evaluation_only_holdout",
                    "dataset_id": "finance.holdout",
                    "dataset_version": 1,
                    "content_sha256": holdout_content_sha,
                    "test_sha256": holdout_test_sha,
                    "dataset_card_sha256": card_hash(holdout_card),
                    "evaluator_only": True,
                    "training_worker_receives_holdout_path": False,
                },
            }
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value = FakeHub(root, cards)
                obj, lane = validate_job(job, "compute-1")
            self.assertEqual(obj, source)
            self.assertEqual(len(lane), 2)
            self.assertEqual(job["independent_evaluation"]["dataset_id"], "finance.holdout")
            self.assertFalse(job["independent_evaluation"]["training_worker_receives_holdout_path"])

            bad = dict(job)
            bad["training_method"] = "lora"
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value = FakeHub(root, cards)
                with self.assertRaisesRegex(TrainingExecutionError, "all model weights"):
                    validate_job(bad, "compute-1")

            bad = dict(job)
            bad["division_model"] = dict(job["division_model"])
            bad["division_model"]["target_parameter_count"] = 25000000
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value = FakeHub(root, cards)
                with self.assertRaisesRegex(TrainingExecutionError, "independent 45M full-weight"):
                    validate_job(bad, "compute-1")

            bad = dict(job)
            bad["tested_commit_sha"] = ""
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls, patch.dict("os.environ", {"GITHUB_SHA": ""}):
                hub_cls.return_value = FakeHub(root, cards)
                with self.assertRaisesRegex(TrainingExecutionError, "tested commit SHA"):
                    validate_job(bad, "compute-1")

            bad = dict(job)
            bad["tokenizer_revision"] = "not-a-revision"
            with patch("buddy.datasets.transformers_runner.DatasetHub") as hub_cls:
                hub_cls.return_value = FakeHub(root, cards)
                with self.assertRaisesRegex(TrainingExecutionError, "Tokenizer revision"):
                    validate_job(bad, "compute-1")

    def test_training_data_object_cannot_contain_test_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            objects = root / "objects"
            objects.mkdir()
            training_rows = [
                {"masterbot_id": 1, "split": "train", "text": "training example"},
                {"masterbot_id": 1, "split": "validation", "text": "validation example"},
                {"masterbot_id": 1, "split": "test", "text": "must not be in training object"},
            ]
            source = objects / "dataset.jsonl"
            source.write_text("".join(json.dumps(row) + "\n" for row in training_rows), encoding="utf-8")
            with self.assertRaisesRegex(TrainingExecutionError, "train/validation only"):
                from buddy.datasets.transformers_runner import _load_rows
                _load_rows(source)

    def test_validate_job_rejects_blocked_manifest_before_dataset_access(self):
        job = {
            "schema": "dreamco.model_training_job.v1",
            "execution_status": "NOT_EXECUTED",
            "compute_approval_id": "compute-1",
            "status": "BLOCKED_MISSING_PRIVATE_HOLDOUT_BINDING",
            "ready_for_explicit_run": False,
        }
        with self.assertRaisesRegex(TrainingExecutionError, "not ready for explicit run"):
            validate_job(job, "compute-1")


if __name__ == "__main__":
    unittest.main()
