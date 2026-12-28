import unittest

from buddy.training.training_gate import GateResult
from buddy.training.vision_training import (
    VisionTrainingError,
    _validate_device,
    _validate_gate,
    _validate_loader_binding,
    _validate_manifest,
    train_image_classifier,
)


def manifest():
    return {
        "division_id": "MB-001",
        "manifest_sha256": "d" * 64,
        "dataset_status": "APPROVED",
        "signature_status": "VERIFIED",
        "training_permission": True,
        "commercial_use_permission": True,
        "split_sha256s": {
            "train": "a" * 64,
            "validation": "b" * 64,
            "private_holdout": "c" * 64,
        },
        "private_holdout_locked": True,
    }


def gate_for(dataset, *, failed=None):
    checks = {
        "authorized_datasets": {
            "passed": True,
            "sha256": dataset["split_sha256s"]["train"],
            "manifest_sha256": dataset["manifest_sha256"],
            "path": "data/train.jsonl",
        },
        "private_holdouts": {
            "passed": True,
            "sha256": dataset["split_sha256s"]["private_holdout"],
            "path": "data/private_holdouts/MB-001.json",
        },
        "signed_training_ticket": {"passed": True},
        "compute_authorization": {"passed": True},
        "verified_training_worker": {"passed": True},
    }
    if failed:
        checks[failed]["passed"] = False
    return GateResult(
        target_id=dataset["division_id"],
        unlocked=True,
        checks=checks,
        blocking_reasons=[],
    )


class VisionTrainingGateTests(unittest.TestCase):
    def test_unapproved_dataset_is_blocked_before_framework_import(self):
        with self.assertRaisesRegex(VisionTrainingError, "dataset must be approved"):
            _validate_manifest({"dataset_status": "DATASET_REVIEW_REQUIRED"})

    def test_equal_split_hashes_are_rejected(self):
        data = manifest()
        data["split_sha256s"]["private_holdout"] = data["split_sha256s"]["train"]
        with self.assertRaisesRegex(VisionTrainingError, "distinct SHA-256"):
            _validate_manifest(data)

    def test_five_prerequisites_are_mandatory(self):
        data = manifest()
        gate = gate_for(data, failed="signed_training_ticket")
        with self.assertRaisesRegex(
            VisionTrainingError, "five-prerequisite gate failed"
        ):
            _validate_gate(gate, data)

    def test_untrusted_mapping_cannot_impersonate_canonical_gate_result(self):
        data = manifest()
        with self.assertRaisesRegex(
            VisionTrainingError, "canonical TrainingReadinessGate"
        ):
            _validate_gate({"unlocked": True, "checks": {}}, data)

    def test_dataset_hashes_must_match_the_gate_verified_files(self):
        data = manifest()
        gate = gate_for(data)
        data["split_sha256s"]["train"] = "d" * 64
        with self.assertRaisesRegex(
            VisionTrainingError, "training-data hash does not match"
        ):
            _validate_gate(gate, data)

    def test_missing_gate_blocks_training_before_any_model_execution(self):
        data = manifest()
        with self.assertRaisesRegex(
            VisionTrainingError, "canonical TrainingReadinessGate"
        ):
            train_image_classifier(
                model=None,
                train_loader=None,
                private_holdout_loader=None,
                optimizer=None,
                criterion=None,
                dataset_manifest=data,
                readiness_config_path="missing-readiness.json",
                source_commit_sha="a" * 40,
                estimated_cost_usd=0.0,
                estimated_gpu_hours=0.0,
                checkpoint_path="not-created.pt",
            )

    def test_training_loader_must_bind_to_verified_train_split_bytes(self):
        import hashlib
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "train.jsonl"
            source.write_text('{"text":"approved training row"}\\n', encoding="utf-8")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            binding = {
                "split_name": "train",
                "target_id": "MB-001",
                "sha256": digest,
                "source_path": "train.jsonl",
                "manifest_sha256": "d" * 64,
            }
            loader = SimpleNamespace(
                dataset=SimpleNamespace(dreamco_split_binding=binding)
            )
            _validate_loader_binding(
                loader,
                split_name="train",
                expected_sha256=digest,
                expected_path="train.jsonl",
                expected_manifest_sha256="d" * 64,
                target_id="MB-001",
                workspace_root=root,
            )

    def test_loader_cannot_substitute_validation_or_holdout_for_train(self):
        import hashlib
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "train.jsonl"
            source.write_text('{"text":"approved training row"}\\n', encoding="utf-8")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            binding = {
                "split_name": "private_holdout",
                "target_id": "MB-001",
                "sha256": digest,
                "source_path": "train.jsonl",
                "manifest_sha256": "d" * 64,
            }
            loader = SimpleNamespace(
                dataset=SimpleNamespace(dreamco_split_binding=binding)
            )
            with self.assertRaisesRegex(
                VisionTrainingError, "not bound to the gate-verified"
            ):
                _validate_loader_binding(
                    loader,
                    split_name="train",
                    expected_sha256=digest,
                    expected_path="train.jsonl",
                    expected_manifest_sha256="d" * 64,
                    target_id="MB-001",
                    workspace_root=root,
                )

    def test_training_and_private_holdout_loaders_cannot_share_dataset_instance(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from buddy.training import vision_training

        data = manifest()
        shared_dataset = object()
        shared_loader = SimpleNamespace(dataset=shared_dataset)
        loaders = [
            (shared_loader, shared_loader),
            (
                SimpleNamespace(dataset=shared_dataset),
                SimpleNamespace(dataset=shared_dataset),
            ),
        ]
        gate = gate_for(data)
        fake_gate = SimpleNamespace(evaluate=lambda *args, **kwargs: gate)
        for train_loader, holdout_loader in loaders:
            with (
                self.subTest(train_loader=train_loader is holdout_loader),
                patch.object(
                    vision_training, "TrainingReadinessGate", return_value=fake_gate
                ),
                patch.object(
                    vision_training,
                    "trusted_key_fingerprints_from_env",
                    return_value=["e" * 64],
                ),
                self.assertRaisesRegex(
                    VisionTrainingError,
                    "training and private holdout loaders must use distinct dataset instances",
                ),
            ):
                train_image_classifier(
                    model=None,
                    train_loader=train_loader,
                    private_holdout_loader=holdout_loader,
                    optimizer=None,
                    criterion=None,
                    dataset_manifest=data,
                    readiness_config_path="unused-readiness.json",
                    source_commit_sha="a" * 40,
                    estimated_cost_usd=0.0,
                    estimated_gpu_hours=0.0,
                    checkpoint_path="not-created.pt",
                )

    def test_accelerator_device_is_blocked_until_signed_device_allowlist_exists(self):
        data = manifest()
        _validate_manifest(data)
        with self.assertRaisesRegex(VisionTrainingError, "CPU only"):
            _validate_device("cuda")
        _validate_device("cpu")


if __name__ == "__main__":
    unittest.main()
