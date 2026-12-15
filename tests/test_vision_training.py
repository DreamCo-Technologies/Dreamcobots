import base64
import hashlib
import os
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from scripts.provenance_signature_verifier import canonical_payload
from buddy.training.training_gate import GateResult
from buddy.training.vision_training import (
    VisionTrainingError,
    _validate_gate,
    _validate_manifest,
    _validate_device,
    train_image_classifier,
)


_PRIVATE_KEY = Ed25519PrivateKey.generate()
_PUBLIC_PEM = _PRIVATE_KEY.public_key().public_bytes(
    Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
).decode("ascii")
_KEY_FINGERPRINT = hashlib.sha256(_PUBLIC_PEM.encode("utf-8")).hexdigest()


def _resign(payload):
    payload["provenance_public_key_pem"] = _PUBLIC_PEM
    payload["provenance_signature_base64"] = ""
    payload["provenance_signature_base64"] = base64.b64encode(
        _PRIVATE_KEY.sign(canonical_payload(payload))
    ).decode("ascii")
    return payload


def manifest():
    return _resign({
        "division_id": "MB-001",
        "dataset_status": "APPROVED",
        "signature_status": "VERIFIED",
        "signed_provenance_receipt": "receipt://vision/test",
        "training_permission": True,
        "commercial_use_permission": True,
        "split_sha256s": {
            "train": "a" * 64,
            "validation": "b" * 64,
            "private_holdout": "c" * 64,
        },
        "private_holdout_locked": True,
    })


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
    def setUp(self):
        self.env_patch = patch.dict(os.environ, {
            "BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256": _KEY_FINGERPRINT
        })
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()

    def test_unapproved_dataset_is_blocked_before_framework_import(self):
        with self.assertRaisesRegex(VisionTrainingError, "dataset must be approved"):
            _validate_manifest({"dataset_status": "DATASET_REVIEW_REQUIRED"})

    def test_equal_split_hashes_are_rejected(self):
        data = manifest()
        data["split_sha256s"]["private_holdout"] = data["split_sha256s"]["train"]
        _resign(data)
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

    def test_self_reported_signature_status_without_signature_is_rejected(self):
        data = manifest()
        data.pop("provenance_signature_base64")
        data.pop("provenance_public_key_pem")
        with self.assertRaisesRegex(VisionTrainingError, "cryptographically verified"):
            _validate_manifest(data)

    def test_tampering_after_signature_creation_is_rejected(self):
        data = manifest()
        data["commercial_use_permission"] = False
        with self.assertRaisesRegex(VisionTrainingError, "cryptographically verified"):
            _validate_manifest(data)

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
                readiness_config_path="missing-readiness.json",
                source_commit_sha="a" * 40,
                estimated_cost_usd=0.0,
                estimated_gpu_hours=0.0,
                checkpoint_path="not-created.pt"
            )

    def test_accelerator_device_is_blocked_until_signed_device_allowlist_exists(self):
        data = manifest()
        _validate_manifest(data)
        with self.assertRaisesRegex(VisionTrainingError, "CPU only"):
            _validate_device("cuda")
        _validate_device("cpu")


if __name__ == "__main__":
    unittest.main()
