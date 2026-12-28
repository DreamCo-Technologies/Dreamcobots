from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.build_engineering_scan_catalog import (
    ROOT,
    build_snapshot,
    extract_run_steps,
    public_snapshot,
    safe_source,
)


class EngineeringScanCatalogTests(unittest.TestCase):
    def test_public_catalog_mirror_matches_validated_snapshot(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        public = ROOT / "website/data/engineering-scan-catalog.json"
        self.assertEqual(
            json.loads(public.read_text(encoding="utf-8")), public_snapshot(result)
        )

    def test_public_catalog_never_includes_private_source_evidence(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        result["entries"][0]["source_evidence"] = [
            {"path": ".agents/private.md", "excerpt": "synthetic-private-marker"}
        ]
        result["entries"][0]["execution"] = {"target": "private synthetic command"}
        data = public_snapshot(result)
        self.assertNotIn("synthetic-private-marker", json.dumps(data))
        self.assertNotIn("private synthetic command", json.dumps(data))
        self.assertEqual(len(data["entries"]), result["scan_count"])

    def test_pages_deploy_does_not_overwrite_canonical_catalog(self):
        workflow = (ROOT / ".github/workflows/deploy-buddy-pages.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("python3 tools/build_engineering_scan_catalog.py", workflow)
        self.assertNotIn(
            "cp config/generated/engineering-scan-catalog-latest.json "
            "website/data/engineering-scan-catalog.json",
            workflow,
        )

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

    def test_external_connectors_are_not_claimed_as_daily_github_scans(self):
        result = build_snapshot(ROOT, generated_at="2026-12-17T00:00:00+00:00")
        entries = {entry["id"]: entry for entry in result["entries"]}
        for scan_id in (
            "gmail_github_notifications",
            "organizational_context_unblocked",
        ):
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

    def test_run_step_extraction_rejects_non_string_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "runner.py"
            path.write_text("MAX_STEPS = [(123, ['python'])]\n", encoding="utf-8")
            message = "step names must be string literals"
            with self.assertRaisesRegex(TypeError, message):
                extract_run_steps(path)

    def test_run_step_extraction_reads_only_literal_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "runner.py"
            path.write_text(
                "MAX_STEPS = [('one', ['python']), ('two', ['node'])]\n",
                encoding="utf-8",
            )
            self.assertEqual(extract_run_steps(path), {"one", "two"})


if __name__ == "__main__":
    unittest.main()
