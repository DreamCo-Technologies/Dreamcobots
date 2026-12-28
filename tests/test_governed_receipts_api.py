from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from buddy.orchestrator.master_frontier_engine import MasterFrontierEngine, SQLiteEvidenceLedger
from buddy_os.server.governed_receipts_api import read_governed_receipts
from tools.validate_governed_agent_contracts import validate_instance


MAIN_SHA = "a" * 40
RECEIPT_KEY = b"test-receipt-key-material-at-least-32-bytes"


class GovernedReceiptApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "buddy_evidence.db"
        ledger = SQLiteEvidenceLedger(self.db)
        capability = {
            "capability_id": "dreamco.command_center_probe",
            "enabled": True,
            "execution_mode": "sandbox",
            "network_access": "disabled",
            "requires_approval": False,
        }
        engine = MasterFrontierEngine(
            commit_sha=MAIN_SHA,
            principal_id="test-principal",
            policy_check=lambda *_: True,
            capability_resolver=lambda *_: capability,
            sandbox_executor=lambda *_: {"probe": "passed"},
            deterministic_verifier=lambda *_: {"passed": True, "checks": {"probe_ok": True}},
            ledger=ledger,
            receipt_key=RECEIPT_KEY,
        )
        self.receipt = engine.run("verify command center evidence", {})

    def tearDown(self):
        self.temp.cleanup()

    def read(self, **overrides):
        options = {
            "expected_main_sha": MAIN_SHA,
            "receipt_key": RECEIPT_KEY,
            "limit": 25,
            "ttl_seconds": 900,
        }
        options.update(overrides)
        return read_governed_receipts(self.db, **options)

    def test_fresh_signed_receipt_pinned_to_current_main_allows_green(self):
        report = self.read()
        self.assertEqual(report["status"], "HEALTHY")
        self.assertTrue(report["green_badge_allowed"])
        self.assertTrue(report["receipts"][0]["signature_valid"])
        self.assertTrue(report["receipts"][0]["current_main_match"])
        self.assertEqual(validate_instance("repository_health", report), [])

    def test_stale_receipt_never_allows_green(self):
        report = self.read(now=datetime.now(timezone.utc) + timedelta(hours=1))
        self.assertEqual(report["status"], "DEGRADED")
        self.assertFalse(report["green_badge_allowed"])
        self.assertFalse(report["receipts"][0]["fresh"])

    def test_receipt_for_old_commit_never_allows_green(self):
        report = self.read(expected_main_sha="b" * 40)
        self.assertEqual(report["status"], "DEGRADED")
        self.assertFalse(report["green_badge_allowed"])
        self.assertFalse(report["receipts"][0]["current_main_match"])

    def test_missing_hmac_key_never_allows_green(self):
        report = self.read(receipt_key=b"")
        self.assertEqual(report["status"], "DEGRADED")
        self.assertFalse(report["green_badge_allowed"])
        self.assertFalse(report["receipts"][0]["signature_valid"])

    def test_missing_main_sha_never_allows_green(self):
        report = self.read(expected_main_sha="")
        self.assertEqual(report["status"], "DEGRADED")
        self.assertFalse(report["green_badge_allowed"])
        self.assertIsNone(report["commit_sha"])

    def test_missing_database_is_unknown_not_healthy(self):
        missing = Path(self.temp.name) / "missing.db"
        report = read_governed_receipts(
            missing, expected_main_sha=MAIN_SHA, receipt_key=RECEIPT_KEY
        )
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertFalse(report["green_badge_allowed"])
        self.assertEqual(report["receipt_count"], 0)


if __name__ == "__main__":
    unittest.main()
