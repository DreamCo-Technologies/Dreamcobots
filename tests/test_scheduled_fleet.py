from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.run_scheduled_fleet import run_cycle, send_discord_alert, write_report


class FakeExecutor:
    def __init__(self):
        self.bots = {"allowed-bot": {}, "blocked-bot": {}}

    def manifest(self, slug):
        return {"run_policy": "allowed" if slug == "allowed-bot" else "blocked_money"}


class ScheduledFleetTests(unittest.TestCase):
    def test_one_cycle_records_allowed_and_policy_blocked_bots(self):
        from buddy.fleet_runtime import smoke
        fake = FakeExecutor()
        with mock.patch.object(smoke, "generic_smoke", return_value={"passed": True, "failures": []}), \\
             mock.patch("buddy.fleet_runtime.contract.load_fixtures", return_value={"fixtures": {}}):
            report = run_cycle(fake)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["counts"], {
            "manifest_bots": 2, "executed": 1, "passed": 1, "failed": 0, "skipped_by_policy": 1,
        })
        self.assertEqual(report["exit_code"], 0)
        self.assertFalse(report["live_external_actions_taken"])

    def test_failed_bot_is_recorded_and_returns_nonzero(self):
        from buddy.fleet_runtime import smoke
        with mock.patch.object(smoke, "generic_smoke", return_value={"passed": False, "failures": ["fixture mismatch"]}), \\
             mock.patch("buddy.fleet_runtime.contract.load_fixtures", return_value={"fixtures": {}}):
            report = run_cycle(FakeExecutor())
        self.assertEqual(report["counts"]["failed"], 1)
        self.assertEqual(report["exit_code"], 1)
        self.assertEqual(report["bots"][0]["status"], "failed")

    def test_report_is_valid_json_and_replaces_atomically(self):
        report = {"schema": "test", "status": "completed"}
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "run.json"
            write_report(report, target)
            self.assertEqual(json.loads(target.read_text()), report)

    def test_discord_url_validation_blocks_non_discord_hosts(self):
        result = send_discord_alert("https://example.com/api/webhooks/id/token", {
            "counts": {"executed": 1, "passed": 1, "failed": 0, "skipped_by_policy": 0},
            "bots": [], "status": "completed", "execution_mode": "offline_deterministic",
            "completed_at": "2026-12-08T00:00:00+00:00",
        })
        self.assertFalse(result["attempted"])
        self.assertFalse(result["delivered"])


if __name__ == "__main__":
    unittest.main()
