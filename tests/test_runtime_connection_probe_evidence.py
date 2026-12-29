from __future__ import annotations

import hashlib
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools.audit_runtime_connections import build_readiness, write_local_sandbox_receipt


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
            "connection_id": "github",
            "status": status,
            "tested_at": tested_at,
            "probe_type": "authenticated_read_only_health",
            "evidence_reference": "artifacts/telemetry/runtime-probes/github.json",
            "evidence_sha256": hashlib.sha256(raw).hexdigest(),
            "commit_sha": commit,
        }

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

    def test_hash_pinned_production_probe_can_verify_connection(self):
        self.evidence_doc["evidence"] = [self.record()]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 1)
        self.assertTrue(result["all_declared_runtime_connections_verified"])
        self.assertEqual(result["connections"][0]["state"], "runtime_verified")

    def test_tampered_probe_receipt_is_blocked(self):
        record = self.record()
        (self.root / record["evidence_reference"]).write_text(
            '{"result":"success"}', encoding="utf-8"
        )
        self.evidence_doc["evidence"] = [record]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(
            result["evidence_validation_errors"][0]["reason"],
            "probe_receipt_hash_mismatch",
        )

    def test_sandbox_probe_never_counts_as_runtime_verified(self):
        self.evidence_doc["evidence"] = [self.record("sandbox_verified")]
        result = build_readiness(self.catalog, self.evidence_doc, self.root)
        self.assertEqual(result["runtime_verified_count"], 0)
        self.assertEqual(result["connections"][0]["state"], "sandbox_verified")
        self.assertFalse(result["all_declared_runtime_connections_verified"])


class LocalSandboxReceiptProducerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalog = {
            "platform_profiles": [
                {
                    "id": "local_device",
                    "label": "Local device",
                    "contract": "device",
                    "auth_method": "browser_session_handoff",
                },
                {
                    "id": "github",
                    "label": "GitHub",
                    "contract": "developer",
                    "auth_method": "browser_session_handoff",
                },
            ],
            "auth_methods": [
                {"id": "browser_session_handoff", "status": "user_handoff"}
            ],
        }
        catalog_path = self.root / "website/data/buddy-connection-catalog.json"
        catalog_path.parent.mkdir(parents=True)
        catalog_path.write_text(json.dumps(self.catalog), encoding="utf-8")
        self.ledger = self.root / "config/runtime-connection-evidence.json"
        self.ledger.parent.mkdir()
        self.evidence = {"evidence": [], "truth_rule": "probe receipts required"}
        self.ledger.write_text(json.dumps(self.evidence), encoding="utf-8")
        self.git("init", "-q")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Sandbox test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        self.commit = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.root, text=True, capture_output=True, check=True
        ).stdout

    def test_real_loopback_receipt_remains_sandbox_only(self):
        ledger_before = self.ledger.read_bytes()
        # Exercise all six real requests, including an ephemeral session token.
        # No request paths, host, credentials, or response data may be logged.
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            row = write_local_sandbox_receipt(self.root)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        raw = (self.root / row["evidence_reference"]).read_bytes()
        receipt = json.loads(raw)
        self.assertEqual(receipt["http_status"], 200)
        self.assertEqual(receipt["unauthenticated_http_status"], 401)
        self.assertEqual(receipt["environment"], "sandbox")
        self.assertEqual(receipt["commit_sha"], self.commit)
        self.assertEqual(row["evidence_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertNotIn("Bearer", raw.decode())
        self.assertEqual(self.ledger.read_bytes(), ledger_before)
        evidence = {**self.evidence, "evidence": [row]}
        checked = build_readiness(self.catalog, evidence, self.root)
        self.assertEqual(checked["connections"][0]["state"], "sandbox_verified")
        self.assertEqual(checked["connections"][1]["state"], "credentials_required")
        self.assertEqual(checked["runtime_verified_count"], 0)
        self.assertFalse(checked["all_declared_runtime_connections_verified"])
        promoted = build_readiness(
            self.catalog,
            {**evidence, "evidence": [{**row, "status": "runtime_verified"}]},
            self.root,
        )
        self.assertEqual(promoted["connections"][0]["state"], "blocked")
        self.assertEqual(
            promoted["evidence_validation_errors"][0]["reason"],
            "probe_environment_mismatch",
        )

    def test_dirty_source_rejected_before_any_probe(self):
        self.ledger.write_text("{}", encoding="utf-8")
        with patch(
            "tools.audit_runtime_connections._probe_local_bridge_health"
        ) as probe:
            with self.assertRaisesRegex(
                RuntimeError, "clean committed source checkout"
            ):
                write_local_sandbox_receipt(self.root)
            probe.assert_not_called()
        self.assertFalse((self.root / "artifacts").exists())

    def test_failed_authentication_probe_cannot_write_success_receipt(self):
        with (
            patch(
                "tools.audit_runtime_connections._probe_local_bridge_health",
                return_value=(200, 200),
            ),
            self.assertRaisesRegex(RuntimeError, "authentication contract failed"),
        ):
            write_local_sandbox_receipt(self.root)
        self.assertFalse((self.root / "artifacts").exists())

    def test_symlink_output_is_rejected_without_writing_outside_root(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            (self.root / "artifacts").symlink_to(elsewhere, target_is_directory=True)
            with self.assertRaisesRegex(RuntimeError, "must not traverse a symlink"):
                write_local_sandbox_receipt(self.root)
            self.assertEqual(list(Path(elsewhere).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
