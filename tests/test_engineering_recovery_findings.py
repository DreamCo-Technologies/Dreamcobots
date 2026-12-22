from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINDINGS = ROOT / "config" / "engineering-recovery-findings.json"


class EngineeringRecoveryFindingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(FINDINGS.read_text(encoding="utf-8"))
        cls.findings = cls.payload["findings"]

    def test_schema_and_required_fields_are_stable(self):
        self.assertEqual(
            self.payload["schema"], "dreamco.engineering_recovery_findings.v1"
        )
        self.assertEqual(self.payload["repository"], "DreamCo-Technologies/Dreamcobots")
        self.assertRegex(self.payload["baseline_commit"], r"^[0-9a-f]{40}$")
        self.assertTrue(self.payload["source_precedence"])
        self.assertTrue(self.findings)
        required = {"id", "severity", "category", "status", "summary", "evidence", "affected_prs", "blockers"}
        for finding in self.findings:
            with self.subTest(finding=finding["id"]):
                self.assertTrue(required.issubset(finding))
                self.assertTrue(finding["evidence"])
                self.assertIsInstance(finding["affected_prs"], list)
                self.assertIsInstance(finding["blockers"], list)

    def test_ids_are_unique_and_severity_is_bounded(self):
        ids = [finding["id"] for finding in self.findings]
        self.assertEqual(len(ids), len(set(ids)))
        for finding in self.findings:
            self.assertIn(finding["severity"], {"P0", "P1", "P2", "P3"})

    def test_exact_commit_evidence_uses_full_sha_shape(self):
        for finding in self.findings:
            for evidence in finding["evidence"]:
                for key in ("head_sha", "scanned_sha", "base_sha"):
                    if key in evidence:
                        self.assertRegex(evidence[key], r"^[0-9a-f]{40}$")

    def test_secret_scan_remains_manual_review_and_redacted(self):
        secret = next(item for item in self.findings if item["id"] == "SEC-001")
        evidence = secret["evidence"][0]
        self.assertEqual(evidence["finding_count"], 51)
        self.assertEqual(evidence["occurrence_group_count"], 47)
        self.assertEqual(evidence["affected_path_count"], 18)
        self.assertTrue(secret["safeguards"]["raw_secret_values_in_registry"] is False)
        self.assertEqual(secret["safeguards"]["false_positives_confirmed"], 0)
        self.assertTrue(secret["safeguards"]["release_blocking"])

    def test_architecture_decision_does_not_claim_training(self):
        architecture = next(item for item in self.findings if item["id"] == "ARCH-001")
        evidence = architecture["evidence"][0]
        self.assertEqual(evidence["masterbot_target_count"], 65)
        self.assertEqual(evidence["domain_model_target_count"], 55)
        self.assertFalse(evidence["training_execution_allowed"])
        self.assertEqual(architecture["status"], "SPECIFIED_NOT_TRAINED")

    def test_registry_never_promotes_pending_work_to_ready(self):
        forbidden = {"PASS", "PRODUCTION_READY", "TRAINED", "CLOSED"}
        self.assertTrue(all(item["status"] not in forbidden for item in self.findings))
        serialized = FINDINGS.read_text(encoding="utf-8")
        self.assertNotRegex(serialized, r"sk_live_[A-Za-z0-9_-]{8,}")
        self.assertNotRegex(serialized, r"gh[pousr]_[A-Za-z0-9]{8,}")


if __name__ == "__main__":
    unittest.main()
