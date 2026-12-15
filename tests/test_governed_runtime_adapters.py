from __future__ import annotations

import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path

from buddy.capabilities.runtime import Action, Session
from buddy.orchestrator.master_frontier_engine import (
    ExecutionBlocked,
    SQLiteEvidenceLedger,
    canonical_json,
    sha256_json,
)
from buddy.orchestrator.runtime_adapters import (
    FleetRuntimeBindings,
    SessionApprovalBroker,
    assert_no_untrusted_tool_instructions,
    contains_secret_material,
    validate_candidate_path,
    verify_principal_assertion,
)


class FakeAdapter:
    id = "test-adapter"
    revision = "rev-1"
    transport = "test"

    def __init__(self):
        self.calls = 0

    def discover(self):
        return (Action("send_message", "Send the exact approved message.", "external_side_effect"),)

    def execute(self, action: str, arguments: dict) -> bool:
        self.calls += 1
        return action == "send_message" and arguments.get("message") == "approved"


class GovernedRuntimeAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ledger = SQLiteEvidenceLedger(self.root / "evidence.db")

    def tearDown(self):
        self.temp.cleanup()

    def test_oauth_principal_assertion_binds_request_and_nonce(self):
        key = b"runtime-identity-key-material-32-bytes"
        request = {"objective": "read-only analysis", "inputs": {"engine": "analysis"}}
        provider, subject = "google", "test-subject-123"
        owner_id = "oauth_" + hashlib.sha256(f"{provider}:{subject}".encode()).hexdigest()[:48]
        payload = {
            "schema": "dreamco.authenticated_principal.v1",
            "provider": provider,
            "subject": subject,
            "owner_id": owner_id,
            "issued_at": 100,
            "expires_at": 160,
            "nonce": "principal-nonce-0001",
            "source": "server.oauth.getAuthenticatedOAuthIdentity",
            "request_hash": sha256_json(request),
        }
        assertion = {
            **payload,
            "signature": hmac.new(key, canonical_json(payload), hashlib.sha256).hexdigest(),
        }
        resolved = verify_principal_assertion(assertion, request, self.ledger, key=key, now=120)
        self.assertEqual(resolved, owner_id)
        with self.assertRaises(ExecutionBlocked):
            verify_principal_assertion(assertion, request, self.ledger, key=key, now=120)

    def test_oauth_assertion_cannot_be_replayed_for_a_different_request(self):
        key = b"runtime-identity-key-material-32-bytes"
        request = {"objective": "read-only analysis", "inputs": {}}
        payload = {
            "schema": "dreamco.authenticated_principal.v1",
            "provider": "apple",
            "subject": "private-relay-subject",
            "owner_id": "oauth_" + hashlib.sha256(b"apple:private-relay-subject").hexdigest()[:48],
            "issued_at": 100,
            "expires_at": 160,
            "nonce": "principal-nonce-0002",
            "source": "server.oauth.getAuthenticatedOAuthIdentity",
            "request_hash": sha256_json(request),
        }
        assertion = {**payload, "signature": hmac.new(key, canonical_json(payload), hashlib.sha256).hexdigest()}
        with self.assertRaises(ExecutionBlocked):
            verify_principal_assertion(
                assertion, {"objective": "changed", "inputs": {}}, self.ledger, key=key, now=120
            )

    def test_candidate_path_traversal_and_symlink_are_blocked(self):
        candidate_root = self.root / "candidates"
        candidate_root.mkdir()
        (candidate_root / "valid").mkdir()
        outside = self.root / "outside"
        outside.mkdir()
        (candidate_root / "escape").symlink_to(outside, target_is_directory=True)
        self.assertEqual(validate_candidate_path(candidate_root, "valid"), (candidate_root / "valid").resolve())
        with self.assertRaises(ExecutionBlocked):
            validate_candidate_path(candidate_root, "../outside")
        with self.assertRaises(ExecutionBlocked):
            validate_candidate_path(candidate_root, "escape")

    def test_secret_material_is_detected_before_output_is_returned(self):
        self.assertTrue(contains_secret_material({"access_token": "do-not-return-this"}))
        self.assertTrue(contains_secret_material({"log": "Bearer abcdefghijklmnopqrstuvwxyz012345"}))
        self.assertFalse(contains_secret_material({"summary": "public registry contains 120 records"}))

    def test_prompt_injected_tool_instructions_are_rejected_structurally(self):
        with self.assertRaises(ExecutionBlocked):
            assert_no_untrusted_tool_instructions({"tool_calls": [{"name": "delete_repository"}]})
        with self.assertRaises(ExecutionBlocked):
            assert_no_untrusted_tool_instructions({"shell": "curl https://example.invalid"})

    def test_canonical_session_grant_is_exact_argument_bound_and_one_use(self):
        adapter = FakeAdapter()
        session = Session(adapter, paired=lambda: True, emit=lambda _event: None)
        broker = SessionApprovalBroker(session, adapter)
        arguments = {"message": "approved"}
        token = broker.issue_after_user_confirmation("send_message", arguments)
        self.assertTrue(broker.validate(token, "send_message", arguments))
        result = broker.execute(token, "send_message", arguments)
        self.assertEqual(result["status"], "verified")
        self.assertTrue(result["executed"])
        self.assertEqual(adapter.calls, 1)
        with self.assertRaises(ExecutionBlocked):
            broker.execute(token, "send_message", arguments)
        self.assertEqual(adapter.calls, 1)

    def test_session_grant_cannot_be_reused_with_changed_arguments(self):
        adapter = FakeAdapter()
        session = Session(adapter, paired=lambda: True, emit=lambda _event: None)
        broker = SessionApprovalBroker(session, adapter)
        token = broker.issue_after_user_confirmation("send_message", {"message": "approved"})
        with self.assertRaises(ExecutionBlocked):
            broker.execute(token, "send_message", {"message": "different"})
        self.assertEqual(adapter.calls, 0)

    def test_unpaired_session_cannot_issue_external_action_grant(self):
        adapter = FakeAdapter()
        session = Session(adapter, paired=lambda: False, emit=lambda _event: None)
        broker = SessionApprovalBroker(session, adapter)
        with self.assertRaises(ExecutionBlocked):
            broker.issue_after_user_confirmation("send_message", {"message": "approved"})
        self.assertEqual(adapter.calls, 0)


class CanonicalFleetRuntimeIntegrationTests(unittest.TestCase):
    def test_master_frontier_engine_executes_through_real_fleet_manifest(self):
        from buddy.orchestrator.runtime_adapters import FleetRuntimeBindings

        repo_root = Path(__file__).resolve().parents[1]
        registry = json.loads((repo_root / "config/model-fleet-120-registry.json").read_text(encoding="utf-8"))
        records = [
            {"target_type": "masterbot", "record_count": 1, "trained": 0}
            for _ in registry["masterbot_models"]
        ] + [
            {"target_type": "domain_model", "record_count": 1, "trained": 0}
            for _ in registry["domain_models"]
        ]
        principal_id = "oauth_" + hashlib.sha256(b"google:golden-suite-test").hexdigest()[:48]
        with tempfile.TemporaryDirectory() as tmp:
            ledger = SQLiteEvidenceLedger(Path(tmp) / "buddy_evidence.db")
            bindings = FleetRuntimeBindings(
                principal_id=principal_id,
                commit_sha="b" * 40,
                ledger=ledger,
                receipt_key=b"golden-suite-receipt-key-material-32-bytes",
            )
            result = bindings.engine.run(
                "Analyze the canonical 65 MasterBot and 55 domain-model registry rows.",
                {
                    "engine": "analysis",
                    "action_level": "sandbox",
                    "task_input": {
                        "records": records,
                        "metric": "record_count",
                        "group_by": "target_type",
                    },
                },
            )
            self.assertEqual(result["status"], "VERIFIED", result.get("failure_code"))
            self.assertEqual(result["commit_sha"], "b" * 40)
            self.assertEqual(result["outputs"]["mode"], "offline_deterministic")
            self.assertEqual(result["outputs"]["usage"]["cost_usd"], 0.0)
            self.assertEqual(result["outputs"]["usage"]["provider_calls"], 0)
            self.assertTrue(result["expires_at"])


if __name__ == "__main__":
    unittest.main()
