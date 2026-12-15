import unittest

from buddy.training.training_gate import GateResult
from buddy.training.vision_training import (
    VisionTrainingError,
    _validate_gate,
    _validate_manifest,
    train_image_classifier,
)


def manifest():
    return {
        "division_id": "MB-001",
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
        "authorized_datasets": {"passed": True, "sha256": dataset["split_sha256s"]["train"]},
        "private_holdouts": {"passed": True, "sha256": dataset["split_sha256s"]["private_holdout"]},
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
        with self.assertRaisesRegex(VisionTrainingError, "five-prerequisite gate failed"):
            _validate_gate(gate, data)

    def test_untrusted_mapping_cannot_impersonate_canonical_gate_result(self):
        data = manifest()
        with self.assertRaisesRegex(VisionTrainingError, "canonical TrainingReadinessGate"):
            _validate_gate({"unlocked": True, "checks": {}}, data)

    def test_dataset_hashes_must_match_the_gate_verified_files(self):
        data = manifest()
        gate = gate_for(data)
        data["split_sha256s"]["train"] = "d" * 64
        with self.assertRaisesRegex(VisionTrainingError, "training-data hash does not match"):
            _validate_gate(gate, data)

    def test_missing_gate_blocks_training_before_any_model_execution(self):
        data = manifest()
        with self.assertRaisesRegex(VisionTrainingError, "canonical TrainingReadinessGate"):
            train_image_classifier(
                model=None, train_loader=None, private_holdout_loader=None,
                optimizer=None, criterion=None, dataset_manifest=data,
                gate_result={}, checkpoint_path="not-created.pt"
            )

    def test_accelerator_device_is_blocked_until_signed_device_allowlist_exists(self):
        data = manifest()
        gate = gate_for(data)
        _validate_manifest(data)
        with self.assertRaisesRegex(VisionTrainingError, "CPU only"):
            train_image_classifier(
                model=object(), train_loader=object(), private_holdout_loader=object(),
                optimizer=object(), criterion=object(), dataset_manifest=data,
                gate_result=gate, checkpoint_path="not-created.pt", device="cuda"
            )


if __name__ == "__main__":
    unittest.main()
