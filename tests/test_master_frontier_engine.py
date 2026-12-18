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
    verify_mission_receipt,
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

    def test_canonical_hash_is_deterministic(self):
        self.assertEqual(sha256_json({"b": 2, "a": 1}), sha256_json({"a": 1, "b": 2}))


    def test_one_shot_mission_dag_executes_dependencies_and_signs_aggregate_receipt(self):
        engine = MasterFrontierEngine(
            commit_sha="a" * 40,
            principal_id="test-principal",
            policy_check=lambda *_: True,
            capability_resolver=lambda *_: self.capability,
            sandbox_executor=lambda _cap, objective, inputs: {
                "objective": objective, "received": dict(inputs),
            },
            deterministic_verifier=lambda _cap, outputs, _inputs: {
                "passed": True, "checks": {"output_present": bool(outputs)},
            },
            ledger=self.ledger,
            receipt_key=b"test-receipt-key-material-at-least-32-bytes",
        )
        result = engine.run_plan(
            "business-launch",
            [
                {
                    "step_id": "research",
                    "objective": "collect evidence",
                    "inputs": {"topic": "market"},
                },
                {
                    "step_id": "draft",
                    "objective": "draft launch plan",
                    "depends_on": ["research"],
                 "inputs": {"format": "plan"}},
            ],
            shared_inputs={"owner": "test-owner"},
        )
        self.assertEqual(result["receipt"]["status"], "VERIFIED_SANDBOX")
        self.assertEqual(result["receipt"]["verified_steps"], 2)
        self.assertEqual(
            result["receipt"]["verification_scope"], "SANDBOX_DAG_ONLY_NOT_PRODUCTION"
        )
        self.assertTrue(verify_mission_receipt(
            result["receipt"], b"test-receipt-key-material-at-least-32-bytes"
        ))
        dependency_output = (
            result["steps"][1]["outputs"]["received"]["dependencies"]["research"]
        )
        self.assertEqual(dependency_output["objective"], "collect evidence")
        self.assertEqual(self.rows("governed_execution_receipts"), 2)
        self.assertEqual(self.rows("governed_mission_receipts"), 1)

        tampered = {**result["receipt"], "verified_steps": 99}
        self.assertFalse(verify_mission_receipt(
            tampered, b"test-receipt-key-material-at-least-32-bytes"
        ))

    def test_mission_dag_rejects_cycles_before_any_execution(self):
        engine = self.engine()
        with self.assertRaisesRegex(ValueError, "mission_dependency_cycle"):
            engine.run_plan(
                "cyclic-plan",
                [
                    {"step_id": "a", "objective": "first", "depends_on": ["b"]},
                    {"step_id": "b", "objective": "second", "depends_on": ["a"]},
                ],
            )
        self.assertEqual(self.calls, 0)
        self.assertEqual(self.rows("governed_execution_receipts"), 0)
        self.assertEqual(self.rows("governed_mission_receipts"), 0)

    def test_mission_dag_skips_dependents_but_continues_independent_work(self):
        engine = MasterFrontierEngine(
            commit_sha="a" * 40,
            principal_id="test-principal",
            policy_check=lambda *_: True,
            capability_resolver=lambda *_: self.capability,
            sandbox_executor=lambda _cap, objective, inputs: {
                "objective": objective,
                "inputs": dict(inputs),
            },
            deterministic_verifier=lambda _cap, outputs, inputs: {
                "passed": inputs.get("step_id") != "fail",
                "checks": {"output_present": bool(outputs)},
            },
            ledger=self.ledger,
            receipt_key=b"test-receipt-key-material-at-least-32-bytes",
        )
        result = engine.run_plan(
            "partial-plan",
            [
                {"step_id": "fail", "objective": "fail verification"},
                {
                    "step_id": "child",
                    "objective": "depends on failure",
                    "depends_on": ["fail"],
                },
                {"step_id": "independent", "objective": "independent work"},
            ],
        )
        statuses = {step["step_id"]: step["status"] for step in result["steps"]}
        self.assertEqual(
            statuses,
            {"fail": "FAILED", "independent": "VERIFIED", "child": "SKIPPED"},
        )
        self.assertEqual(result["receipt"]["status"], "PARTIAL")
        self.assertEqual(result["receipt"]["skipped_steps"], 1)
        self.assertTrue(verify_mission_receipt(
            result["receipt"], b"test-receipt-key-material-at-least-32-bytes"
        ))

    def test_mission_dag_blocks_external_side_effects_without_signed_approval(self):
        capability = {**self.capability, "external_side_effects": True}
        engine = self.engine(capability=capability)
        result = engine.run_plan(
            "approval-required-plan",
            [
                {"step_id": "publish", "objective": "publish campaign"},
                {
                    "step_id": "report",
                    "objective": "report publish result",
                    "depends_on": ["publish"],
                },
            ],
        )
        statuses = {step["step_id"]: step["status"] for step in result["steps"]}
        self.assertEqual(statuses, {"publish": "BLOCKED", "report": "SKIPPED"})
        self.assertEqual(self.calls, 0)
        self.assertEqual(result["receipt"]["status"], "BLOCKED")
        approval_request = result["steps"][0]["approval_request"]
        self.assertEqual(approval_request["schema"], "dreamco.approval_request.v1")
        self.assertEqual(approval_request["capability_id"], "dreamco.test_capability")
        self.assertEqual(approval_request["scope"], "external:write")
        self.assertEqual(approval_request["commit_sha"], "a" * 40)
        self.assertEqual(len(approval_request["inputs_hash"]), 64)
        self.assertTrue(verify_execution_receipt(
            result["steps"][0]["receipt"],
            b"test-receipt-key-material-at-least-32-bytes",
        ))
        tampered_step = {
            **result["steps"][0]["receipt"],
            "approval_request": {**approval_request, "scope": "unapproved:scope"},
        }
        self.assertFalse(verify_execution_receipt(
            tampered_step,
            b"test-receipt-key-material-at-least-32-bytes",
        ))
        self.assertEqual(
            result["receipt"]["step_receipts"][0]["approval_request"],
            approval_request,
        )
        self.assertTrue(verify_mission_receipt(
            result["receipt"], b"test-receipt-key-material-at-least-32-bytes"
        ))


if __name__ == "__main__":
    unittest.main()
