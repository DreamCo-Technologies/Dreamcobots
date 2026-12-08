from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.local_buddy import LocalBuddy
from core.offline_alerts import record_alert
from scripts.scan_nested_divisions import scan
from scripts.run_all_bots import discover, _safe_module


class OfflineFirstTests(unittest.TestCase):
    def test_offline_alert_is_local_jsonl_and_never_remote(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "alerts.jsonl"
            with patch.dict(os.environ, {"OFFLINE_MODE": "1", "BOT_ALERT_WEBHOOK_URL": "https://example.invalid/hook"}):
                event = record_alert("b1", "D", "run", 2, RuntimeError("offline"), dead_letter_path=target)
            self.assertFalse(event["delivered_remote"])
            saved = json.loads(target.read_text().splitlines()[0])
            self.assertEqual(saved["bot_id"], "b1")
            self.assertTrue(saved["offline_mode"])

    def test_local_buddy_rejects_non_loopback_ollama(self):
        with self.assertRaises(ValueError):
            LocalBuddy(ollama_url="http://example.com:11434")

    def test_local_buddy_rejects_workspace_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            buddy = LocalBuddy(workspace_dir=temp)
            with self.assertRaises(ValueError):
                buddy.read_local_json("../outside.json")

    def test_local_buddy_json_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            buddy = LocalBuddy(workspace_dir=temp)
            buddy.write_local_json("state/test.json", {"ok": True})
            self.assertEqual(buddy.read_local_json("state/test.json"), {"ok": True})

    def test_nested_division_manifest_is_valid(self):
        root = Path(__file__).resolve().parents[1]
        code, report = scan(root)
        self.assertEqual(code, 0, report["errors"])
        self.assertGreaterEqual(report["bot_count"], 2)

    def test_runner_discovery_reads_nested_json_manifests(self):
        root = Path(__file__).resolve().parents[1]
        rows = discover(root)
        self.assertEqual({row["id"] for row in rows}, {"dreamco-3d-asset-mgr", "dreamco-5s-audit-tool"})

    def test_entrypoint_allowlist_rejects_arbitrary_python(self):
        with self.assertRaises(ValueError):
            _safe_module("scripts/delete_everything.py")
        self.assertEqual(_safe_module("runtime/compiled_bots/3d_asset_mgr.py"),
                         "runtime.compiled_bots.3d_asset_mgr")


if __name__ == "__main__":
    unittest.main()
