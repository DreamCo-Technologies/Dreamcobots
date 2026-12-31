import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.run_24h_sandbox_soak import (
    HISTORY_SCHEMA,
    TICK_SCHEMA,
    record_tick,
    recover_history,
)

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)


def tick(hours_ago, status="sandbox_tick_ok"):
    recorded = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return {"schema": TICK_SCHEMA, "generated_at": recorded, "status": status}


class Buddy24hSandboxSoakWorkflowTests(unittest.TestCase):
    def test_sandbox_soak_uses_cache_first_and_lists_runs_only_to_recover(self):
        workflow_path = ROOT / ".github/workflows/buddy-24h-sandbox-soak.yml"
        workflow = workflow_path.read_text(encoding="utf-8")
        self.assertIn("actions/cache/restore@v4", workflow)
        self.assertIn("actions/cache/save@v4", workflow)
        self.assertIn("buddy-24h-soak-${{ github.run_id }}", workflow)
        self.assertIn("cancel-in-progress: false", workflow)
        before, recovery = workflow.split("- name: Recover sandbox history", 1)
        recovery, after = recovery.split("- name: Record one sandbox tick", 1)
        listing = "gh run list --workflow buddy-24h-sandbox-soak.yml"
        self.assertIn("actions/cache/restore@v4", before)
        self.assertNotIn(listing, before + after)
        self.assertIn("continue-on-error: true", recovery)
        self.assertLess(
            recovery.index(".summary.complete == true"), recovery.index(listing)
        )
        self.assertIn("--branch main --status success", recovery)


class SandboxHistoryRecoveryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "repo"
        self.retained = Path(scratch.name) / "retained"
        self.history = self.root / "config/generated/sandbox-24h-history.json"
        self.history.parent.mkdir(parents=True)
        (self.history.parent / "user-money-map.json").write_text('{"bots": []}')

    def retain(self, run, ticks, schema=HISTORY_SCHEMA):
        path = self.retained / run / "config/generated/sandbox-24h-history.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"schema": schema, "ticks": ticks}))

    def cached(self, ticks):
        self.history.write_text(json.dumps({"schema": HISTORY_SCHEMA, "ticks": ticks}))

    def test_eviction_recovers_retained_ticks_without_duplicates(self):
        self.cached([tick(1)])
        self.retain("10", [tick(hour) for hour in range(1, 30)])
        self.retain("11", [tick(hour) for hour in range(1, 31)])
        self.assertEqual(recover_history(self.retained, self.root, NOW), 29)
        summary = record_tick(self.root, NOW)["summary"]
        self.assertEqual(summary["ticks_recorded"], 31)
        self.assertTrue(summary["complete"])

    def test_recovered_failure_still_blocks_completion(self):
        self.retain("10", [tick(hour) for hour in range(1, 30)] + [tick(40, "failed")])
        recover_history(self.retained, self.root, NOW)
        summary = record_tick(self.root, NOW)["summary"]
        self.assertEqual(summary["failed_ticks"], 1)
        self.assertFalse(summary["complete"])

    def test_malformed_future_and_foreign_evidence_is_rejected(self):
        self.retain("10", [tick(-5), {"schema": "other"}, "text", {}])
        self.retain("11", [tick(3)], schema="other")
        broken = self.retained / "12/sandbox-24h-history.json"
        broken.parent.mkdir(parents=True)
        broken.write_text("{")
        self.assertEqual(recover_history(self.retained, self.root, NOW), 0)
        self.assertFalse(self.history.exists())
