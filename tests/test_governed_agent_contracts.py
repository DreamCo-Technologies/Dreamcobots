from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.validate_governed_agent_contracts import (
    EXPECTED_CONTRACTS,
    ContractRegistryError,
    load_registry,
    validate_instance,
    validate_registry,
)


class GovernedAgentContractTests(unittest.TestCase):
    def test_registry_locks_all_canonical_existing_draft_2020_schemas(self):
        report = validate_registry()
        self.assertTrue(report["gate_passed"])
        self.assertEqual(report["contract_count"], len(EXPECTED_CONTRACTS))
        self.assertEqual(set(report["contract_ids"]), EXPECTED_CONTRACTS)
        self.assertEqual(len(load_registry()), len(EXPECTED_CONTRACTS))

    def test_valid_execution_evidence_is_accepted(self):
        instance = {
            "schema": "dreamco.execution_evidence.v1",
            "run_id": "9d9c6f2a-6b6c-4c65-a6e2-9c65d65d5e7b",
            "commit_sha": "a" * 40,
            "principal_id": "owner",
            "capability_id": "dreamco.test",
            "inputs_hash": "b" * 64,
            "outputs_hash": "c" * 64,
            "verification_hash": "f" * 64,
            "latency_ms": 12.5,
            "exit_status": 0,
            "status": "VERIFIED",
            "failure_code": None,
            "created_at": "2026-12-15T00:00:00+00:00",
            "signature_algorithm": "HMAC-SHA256",
            "receipt_sha256": "d" * 64,
            "receipt_signature": "e" * 64,
        }
        self.assertEqual(validate_instance("execution_evidence", instance), [])

    def test_invalid_commit_sha_is_rejected(self):
        instance = {
            "schema": "dreamco.approval_record.v1",
            "approval_id": "a1",
            "principal_id": "owner",
            "capability_id": "dreamco.test",
            "inputs_hash": "b" * 64,
            "commit_sha": "short",
            "scope": "external:write",
            "expires_at": "2026-12-15T00:00:00+00:00",
            "nonce": "1234567890123456",
            "key_id": "owner-key",
            "signature": "signature",
        }
        errors = validate_instance("approval_record", instance)
        self.assertTrue(any("commit_sha" in error for error in errors))
        self.assertTrue(any(error.startswith("commit_sha:") for error in errors))

    def test_unknown_contract_is_rejected(self):
        with self.assertRaises(ContractRegistryError):
            validate_instance("unregistered_wrapper", {})

    def test_registry_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "schemas").mkdir()
            registry_path = root / "schemas/governed-agent-contract-registry.json"
            registry_path.write_text(
                '{"schema":"dreamco.governed_agent_contract_registry.v1",'
                '"contract_count":'
                + str(len(EXPECTED_CONTRACTS))
                + ',"contracts":['
                + ",".join(
                    '{"id":"' + name + '","path":"../escape.json"}'
                    for name in sorted(EXPECTED_CONTRACTS)
                )
                + "]}",
                encoding="utf-8",
            )
            with self.assertRaises(ContractRegistryError):
                load_registry(root)


if __name__ == "__main__":
    unittest.main()
