from __future__ import annotations

import base64
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from buddy.training.training_gate import TrainingReadinessGate, canonical_json, sha256_file


class TrainingReadinessGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.env_keys = (
            "BUDDY_TRAINING_WORKER_ID",
            "BUDDY_TRAINING_ATTESTATION_ID",
            "BUDDY_TRAINING_RUNTIME_SHA256",
        )
        self.old_env = {name: os.environ.get(name) for name in self.env_keys}
        self.commit = "a" * 40
        self.train = self.root / "data/train.jsonl"
        self.holdout = self.root / "data/private_holdouts/target-a.jsonl"
        self.train.parent.mkdir(parents=True)
        self.holdout.parent.mkdir(parents=True)
        self.train.write_text(json.dumps({"prompt": " ".join(f"trainingword{i}" for i in range(20)), "completion": "independent training response"}) + "\n", encoding="utf-8")
        self.holdout.write_text(json.dumps({"prompt": " ".join(f"holdoutword{i}" for i in range(20)), "completion": "private evaluation response"}) + "\n", encoding="utf-8")

        self.keys = {name: Ed25519PrivateKey.generate() for name in ("dataset", "ticket", "compute", "worker", "worker_policy")}
        self.paths = {}
        self.key_hashes = {}
        for name, key in self.keys.items():
            pub = self.root / f"keys/{name}.pub.pem"
            pub.parent.mkdir(parents=True, exist_ok=True)
            pub.write_bytes(key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
            self.paths[f"{name}_public_key"] = str(pub.relative_to(self.root))
            self.key_hashes[name] = sha256_file(pub)

        dataset = {
            "schema": "dreamco.training_authorized_datasets.v1",
            "targets": {
                "target-a": {
                    "path": "data/train.jsonl",
                    "sha256": sha256_file(self.train),
                    "license": "Apache-2.0",
                    "training_allowed": True,
                    "commercial_use": True,
                    "rights_status": "VERIFIED",
                }
            },
        }
        self._signed("dataset", "dataset_manifest", "dataset_signature", dataset)

        now = int(time.time())
        ticket = {
            "schema": "dreamco.training_ticket.v1",
            "target_id": "target-a",
            "dataset_sha256": sha256_file(self.train),
            "holdout_sha256": sha256_file(self.holdout),
            "source_commit_sha": self.commit,
            "max_compute_budget_usd": 5.0,
            "max_gpu_hours": 2.0,
            "compute_approval_id": "approval-test-001",
            "issued_at": now,
            "expires_at": now + 3600,
        }
        self._signed("ticket", "ticket", "ticket_signature", ticket)

        lease = {
            "schema": "dreamco.compute_lease.v1",
            "authorized": True,
            "approval_id": "approval-test-001",
            "allowed_targets": ["target-a"],
            "remaining_budget_usd": 5.0,
            "remaining_gpu_hours": 2.0,
            "expires_at": now + 3600,
        }
        self._signed("compute", "compute_lease", "compute_signature", lease)

        runtime_hashes = {"python": "1" * 64, "torch": "2" * 64}
        policy = {
            "schema": "dreamco.training_worker_policy.v1",
            "max_attestation_age_seconds": 3600,
            "approved_runtime_sha256": runtime_hashes,
        }
        self._signed("worker_policy", "worker_policy", "worker_policy_signature", policy)

        attestation = {
            "schema": "dreamco.training_worker_attestation.v1",
            "worker_id": "worker-test-01",
            "attestation_id": "attestation-test-01",
            "sandbox_isolated": True,
            "outbound_egress": "DENY",
            "runtime_sha256": runtime_hashes,
            "attested_at": now,
            "expires_at": now + 1800,
        }
        self._signed("worker", "worker_attestation", "worker_signature", attestation)
        os.environ["BUDDY_TRAINING_WORKER_ID"] = attestation["worker_id"]
        os.environ["BUDDY_TRAINING_ATTESTATION_ID"] = attestation["attestation_id"]
        os.environ["BUDDY_TRAINING_RUNTIME_SHA256"] = json.dumps(runtime_hashes, sort_keys=True)

        self.paths.update({
            "training_data": "data/train.jsonl",
            "private_holdout": "data/private_holdouts/target-a.jsonl",
        })
        config = {"schema": "dreamco.training_readiness_config.v1", "paths": self.paths}
        (self.root / "training-readiness.json").write_text(json.dumps(config), encoding="utf-8")

    def tearDown(self):
        for name, value in self.old_env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        self.temp.cleanup()

    def _signed(self, key_name, payload_name, signature_name, payload):
        payload_path = self.root / f"artifacts/{payload_name}.json"
        signature_path = self.root / f"artifacts/{signature_name}.sig"
        payload_path.parent.mkdir(parents=True, exist_ok=True)
        payload_path.write_bytes(json.dumps(payload, sort_keys=True, indent=2).encode("utf-8") + b"\n")
        signature_path.write_text(
            base64.b64encode(self.keys[key_name].sign(canonical_json(payload))).decode("ascii"),
            encoding="ascii",
        )
        self.paths[payload_name] = str(payload_path.relative_to(self.root))
        self.paths[signature_name] = str(signature_path.relative_to(self.root))

    def _evaluate(self):
        return TrainingReadinessGate(self.root, trusted_key_sha256=self.key_hashes).evaluate(
            "target-a", "training-readiness.json",
            source_commit_sha=self.commit,
            estimated_cost_usd=2.0,
            estimated_gpu_hours=1.0,
        )

    def _rewrite_signed(self, key_name, payload_name, signature_name, payload):
        self._signed(key_name, payload_name, signature_name, payload)
        if key_name == "worker":
            os.environ["BUDDY_TRAINING_WORKER_ID"] = payload["worker_id"]
            os.environ["BUDDY_TRAINING_ATTESTATION_ID"] = payload["attestation_id"]
            os.environ["BUDDY_TRAINING_RUNTIME_SHA256"] = json.dumps(payload["runtime_sha256"], sort_keys=True)
        config_path = self.root / "training-readiness.json"
        config_path.write_text(json.dumps({"schema": "dreamco.training_readiness_config.v1", "paths": self.paths}), encoding="utf-8")

    def test_all_five_prerequisites_unlock(self):
        result = self._evaluate()
        self.assertTrue(result.unlocked, result.blocking_reasons)
        self.assertEqual(
            {name for name, check in result.checks.items() if check["passed"]},
            {"authorized_datasets", "private_holdouts", "signed_training_ticket", "compute_authorization", "verified_training_worker"},
        )

    def test_disallowed_license_blocks(self):
        manifest = json.loads((self.root / self.paths["dataset_manifest"]).read_text())
        manifest["targets"]["target-a"]["license"] = "CC-BY-NC-4.0"
        self._rewrite_signed("dataset", "dataset_manifest", "dataset_signature", manifest)
        result = self._evaluate()
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["authorized_datasets"]["passed"])

    def test_holdout_13gram_overlap_blocks(self):
        self.holdout.write_text(self.train.read_text(), encoding="utf-8")
        result = self._evaluate()
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["private_holdouts"]["passed"])

    def test_ticket_signature_tampering_blocks(self):
        path = self.root / self.paths["ticket"]
        ticket = json.loads(path.read_text())
        ticket["max_compute_budget_usd"] = 999
        path.write_text(json.dumps(ticket), encoding="utf-8")
        result = self._evaluate()
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["signed_training_ticket"]["passed"])

    def test_compute_quota_shortfall_blocks(self):
        lease = json.loads((self.root / self.paths["compute_lease"]).read_text())
        lease["remaining_budget_usd"] = 0.5
        self._rewrite_signed("compute", "compute_lease", "compute_signature", lease)
        result = self._evaluate()
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["compute_authorization"]["passed"])

    def test_worker_egress_or_runtime_mismatch_blocks(self):
        attestation = json.loads((self.root / self.paths["worker_attestation"]).read_text())
        attestation["outbound_egress"] = "ALLOW"
        self._rewrite_signed("worker", "worker_attestation", "worker_signature", attestation)
        result = self._evaluate()
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["verified_training_worker"]["passed"])

    def test_expired_ticket_blocks(self):
        ticket = json.loads((self.root / self.paths["ticket"]).read_text())
        ticket["expires_at"] = int(time.time()) - 1
        self._rewrite_signed("ticket", "ticket", "ticket_signature", ticket)
        result = self._evaluate()
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["signed_training_ticket"]["passed"])

    def test_runtime_hash_mismatch_blocks(self):
        attestation = json.loads((self.root / self.paths["worker_attestation"]).read_text())
        attestation["runtime_sha256"]["torch"] = "f" * 64
        self._rewrite_signed("worker", "worker_attestation", "worker_signature", attestation)
        result = self._evaluate()
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["verified_training_worker"]["passed"])

    def test_unpinned_trust_key_blocks(self):
        result = TrainingReadinessGate(self.root).evaluate(
            "target-a", "training-readiness.json",
            source_commit_sha=self.commit,
            estimated_cost_usd=2.0,
            estimated_gpu_hours=1.0,
        )
        self.assertFalse(result.unlocked)
        self.assertFalse(result.checks["authorized_datasets"]["passed"])


if __name__ == "__main__":
    unittest.main()
