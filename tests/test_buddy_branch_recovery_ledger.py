from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.buddy_branch_recovery_ledger import build_history_entry, update_ledger


class BuddyBranchRecoveryLedgerTests(unittest.TestCase):
    def test_persists_latest_snapshot_and_idempotent_history(self):
        snapshot = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "main_branch": "main",
            "main_sha": "a" * 40,
            "generated_at": "2026-12-21T00:00:00Z",
            "branch_count": 1281,
            "status_counts": {"DIVERGED_WITH_UNIQUE_WORK": 823},
            "open_pr_count": 90,
            "branches_with_open_pr": 62,
            "duplicate_head_groups": [{"head_sha": "b" * 40}],
            "recovery_queue_count": 823,
            "branches": [],
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            snapshot_path = root / "snapshot.json"
            snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
            ledger = root / "ledger"
            first = update_ledger(snapshot_path, ledger, "run-123")
            second = update_ledger(snapshot_path, ledger, "run-123")
            self.assertEqual(first["snapshot_count"], 1)
            self.assertEqual(second["snapshot_count"], 1)
            self.assertEqual(
                json.loads((ledger / "latest.json").read_text())["branch_count"], 1281
            )
            rows = [
                json.loads(line)
                for line in (ledger / "history.jsonl").read_text().splitlines()
            ]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["run_id"], "run-123")
            self.assertEqual(rows[0]["main_sha"], "a" * 40)

    def test_rejects_non_hexadecimal_main_sha_and_empty_run_id(self):
        snapshot = {
            "schema": "dreamco.buddy.branch_recovery_inventory.v1",
            "repository": "DreamCo-Technologies/Dreamcobots",
            "main_branch": "main",
            "main_sha": "z" * 40,
        }
        with self.assertRaisesRegex(ValueError, "hexadecimal"):
            build_history_entry(snapshot, "run-1", b"{}")
        snapshot["main_sha"] = "a" * 40
        with self.assertRaisesRegex(ValueError, "non-empty"):
            build_history_entry(snapshot, " ", b"{}")

    def test_rejects_unknown_schema_and_missing_main_sha(self):
        with self.assertRaises(ValueError):
            build_history_entry({"schema": "wrong"}, "run", b"{}")
        with self.assertRaises(ValueError):
            build_history_entry(
                {
                    "schema": "dreamco.buddy.branch_recovery_inventory.v1",
                    "main_sha": "short",
                },
                "run",
                b"{}",
            )


if __name__ == "__main__":
    unittest.main()
