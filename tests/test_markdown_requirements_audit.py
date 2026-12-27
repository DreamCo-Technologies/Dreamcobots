"""Regression tests for the per-file Markdown requirements audit."""
import subprocess
import sys
import unittest
from pathlib import Path

from tools.refresh_markdown_requirements_audit import CHECKS, reconcile

ROOT = Path(__file__).resolve().parents[1]

class MarkdownRequirementsAuditTests(unittest.TestCase):
    def test_removed_markdown_keeps_historical_evidence_outside_active_inventory(self):
        evidence = [{"kind": "review", "reference": "https://example.invalid/review/1"}]
        prior = {
            "path": ".github/PULL_REQUEST_TEMPLATE.md",
            "size_bytes": 120,
            "blob_sha": "a" * 40,
            "audit_state": "completed",
            "checklist": {key: "complete" for key in CHECKS},
            "evidence": evidence,
            "reviewed_at": "2026-12-20T00:00:00Z",
            "reviewer": "independent-reviewer",
            "notes": "Previously reviewed source.",
        }
        manifest = {
            "schema": "dreamco.markdown_requirements_audit.v1",
            "criteria": [{"id": key} for key in CHECKS],
            "items": [prior],
        }

        result = reconcile(
            manifest,
            {},
            source_tree_sha="tree-fingerprint",
            head_sha="removed-source-commit",
            generated_at="2026-12-27",
        )

        self.assertEqual(result["items"], [])
        self.assertEqual(result["counts"]["markdown_files"], 0)
        self.assertEqual(len(result["archived_items"]), 1)
        archived = result["archived_items"][0]
        self.assertEqual(archived["path"], prior["path"])
        self.assertIn("no longer tracked", archived["archive_reason"])
        self.assertEqual(archived["archived_at_commit"], "removed-source-commit")
        self.assertEqual(archived["evidence"], evidence)
        self.assertEqual(archived["checklist"], prior["checklist"])

    def test_manifest_covers_all_tracked_markdown_and_pages_copy(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools/validate_markdown_requirements_audit.py")],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Markdown requirements audit: PASS", result.stdout)

if __name__ == "__main__":
    unittest.main()
