from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.audit_runtime_connections import build_readiness


class RuntimeConnectionProbeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.catalog = {
            "platform_profiles": [{
                "id": "github", "label": "GitHub", "contract": "developer",
                "auth_method": "browser_session_handoff"
            }],
            "auth_methods": [{"id": "browser_session_handoff", "status": "user_handoff"}],
        }
        self.evidence_doc = {"evidence": [], "truth_rule": "probe receipts required"}

    def tearDown(self):
        self.temp.cleanup()

    def record(self, status="runtime_verified"):
        tested_at = "2026-12-13T02:00:00Z"
        commit = "a" * 40
        receipt = {
            "schema": "dreamco.runtime_connection_probe.v1",
            "connection_id": "github",
            "tested_at": tested_at,
            "probe_type": "authenticated_read_only_health",
            "commit_sha": commit,
            "environment": "production" if status == "runtime_verified" else "sandbox",
            "result": "success",
            "http_status": 200,
        }
        path = self.root / "artifacts/telemetry/runtime-probes/github.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(receipt, sort_keys=True).encode()
        path.write_bytes(raw)
        return {
            "connection_id": "github", "status": status, "tested_at": tested_at,
            "probe_type": "authenticated_read_only_health",
            "evidence_reference": "artifacts/telemetry/runtime-probes/github.json",
            "evidence_sha256": hashlib.sha256(raw).hexdigest(), "commit_sha": commit,
        }

    def test_status_alone_cannot_claim_runtime_verified(self):
        self.evidence_doc["evidence"] = [{
            "connection_id": "github", "status": "runtime_verified",
            "tested_at": "2026-12-13T02:00:00Z", "probe_type": "health",
            "evidence_reference": "missing.json",
        }]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(result["connections"][0]["state"], "blocked")
        self.assertEqual(result["evidence_validation_errors"][0]["reason"], "missing_evidence_fields")

    def test_hash_pinned_production_probe_can_verify_connection(self):
        self.evidence_doc["evidence"] = [self.record()]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 1)
        self.assertTrue(result["all_declared_runtime_connections_verified"])
        self.assertEqual(result["connections"][0]["state"], "runtime_verified")

    def test_tampered_probe_receipt_is_blocked(self):
        record = self.record()
        (self.root / record["evidence_reference"]).write_text('{"result":"success"}', encoding="utf-8")
        self.evidence_doc["evidence"] = [record]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(result["evidence_validation_errors"][0]["reason"], "probe_receipt_hash_mismatch")

    def test_sandbox_probe_never_counts_as_runtime_verified(self):
        self.evidence_doc["evidence"] = [self.record("sandbox_verified")]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(result["connections"][0]["state"], "sandbox_verified")
        self.assertFalse(result["all_declared_runtime_connections_verified"])


if __name__ == "__main__":
    unittest.main()
