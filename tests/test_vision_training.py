import unittest

from buddy.training.vision_training import (
    VisionTrainingError,
    _validate_gate,
    _validate_manifest,
    train_image_classifier,
)


class VisionTrainingGateTests(unittest.TestCase):
    def test_unapproved_dataset_is_blocked_before_framework_import(self):
        with self.assertRaisesRegex(VisionTrainingError, "dataset must be approved"):
            _validate_manifest({"dataset_status": "DATASET_REVIEW_REQUIRED"})

    def test_equal_split_hashes_are_rejected(self):
        digest = "a" * 64
        manifest = {
            "dataset_status": "APPROVED", "signature_status": "VERIFIED",
            "training_permission": True, "commercial_use_permission": True,
            "split_sha256s": {"train": digest, "validation": "b" * 64, "private_holdout": digest},
            "private_holdout_locked": True
        }
        with self.assertRaisesRegex(VisionTrainingError, "distinct SHA-256"):
            _validate_manifest(manifest)

    def test_five_prerequisites_are_mandatory(self):
        with self.assertRaisesRegex(VisionTrainingError, "five-prerequisite gate failed"):
            _validate_gate({"ready": True, "prerequisites": {
                "authorized_datasets": True,
                "private_holdouts": True,
                "signed_training_tickets": False,
                "compute_authorization": True,
                "verified_training_worker": True
            }})

    def test_missing_gate_blocks_training_before_any_model_execution(self):
        with self.assertRaisesRegex(VisionTrainingError, "canonical training readiness gate"):
            train_image_classifier(
                model=None, train_loader=None, private_holdout_loader=None,
                optimizer=None, criterion=None, dataset_manifest={
                    "dataset_status": "APPROVED", "signature_status": "VERIFIED",
                    "training_permission": True, "commercial_use_permission": True,
                    "split_sha256s": {"train": "a" * 64, "validation": "b" * 64, "private_holdout": "c" * 64},
                    "private_holdout_locked": True
                }, gate_result={}, checkpoint_path="not-created.pt"
            )

    def test_unapproved_device_is_blocked(self):
        manifest = {
            "dataset_status": "APPROVED", "signature_status": "VERIFIED",
            "training_permission": True, "commercial_use_permission": True,
            "split_sha256s": {"train": "a" * 64, "validation": "b" * 64, "private_holdout": "c" * 64},
            "private_holdout_locked": True
        }
        _validate_manifest(manifest)
        gate = {"ready": True, "prerequisites": {
            "authorized_datasets": True, "private_holdouts": True,
            "signed_training_tickets": True, "compute_authorization": True,
            "verified_training_worker": True
        }, "authorized_devices": ["cpu"]}
        with self.assertRaisesRegex(VisionTrainingError, "requested device"):
            train_image_classifier(
                model=object(), train_loader=object(), private_holdout_loader=object(),
                optimizer=object(), criterion=object(), dataset_manifest=manifest,
                gate_result=gate, checkpoint_path="not-created.pt", device="cuda"
            )


if __name__ == "__main__":
    unittest.main()
