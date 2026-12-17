from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.build_engineering_scan_catalog import (
    ROOT,
    build_snapshot,
    extract_run_steps,
    safe_source,
)
from tools.run_daily_engineering_scans import GitHubReader, age_days


class EngineeringScanCatalogTests(unittest.TestCase):
    def test_catalog_is_valid_sourced_and_wired(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        self.assertEqual(result["invalid_count"], 0, result["errors"])
        self.assertEqual(result["status"], "valid_with_external_dependencies")
        self.assertGreaterEqual(result["wired_count"], 9)
        self.assertGreaterEqual(result["daily_count"], 8)
        for entry in result["entries"]:
            self.assertTrue(entry["source_evidence"], entry["id"])
            for source in entry["source_evidence"]:
                self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")

    def test_external_connectors_are_not_claimed_as_daily_github_scans(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        entries = {entry["id"]: entry for entry in result["entries"]}
        for scan_id in ("gmail_github_notifications", "organizational_context_unblocked"):
            self.assertEqual(entries[scan_id]["status"], "external_dependency")
            self.assertFalse(entries[scan_id]["included_in_daily_mode"])
            self.assertTrue(entries[scan_id]["blocker"])

    def test_daily_entries_map_to_configured_run_everything_steps(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        for entry in result["entries"]:
            if entry["execution"].get("daily"):
                self.assertTrue(entry["wired_to_run_everything"], entry["id"])
                self.assertTrue(entry["included_in_daily_mode"], entry["id"])

    def test_source_paths_reject_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inside.txt").write_text("ok", encoding="utf-8")
            outside = root.parent / f"{root.name}-outside-engineering-scan-test.txt"
            outside.write_text("outside", encoding="utf-8")
            try:
                with self.assertRaises(ValueError):
                    safe_source(root, "../outside-engineering-scan-test.txt")
                (root / "linked.txt").symlink_to(outside)
                with self.assertRaises(ValueError):
                    safe_source(root, "linked.txt")
            finally:
                outside.unlink(missing_ok=True)

    def test_run_step_extraction_reads_only_literal_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "runner.py"
            path.write_text("MAX_STEPS = [('one', ['python']), ('two', ['node'])]\\n", encoding="utf-8")
            self.assertEqual(extract_run_steps(path), {"one", "two"})


class DailyEngineeringScanReaderTests(unittest.TestCase):
    def test_collection_paginates_and_records_provenance(self):
        reader = GitHubReader("DreamCo-Technologies/Dreamcobots", None)
        first = [{"number": value} for value in range(100)]
        second = [{"number": 101}]
        with patch.object(reader, "get", side_effect=[(first, {}), (second, {})]) as mocked:
            rows = reader.collection("/repos/example/items")
        self.assertEqual(len(rows), 101)
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(reader.sources[0]["records"], 101)
        self.assertEqual(reader.sources[0]["status"], "complete")

    def test_collection_rejects_unexpected_response_shape(self):
        reader = GitHubReader("DreamCo-Technologies/Dreamcobots", None)
        with patch.object(reader, "get", return_value=({"unexpected": []}, {})):
            with self.assertRaises(RuntimeError):
                reader.collection("/repos/example/items")

    def test_age_days_handles_missing_and_invalid_dates(self):
        self.assertIsNone(age_days(None))
        self.assertIsNone(age_days("not-a-date"))
        self.assertIsNotNone(age_days("2020-01-01T00:00:00Z"))


if __name__ == "__main__":
    unittest.main()
