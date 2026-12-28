import unittest
from pathlib import Path
from tools.verify_capability_release_attestation import AttestationError, validate_payload

class CandidateAttestationTests(unittest.TestCase):
    def setUp(self):
        self.model = {
            "model_id": "dreamco-buddy-core",
            "version": "1.0.0",
            "weights_sha256": "a" * 64,
            "dataset_provenance": {"dataset_sha256": "b" * 64},
        }
        self.evidence = {
            "holdout_dataset_sha256": "c" * 64,
            "private_holdout_used_for_training": False,
        }
        self.attestation = {
            "schema": "dreamco.capability_release_attestation.v1",
            "reviewer_role": "INDEPENDENT_EVALUATOR",
            "reviewer_id": "reviewer-17",
            "release_approval_id": "approval-17",
            "approved": True,
            "model_id": self.model["model_id"],
            "model_version": self.model["version"],
            "checkpoint_sha256": self.model["weights_sha256"],
            "training_dataset_sha256": "b" * 64,
            "holdout_dataset_sha256": "c" * 64,
            "benchmark_evidence_sha256": "d" * 64,
            "expires_at": "2099-01-01T00:00:00+00:00",
        }

    def test_requires_candidate_identity_and_separate_holdout(self):
        self.attestation["model_version"] = "different"
        with self.assertRaises(AttestationError):
            validate_payload(self.attestation, self.model, self.evidence, Path("unused"))

    def test_rejects_holdout_used_for_training(self):
        self.evidence["private_holdout_used_for_training"] = True
        with self.assertRaises(AttestationError):
            validate_payload(self.attestation, self.model, self.evidence, Path("unused"))

    def test_requires_independent_reviewer(self):
        self.attestation["reviewer_role"] = "MODEL_OWNER"
        with self.assertRaises(AttestationError):
            validate_payload(self.attestation, self.model, self.evidence, Path("unused"))

if __name__ == "__main__":
    unittest.main()
