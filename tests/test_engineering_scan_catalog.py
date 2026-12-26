from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.build_engineering_scan_catalog import (
    CATALOG_PATH,
    ROOT,
    WEBSITE_CATALOG_PATH,
    build_snapshot,
    extract_run_steps,
    safe_source,
    write_outputs,
)


class EngineeringScanCatalogTests(unittest.TestCase):
    def test_catalog_is_valid_sourced_and_wired(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        self.assertEqual(result["invalid_count"], 0, result["errors"])
        self.assertEqual(result["status"], "valid_with_external_dependencies")
        self.assertGreaterEqual(result["wired_count"], 10)
        self.assertGreaterEqual(result["daily_count"], 8)
        self.assertGreaterEqual(result["scheduled_count"], 4)
        for entry in result["entries"]:
            self.assertTrue(entry["source_evidence"], entry["id"])
            for source in entry["source_evidence"]:
                self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")

    def test_write_outputs_keeps_website_catalog_mirror_in_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / CATALOG_PATH
            source.parent.mkdir(parents=True)
            source.write_text(
                '{"schema":"dreamco.engineering_scan_catalog.v1","scans":[]}\\n',
                encoding="utf-8",
            )
            result = {
                "generated_at": "2026-12-26T00:00:00+00:00",
                "repository": "DreamCo-Technologies/Dreamcobots",
                "commit_sha": None,
                "catalog_sha256": "a" * 64,
                "scan_count": 0,
                "wired_count": 0,
                "daily_count": 0,
                "scheduled_count": 0,
                "external_dependency_count": 0,
                "invalid_count": 0,
                "status": "valid",
                "entries": [],
                "errors": [],
                "truth_boundary": "Catalog presence is not runtime proof.",
            }

            write_outputs(root, result)

            mirror = root / WEBSITE_CATALOG_PATH
            self.assertTrue(mirror.is_file())
            self.assertEqual(
                mirror.read_text(encoding="utf-8"),
                source.read_text(encoding="utf-8"),
            )

    def test_external_connectors_are_not_claimed_as_daily_github_scans(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        entries = {entry["id"]: entry for entry in result["entries"]}
        for scan_id in ("gmail_github_notifications", "organizational_context_unblocked"):
            self.assertEqual(entries[scan_id]["status"], "external_dependency")
            self.assertFalse(entries[scan_id]["included_in_daily_mode"])
            self.assertTrue(entries[scan_id]["blocker"])

    def test_daily_entries_map_to_run_everything_steps_or_reusable_workflows(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        for entry in result["entries"]:
            kind = entry["execution"].get("kind")
            if kind == "run_everything_step" and entry["execution"].get("daily"):
                self.assertTrue(entry["wired_to_run_everything"], entry["id"])
                self.assertTrue(entry["included_in_daily_mode"], entry["id"])
            if kind == "reusable_workflow":
                self.assertTrue(entry["wired_to_run_everything"], entry["id"])
                self.assertTrue(entry["included_in_daily_mode"], entry["id"])
            if kind == "workflow":
                self.assertTrue(entry["scheduled"], entry["id"])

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
            source = "MAX_STEPS = [('one', ['python']), ('two', ['node'])]\n"
            path.write_text(source, encoding="utf-8")
            self.assertEqual(extract_run_steps(path), {"one", "two"})


if __name__ == "__main__":
    unittest.main()
