from __future__ import annotations

import base64
import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from buddy.orchestrator.master_frontier_engine import (
    ApprovalGate,
    MasterFrontierEngine,
    SQLiteEvidenceLedger,
    canonical_json,
    sha256_json,
    verify_execution_receipt,
)


class GovernedAgentSpineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ledger = SQLiteEvidenceLedger(self.root / "buddy_evidence.db")
        self.calls = 0
        self.capability = {
            "capability_id": "dreamco.test_capability",
            "enabled": True,
            "execution_mode": "sandbox",
            "network_access": "disabled",
            "requires_approval": False,
            "external_side_effects": False,
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def engine(self, *, policy=True, capability=None, verifier=True, approval_gate=None):
        selected = dict(capability or self.capability)

        def execute(_capability, objective, inputs):
            self.calls += 1
            return {"objective": objective, "value": inputs.get("value", 1)}

        def verify(_capability, outputs, _inputs):
            return {"passed": verifier, "checks": {"output_present": bool(outputs)}}

        return MasterFrontierEngine(
            commit_sha="a" * 40,
            principal_id="test-principal",
            policy_check=lambda _objective, _inputs: policy,
            capability_resolver=lambda _objective, _inputs: selected,
            sandbox_executor=execute,
            deterministic_verifier=verify,
            ledger=self.ledger,
            approval_gate=approval_gate,
            receipt_key=b"test-receipt-key-material-at-least-32-bytes",
        )

    def rows(self, table: str) -> int:
        import sqlite3
        with sqlite3.connect(self.root / "buddy_evidence.db") as conn:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def test_verified_run_persists_signed_receipt_and_state(self):
        result = self.engine().run("calculate safely", {"value": 7})
        self.assertEqual(result["status"], "VERIFIED")
        self.assertEqual(result["commit_sha"], "a" * 40)
        self.assertEqual(len(result["inputs_hash"]), 64)
        self.assertEqual(len(result["outputs_hash"]), 64)
        self.assertEqual(len(result["receipt_sha256"]), 64)
        self.assertEqual(len(result["receipt_signature"]), 64)
        self.assertEqual(self.rows("governed_execution_receipts"), 1)
        self.assertEqual(self.rows("governed_execution_state"), 1)

    def test_policy_denial_is_recorded_and_never_executes(self):
        result = self.engine(policy=False).run("blocked objective", {})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(self.calls, 0)
        self.assertEqual(self.rows("governed_execution_receipts"), 1)
        self.assertEqual(self.rows("governed_execution_state"), 0)

    def test_network_enabled_capability_is_rejected_before_execution(self):
        capability = {**self.capability, "network_access": "enabled"}
        result = self.engine(capability=capability).run("unsafe", {})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(self.calls, 0)
        self.assertEqual(self.rows("governed_execution_state"), 0)

    def test_failed_deterministic_verification_does_not_commit_state(self):
        result = self.engine(verifier=False).run("test", {})
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(self.rows("governed_execution_receipts"), 1)
        self.assertEqual(self.rows("governed_execution_state"), 0)

    def test_receipt_verification_detects_tampering(self):
        key = b"test-receipt-key-material-at-least-32-bytes"
        result = self.engine().run("verify receipt", {})
        self.assertTrue(verify_execution_receipt(result, key))
        tampered = {**result, "outputs_hash": "0" * 64}
        self.assertFalse(verify_execution_receipt(tampered, key))
        tampered_output = {**result, "outputs": {"objective": "forged", "value": 999}}
        self.assertFalse(verify_execution_receipt(tampered_output, key))
        tampered_verification = {**result, "verification": {"passed": False, "checks": {}}}
        self.assertFalse(verify_execution_receipt(tampered_verification, key))

    def test_non_json_sandbox_output_is_receipted_as_failure(self):
        engine = MasterFrontierEngine(
            commit_sha="a" * 40,
            principal_id="test-principal",
            policy_check=lambda *_: True,
            capability_resolver=lambda *_: self.capability,
            sandbox_executor=lambda *_: {"unserializable": object()},
            deterministic_verifier=lambda *_: {"passed": True, "checks": {"ok": True}},
            ledger=self.ledger,
            receipt_key=b"test-receipt-key-material-at-least-32-bytes",
        )
        result = engine.run("malformed output", {})
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["failure_code"], "sandbox_output_not_json_serializable")
        self.assertEqual(result["outputs"], {})
        self.assertEqual(self.rows("governed_execution_receipts"), 1)
        self.assertEqual(self.rows("governed_execution_state"), 0)

    def test_empty_verifier_checks_fail_closed(self):
        engine = MasterFrontierEngine(
            commit_sha="a" * 40,
            principal_id="test-principal",
            policy_check=lambda *_: True,
            capability_resolver=lambda *_: self.capability,
            sandbox_executor=lambda *_: {"ok": True},
            deterministic_verifier=lambda *_: {"passed": True, "checks": {}},
            ledger=self.ledger,
            receipt_key=b"test-receipt-key-material-at-least-32-bytes",
        )
        result = engine.run("missing checks", {})
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["failure_code"], "RuntimeError")
        self.assertEqual(self.rows("governed_execution_state"), 0)

    def test_missing_receipt_key_is_rejected(self):
        with self.assertRaises(ValueError):
            MasterFrontierEngine(
                commit_sha="a" * 40, principal_id="test-principal",
                policy_check=lambda *_: True,
                capability_resolver=lambda *_: self.capability,
                sandbox_executor=lambda *_: {},
                deterministic_verifier=lambda *_: {"passed": True, "checks": {"ok": True}},
                ledger=self.ledger, receipt_key=b"short",
            )

    def test_signed_approval_is_bound_to_principal_commit_inputs_and_one_use_nonce(self):
        private_key = Ed25519PrivateKey.generate()
        public_bytes = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        public_path = self.root / "approval-public.pem"
        public_path.write_bytes(public_bytes)
        fingerprint = hashlib.sha256(public_bytes).hexdigest()
        gate = ApprovalGate(self.ledger, {"owner-key": (public_path, fingerprint)})
        capability = {
            **self.capability,
            "requires_approval": True,
            "approval_scope": "external:write",
        }
        inputs = {"value": 9}
        input_hash = sha256_json({"objective": "approved task", "inputs": inputs})
        record = {
            "schema": "dreamco.approval_record.v1",
            "approval_id": "approval-001",
            "principal_id": "test-principal",
            "capability_id": "dreamco.test_capability",
            "inputs_hash": input_hash,
            "commit_sha": "a" * 40,
            "scope": "external:write",
            "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
            "nonce": "one-use-nonce-001",
            "key_id": "owner-key",
        }
        record["signature"] = base64.b64encode(
            private_key.sign(canonical_json(record))
        ).decode("ascii")
        engine = self.engine(capability=capability, approval_gate=gate)
        first = engine.run("approved task", inputs, approval_record=record)
        self.assertEqual(first["status"], "VERIFIED")
        second = engine.run("approved task", inputs, approval_record=record)
        self.assertEqual(second["status"], "BLOCKED")
        self.assertEqual(second["failure_code"], "approval_replay_detected")
        self.assertEqual(self.calls, 1)
        self.assertEqual(self.rows("governed_execution_state"), 1)

    def test_untrusted_approval_key_blocks_before_execution(self):
        capability = {**self.capability, "requires_approval": True}
        gate = ApprovalGate(self.ledger, {})
        inputs = {"value": 4}
        record = {
            "schema": "dreamco.approval_record.v1",
            "approval_id": "approval-untrusted",
            "principal_id": "test-principal",
            "capability_id": "dreamco.test_capability",
            "inputs_hash": sha256_json({"objective": "untrusted key", "inputs": inputs}),
            "commit_sha": "a" * 40,
            "scope": "external:write",
            "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
            "nonce": "untrusted-key-nonce-001",
            "key_id": "unknown-key",
            "signature": "not-a-valid-signature",
        }
        result = self.engine(capability=capability, approval_gate=gate).run(
            "untrusted key", inputs, approval_record=record
        )
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["failure_code"], "approval_signing_key_not_trusted")
        self.assertEqual(self.calls, 0)

    def test_missing_approval_blocks_external_side_effect_capability(self):
        capability = {**self.capability, "external_side_effects": True}
        result = self.engine(capability=capability).run("external action", {})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["failure_code"], "explicit_signed_approval_required")
        self.assertEqual(self.calls, 0)

    def test_receipt_expiry_is_explicit_signed_and_bounded(self):
        result = self.engine().run("expiry contract", {})
        created = datetime.fromisoformat(result["created_at"])
        expires = datetime.fromisoformat(result["expires_at"])
        self.assertGreater(expires, created)
        self.assertLessEqual(expires - created, timedelta(hours=24))
        self.assertTrue(verify_execution_receipt(
            result, b"test-receipt-key-material-at-least-32-bytes"
        ))

    def test_input_budget_exceeded_blocks_before_execution(self):
        capability = {**self.capability, "budget": {"max_input_bytes": 16}}
        result = self.engine(capability=capability).run("large input", {"value": "x" * 100})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["failure_code"], "execution_budget_input_bytes_exceeded")
        self.assertEqual(self.calls, 0)

    def test_trusted_deterministic_runtime_requires_offline_usage_attestation(self):
        capability = {
            "capability_id": "dreamco.fleet.analysis",
            "enabled": True,
            "execution_mode": "trusted_deterministic",
            "trusted_runtime": "buddy.fleet_runtime.FleetExecutor",
            "network_access": "disabled",
            "requires_approval": False,
            "external_side_effects": False,
            "budget": {
                "max_input_bytes": 65536, "max_output_bytes": 65536,
                "max_latency_ms": 5000, "max_steps": 1,
                "max_cost_usd": 0, "max_provider_calls": 0,
            },
        }
        engine = MasterFrontierEngine(
            commit_sha="a" * 40,
            principal_id="test-principal",
            policy_check=lambda *_: True,
            capability_resolver=lambda *_: capability,
            sandbox_executor=lambda *_: {
                "status": "ok", "mode": "offline_deterministic",
                "live_external_action_taken": False, "result": {"status": "ok"},
                "usage": {"steps": 1, "cost_usd": 0.0, "provider_calls": 0, "network_access": "disabled"},
            },
            deterministic_verifier=lambda *_: {"passed": True, "checks": {"offline": True}},
            ledger=self.ledger,
            receipt_key=b"test-receipt-key-material-at-least-32-bytes",
        )
        result = engine.run("trusted deterministic", {"engine": "analysis", "task_input": {}})
        self.assertEqual(result["status"], "VERIFIED")

    def test_trusted_deterministic_cost_over_budget_blocks_commit(self):
        capability = {
            "capability_id": "dreamco.fleet.analysis",
            "enabled": True,
            "execution_mode": "trusted_deterministic",
            "trusted_runtime": "buddy.fleet_runtime.FleetExecutor",
            "network_access": "disabled",
            "requires_approval": False,
            "external_side_effects": False,
            "budget": {
                "max_input_bytes": 65536, "max_output_bytes": 65536,
                "max_latency_ms": 5000, "max_steps": 1,
                "max_cost_usd": 0, "max_provider_calls": 0,
            },
        }
        engine = MasterFrontierEngine(
            commit_sha="a" * 40,
            principal_id="test-principal",
            policy_check=lambda *_: True,
            capability_resolver=lambda *_: capability,
            sandbox_executor=lambda *_: {
                "status": "ok", "mode": "offline_deterministic",
                "live_external_action_taken": False, "result": {"status": "ok"},
                "usage": {"steps": 1, "cost_usd": 0.01, "provider_calls": 0, "network_access": "disabled"},
            },
            deterministic_verifier=lambda *_: {"passed": True, "checks": {"offline": True}},
            ledger=self.ledger,
            receipt_key=b"test-receipt-key-material-at-least-32-bytes",
        )
        result = engine.run("budget violation", {"engine": "analysis", "task_input": {}})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["failure_code"], "execution_budget_cost_exceeded")
        self.assertEqual(self.rows("governed_execution_state"), 0)

    def test_canonical_hash_is_deterministic(self):
        self.assertEqual(sha256_json({"b": 2, "a": 1}), sha256_json({"a": 1, "b": 2}))


if __name__ == "__main__":
    unittest.main()
