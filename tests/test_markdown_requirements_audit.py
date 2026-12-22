"""Regression tests for the per-file Markdown requirements audit."""

import subprocess
import sys
import unittest
from pathlib import Path

from tools.refresh_markdown_requirements_audit import CHECKS, reconcile

ROOT = Path(__file__).resolve().parents[1]


class MarkdownRequirementsAuditTests(unittest.TestCase):
    def test_removed_paths_are_archived_and_restored_without_losing_evidence(self):
        path = ".github/PULL_REQUEST_TEMPLATE.md"
        evidence = [{"kind": "review", "sha": "a" * 40}]
        manifest = {
            "schema": "dreamco.markdown_requirements_audit.v1",
            "criteria": [{"id": key} for key in CHECKS],
            "items": [
                {
                    "path": path,
                    "blob_sha": "b" * 40,
                    "size_bytes": 1470,
                    "audit_state": "in_progress",
                    "checklist": {key: "pending" for key in CHECKS},
                    "evidence": evidence,
                }
            ],
        }
        archived = reconcile(manifest, {}, "c" * 40, "d" * 40, "2026-12-22")
        self.assertEqual(archived["items"], [])
        self.assertEqual(archived["archived_items"][0]["path"], path)
        self.assertEqual(archived["archived_items"][0]["evidence"], evidence)

        restored = reconcile(
            archived,
            {path: {"blob_sha": "b" * 40, "size_bytes": 1470}},
            "e" * 40,
            "f" * 40,
            "2026-12-22",
        )
        self.assertEqual([item["path"] for item in restored["items"]], [path])
        self.assertEqual(restored["items"][0]["evidence"], evidence)
        self.assertEqual(restored["archived_items"], [])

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


if __name__ == "__main__":
    unittest.main()
