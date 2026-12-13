import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tools.export_public_radar as exporter


CANARIES = [
    "PRIVATE_TOKEN_CANARY_998877665544",
    "INTERNAL_PROMPT_CANARY_DO_NOT_PUBLISH",
    "PRIVATE_COMPLETION_CANARY_DO_NOT_PUBLISH",
    "/private/dreamco/production.env",
    "operator@example.invalid",
]


class PublicRadarSanitizerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "evidence.db"
        self.winners = self.root / "winners.jsonl"
        self.manifest = self.root / "hashes.json"
        self.catalog = self.root / "catalog.json"
        self.output = self.root / "public_radar"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE evidence_receipts (workflow TEXT, status TEXT, sha256 TEXT, api_token TEXT, raw_prompt TEXT, secret_path TEXT)")
            conn.execute("INSERT INTO evidence_receipts VALUES (?, ?, ?, ?, ?, ?)", (
                "DreamCo Core Health", "PASS", "a" * 64, CANARIES[0], CANARIES[1], CANARIES[3]
            ))
            conn.execute("INSERT INTO evidence_receipts VALUES (?, ?, ?, ?, ?, ?)", (
                "Division Mastery Engine", "FAIL", "b" * 64, CANARIES[0], CANARIES[1], "/etc/private"
            ))
        self.winners.write_text(json.dumps({
            "task_id": "PRIVATE_TASK_ID", "prompt": CANARIES[1], "completion": CANARIES[2],
            "api_key": CANARIES[0], "winner_lang": "rust",
            "leaderboard": [
                {"lang": "rust", "passed": True, "score": 0.95, "avg_ms": 6.4, "peak_mb": 4.1, "stdout": CANARIES[2]},
                {"lang": "python", "passed": False, "score": 0.0, "stderr": CANARIES[3]},
            ]
        }) + "\n", encoding="utf-8")
        self.manifest.write_text(json.dumps(["a" * 64, "b" * 64]), encoding="utf-8")
        self.catalog.write_text(json.dumps({"repositories": [{"repository": "dreamco-rust-runtime", "capability_id": "dreamco.rust_runtime", "domain": "native_runtime", "current_state": "discovered", "repository_exists": True, "secret": CANARIES[0], "manifest_pr_url": "https://private.invalid/pr/7", "runtime_verified": False}]}), encoding="utf-8")
        self.patches = [
            patch.object(exporter, "EVIDENCE_DB_CANDIDATES", (self.db,)),
            patch.object(exporter, "WINNERS_JSONL_PATH", self.winners),
            patch.object(exporter, "DISTILL_MANIFEST_CANDIDATES", (self.manifest,)),
            patch.object(exporter, "CATALOG_CANDIDATES", (self.catalog,)),
            patch.object(exporter, "OUTPUT_DIR", self.output),
            patch.object(exporter, "git_sha", return_value="1" * 40),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_aggregates_are_correct_and_status_is_not_fabricated(self):
        exporter.main()
        fleet = json.loads((self.output / "fleet_health.json").read_text())
        self.assertEqual(2, fleet["summary"]["sampled_runs"])
        self.assertEqual(1, fleet["summary"]["passed_runs"])
        self.assertEqual(0.5, fleet["summary"]["pass_rate"])
        self.assertEqual("DEGRADED", fleet["summary"]["status"])
        board = json.loads((self.output / "model_leaderboard.json").read_text())
        rust = next(row for row in board["contenders"] if row["language"] == "rust")
        self.assertEqual(1, rust["wins"])
        self.assertEqual("SPECIFIED_NOT_TRAINED", rust["training_status"])
        factory = json.loads((self.output / "data_factory_stats.json").read_text())
        self.assertEqual(2, factory["metrics"]["dedup_manifest_entries"])
        self.assertEqual(0, factory["metrics"]["verified_unique_cleanroom_artifacts"])
        capability = json.loads((self.output / "capability_catalog.json").read_text())
        self.assertEqual(1, capability["registered_count"])
        self.assertEqual(0, capability["runtime_verified_count"])
        self.assertNotIn("manifest_pr_url", capability["capabilities"][0])

    def test_canary_secrets_and_private_text_never_appear_in_outputs(self):
        exporter.main()
        for path in self.output.glob("*.json"):
            raw = path.read_text(encoding="utf-8")
            for canary in CANARIES:
                self.assertNotIn(canary, raw)
            for field in ("prompt", "completion", "stdout", "stderr", "api_key", "secret"):
                self.assertNotIn('"' + field + '"', raw)

    def test_missing_database_is_unknown_not_healthy(self):
        self.db.unlink()
        payload = exporter.export_fleet_health("1" * 40, "2026-12-12T00:00:00Z")
        self.assertEqual("UNKNOWN", payload["summary"]["status"])
        self.assertIsNone(payload["summary"]["pass_rate"])

    def test_unreadable_database_fails_closed(self):
        self.db.write_text("not a sqlite database", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            exporter.export_fleet_health("1" * 40, "2026-12-12T00:00:00Z")

    def test_payload_ceiling_is_enforced(self):
        with self.assertRaises(ValueError):
            exporter.assert_public_safe({"oversized": "x" * 300000})


if __name__ == "__main__":
    unittest.main()
