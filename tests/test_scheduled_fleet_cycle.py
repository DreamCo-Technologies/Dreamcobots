"""Tests for the one-shot scheduled fleet runner."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import run_scheduled_bot_cycle as runner  # noqa: E402


class ScheduledFleetCycleTests(unittest.TestCase):
    def test_discord_payload_uses_embed_and_disables_mentions(self):
        payload = runner.build_discord_payload({
            "cycle_id": "cycle-1", "completed_at": "2026-12-08T00:00:00Z",
            "eligible_count": 4, "passed_count": 3, "policy_skipped_count": 2,
            "failed_bots": [{"bot": "bot-a"}],
        })
        self.assertEqual(payload["allowed_mentions"], {"parse": []})
        self.assertEqual(payload["embeds"][0]["title"], "DreamCo scheduled bot cycle")
        self.assertEqual(payload["embeds"][0]["color"], 15158332)
        self.assertIn("bot-a", payload["embeds"][0]["fields"][-1]["value"])

    def test_discord_webhook_rejects_non_discord_hosts(self):
        result = runner.send_discord_alert({"failed_bots": []}, "https://example.com/api/webhooks/a/b")
        self.assertFalse(result["sent"])
        self.assertIn("Discord", result["reason"])

    def test_cycle_smokes_every_enabled_bot_once_without_live_actions(self):
        manifests = {
            "allowed-a": {"run_policy": "allowed", "enabled": True},
            "blocked-money": {"run_policy": "blocked_money", "enabled": True},
            "disabled": {"run_policy": "allowed", "enabled": False},
        }
        fake_executor = mock.Mock()
        fake_executor.bots = manifests
        fake_executor.manifest.side_effect = lambda slug: manifests[slug]
        fake_executor.env = {}
        with mock.patch.object(runner, "FleetExecutor", return_value=fake_executor), \
             mock.patch.object(runner, "load_fixtures", return_value={"fixtures": {}}), \
             mock.patch.object(runner, "generic_smoke", return_value={"passed": True, "failures": []}) as smoke:
            report, code = runner.run_cycle(max_retries=0, retry_delay=0)
        self.assertEqual(code, 0)
        self.assertEqual(report["eligible_count"], 2)
        self.assertEqual(report["policy_skipped_count"], 1)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(smoke.call_count, 2)
        self.assertEqual(
            {call.args[1] for call in smoke.call_args_list},
            {"allowed-a", "blocked-money"},
        )
        self.assertFalse(report["live_external_actions_taken"])
        self.assertTrue(report["single_cycle"])
        self.assertFalse(report["daemon_started"])

    def test_main_emits_json_and_exits_nonzero_when_runtime_initialization_fails(self):
        with mock.patch.object(runner, "run_cycle", side_effect=RuntimeError("manifest unavailable")), \
             mock.patch.object(runner, "send_discord_alert", return_value={"configured": False, "sent": False}), \
             mock.patch("builtins.print") as output:
            code = runner.main([])
        self.assertEqual(code, 1)
        report = json.loads(output.call_args.args[0])
        self.assertEqual(report["status"], "initialization_error")
        self.assertTrue(report["single_cycle"])
        self.assertFalse(report["daemon_started"])

    def test_failed_cycle_returns_nonzero_and_emits_failure_record(self):
        fake_executor = mock.Mock()
        fake_executor.bots = {"broken": {"run_policy": "allowed", "enabled": True}}
        fake_executor.manifest.return_value = {"run_policy": "allowed", "enabled": True}
        with mock.patch.object(runner, "FleetExecutor", return_value=fake_executor), \
             mock.patch.object(runner, "load_fixtures", return_value={"fixtures": {}}), \
             mock.patch.object(runner, "generic_smoke", return_value={"passed": False, "failures": ["assertion"]}), \
             mock.patch.object(runner, "send_discord_alert", return_value={"configured": False, "sent": False}):
            report, code = runner.run_cycle(max_retries=0, retry_delay=0)
        self.assertEqual(code, 1)
        self.assertEqual(report["failed_count"], 1)
        self.assertEqual(report["failed_bots"][0]["bot"], "broken")
        self.assertEqual(report["status"], "completed_with_failures")


if __name__ == "__main__":
    unittest.main()
