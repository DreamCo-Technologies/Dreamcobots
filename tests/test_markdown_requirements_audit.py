"""Regression tests for the per-file Markdown requirements audit."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MarkdownRequirementsAuditTests(unittest.TestCase):
    def test_manifest_covers_all_tracked_markdown_and_pages_copy(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/validate_markdown_requirements_audit.py"),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Markdown requirements audit: PASS", result.stdout)

    def test_removed_markdown_records_are_archived_without_becoming_current_coverage(
        self,
    ):
        from tools.refresh_markdown_requirements_audit import CHECKS, reconcile

        prior = {
            "schema": "dreamco.markdown_requirements_audit.v1",
            "criteria": [{"id": key} for key in CHECKS],
            "items": [
                {
                    "path": ".github/PULL_REQUEST_TEMPLATE.md",
                    "blob_sha": "old-blob",
                    "audit_state": "completed",
                    "evidence": [{"kind": "review", "sha": "old-blob"}],
                    "checklist": {key: "passed" for key in CHECKS},
                }
            ],
        }
        result = reconcile(
            prior,
            {},
            "tree-fingerprint",
            "commit-sha",
            "2026-12-22",
        )

        self.assertEqual(result["items"], [])
        self.assertEqual(len(result["retired_items"]), 1)
        retired = result["retired_items"][0]
        self.assertEqual(
            retired["tracking_status"], "archived_removed_from_tracked_tree"
        )
        self.assertEqual(retired["evidence"][0]["sha"], "old-blob")
        self.assertEqual(retired["removed_from_tree_at_commit"], "commit-sha")


if __name__ == "__main__":
    unittest.main()
