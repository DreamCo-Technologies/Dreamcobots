from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools import write_runtime_connection_probe as probe
from tools.audit_runtime_connections import build_readiness


class RuntimeConnectionProbeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.catalog = {
            "platform_profiles": [
                {
                    "id": "github",
                    "label": "GitHub",
                    "contract": "developer",
                    "auth_method": "browser_session_handoff",
                }
            ],
            "auth_methods": [
                {"id": "browser_session_handoff", "status": "user_handoff"}
            ],
        }
        self.evidence_doc = {
            "schema": "dreamco.runtime_connection_evidence.v1",
            "evidence": [],
            "truth_rule": "probe receipts required",
        }
        self.key = Ed25519PrivateKey.generate()
        self.registry = {
            "schema": "dreamco.runtime_probe_trusted_signers.v1",
            "signers": [
                {
                    "signer_id": "fixture-key",
                    "approved": True,
                    "environments": ["sandbox", "production"],
                    "connection_ids": ["github"],
                    "public_key_ed25519": base64.b64encode(
                        self.key.public_key().public_bytes_raw()
                    ).decode(),
                }
            ],
        }
        (self.root / "config").mkdir()
        (self.root / probe.TRUST).write_text(json.dumps(self.registry))
        (self.root / probe.MANIFEST).write_text(json.dumps(self.evidence_doc))
        self.git("init", "-q")
        self.git("config", "user.name", "synthetic test")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture signer enrollment")
        self.commit = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def tearDown(self):
        self.temp.cleanup()

    def record(self, status="runtime_verified", *, commit=True):
        now = datetime.now(UTC)
        # Synthetic signed fixture in temporary Git repo only; not real runtime evidence.
        payload = {
            "schema": "dreamco.runtime_connection_probe.v1",
            "connection_id": "github",
            "tested_at": probe.stamp(now),
            "expires_at": probe.stamp(now + timedelta(days=1)),
            "probe_type": "authenticated_repository_metadata",
            "commit_sha": self.commit,
            "environment": "production" if status == "runtime_verified" else "sandbox",
            "result": "success",
            "http_status": 200,
            "receipt_nonce": "1" * 64,
        }
        receipt = probe.sign_receipt(payload, self.key, self.registry, "fixture-key")
        path = probe.persist_receipt(self.root, receipt, self.registry)
        record = json.loads((self.root / probe.MANIFEST).read_text())["evidence"][0]
        if commit:
            self.git("add", ".")
            self.git("commit", "-qm", "synthetic fixture evidence only")
        self.evidence_doc["evidence"] = [record]
        self.assertTrue((self.root / path).exists())
        return record

    def test_status_alone_cannot_claim_runtime_verified(self):
        self.evidence_doc["evidence"] = [
            {
                "connection_id": "github",
                "status": "runtime_verified",
                "tested_at": "2026-12-13T02:00:00Z",
                "probe_type": "health",
                "evidence_reference": "missing.json",
            }
        ]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(result["connections"][0]["state"], "blocked")
        self.assertEqual(
            result["evidence_validation_errors"][0]["reason"], "missing_evidence_fields"
        )

    def test_signed_hash_pinned_production_fixture_can_verify_connection(self):
        self.record()
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 1)
        self.assertTrue(result["all_declared_runtime_connections_verified"])

    def test_tampered_probe_receipt_is_blocked(self):
        record = self.record()
        (self.root / record["evidence_reference"]).write_text('{"result":"success"}')
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(
            result["evidence_validation_errors"][0]["reason"],
            "probe_receipt_hash_mismatch",
        )

    def test_uncommitted_signed_probe_never_verifies(self):
        self.record(commit=False)
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(result["connections"][0]["state"], "blocked")

    def test_unsigned_or_tampered_signature_cannot_be_fixed_by_hash(self):
        record = self.record()
        f = self.root / record["evidence_reference"]
        receipt = json.loads(f.read_text())
        receipt.pop("signature_ed25519")
        raw = probe.canonical(receipt)
        f.write_bytes(raw)
        record["evidence_sha256"] = hashlib.sha256(raw).hexdigest()
        (self.root / probe.MANIFEST).write_text(json.dumps(self.evidence_doc))
        self.git("add", ".")
        self.git("commit", "-qm", "tampering fixture")
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(
            result["evidence_validation_errors"][0]["reason"],
            "probe_signed_provenance_not_verified",
        )

    def test_source_change_after_test_invalidates_runtime_evidence(self):
        self.record()
        (self.root / "changed-runtime.py").write_text("print('synthetic change')\n")
        self.git("add", ".")
        self.git("commit", "-qm", "runtime source changed")
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(
            result["evidence_validation_errors"][0]["reason"],
            "probe_runtime_source_changed_after_test",
        )

    def test_duplicate_active_receipt_is_blocked(self):
        record = self.record()
        self.evidence_doc["evidence"].append(dict(record))
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertIn(
            "duplicate_active_probe_evidence",
            [e["reason"] for e in result["evidence_validation_errors"]],
        )

    def test_sandbox_probe_never_counts_as_runtime_verified(self):
        self.record("sandbox_verified")
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(result["connections"][0]["state"], "sandbox_verified")
        self.assertFalse(result["all_declared_runtime_connections_verified"])


if __name__ == "__main__":
    unittest.main()
