from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

from tools.refresh_markdown_requirements_audit import (
    CHECKS,
    inventory_fingerprint,
    reconcile,
)


def manifest(items):
    return {
        "schema": "dreamco.markdown_requirements_audit.v1",
        "generated_from": "test",
        "source_tree_sha": "0" * 40,
        "generated_at": "2026-01-01",
        "scope": "test",
        "counts": {
            "markdown_files": len(items),
            "completed": 0,
            "in_progress": 0,
            "not_started": len(items),
            "blocked": 0,
        },
        "criteria": [{"id": key, "label": key} for key in CHECKS],
        "items": items,
    }


def item(path, sha, state="not_started", evidence=None):
    return {
        "path": path,
        "size_bytes": 10,
        "blob_sha": sha,
        "group": "docs",
        "audit_state": state,
        "checklist": {key: "pending" for key in CHECKS},
        "evidence": evidence or [],
        "reviewed_at": None,
        "reviewer": None,
        "notes": "",
    }


class MarkdownRequirementsAuditRefreshTests(unittest.TestCase):
    def test_inventory_fingerprint_uses_null_and_newline_delimiters(self):
        actual = {
            "docs/b.md": {"blob_sha": "b" * 40, "size_bytes": 20},
            "docs/a.md": {"blob_sha": "a" * 40, "size_bytes": 10},
        }
        expected_bytes = (
            b"docs/a.md\0"
            + b"a" * 40
            + b"\0"
            + b"10\n"
            + b"docs/b.md\0"
            + b"b" * 40
            + b"\0"
            + b"20\n"
        )
        self.assertEqual(
            inventory_fingerprint(actual), hashlib.sha1(expected_bytes).hexdigest()
        )

    def test_unchanged_records_and_evidence_are_preserved(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old = item("docs/one.md", "a" * 40, "in_progress", evidence)
        result = reconcile(
            manifest([old]),
            {"docs/one.md": {"blob_sha": "a" * 40, "size_bytes": 12}},
            "c" * 40,
            "b" * 40,
            "2026-12-16",
        )
        self.assertEqual(result["items"][0]["audit_state"], "in_progress")
        self.assertEqual(result["items"][0]["evidence"], evidence)
        self.assertEqual(result["items"][0]["size_bytes"], 12)

    def test_new_paths_are_added_as_not_started(self):
        result = reconcile(
            manifest([]),
            {"docs/new.md": {"blob_sha": "c" * 40, "size_bytes": 20}},
            "c" * 40,
            "b" * 40,
            "2026-12-16",
        )
        self.assertEqual(result["counts"]["markdown_files"], 1)
        self.assertEqual(result["items"][0]["audit_state"], "not_started")
        self.assertEqual(
            result["items"][0]["checklist"], {key: "pending" for key in CHECKS}
        )

    def test_changed_blob_invalidates_review_but_preserves_old_evidence(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old = item("docs/one.md", "a" * 40, "in_progress", evidence)
        old["checklist"]["read_studied"] = "complete"
        result = reconcile(
            manifest([old]),
            {"docs/one.md": {"blob_sha": "d" * 40, "size_bytes": 30}},
            "c" * 40,
            "b" * 40,
            "2026-12-16",
        )
        updated = result["items"][0]
        self.assertEqual(updated["audit_state"], "not_started")
        self.assertEqual(updated["checklist"], {key: "pending" for key in CHECKS})
        self.assertEqual(updated["evidence"], [])
        self.assertEqual(updated["stale_evidence"], evidence)
        self.assertEqual(updated["previous_blob_sha"], "a" * 40)

    def test_removed_paths_are_archived_and_excluded_from_current_coverage(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old = item("docs/old.md", "a" * 40, "in_progress", evidence)
        result = reconcile(
            manifest([old]),
            {},
            "c" * 40,
            "b" * 40,
            "2026-12-16",
        )
        self.assertEqual(result["items"], [])
        self.assertEqual(result["counts"]["markdown_files"], 0)
        self.assertEqual(len(result["retired_items"]), 1)
        retired = result["retired_items"][0]
        self.assertEqual(retired["path"], "docs/old.md")
        self.assertEqual(retired["evidence"], evidence)
        self.assertEqual(retired["removed_from_tree_at_commit"], "b" * 40)
        self.assertIn("no longer tracked", retired["removal_note"])

    def test_restored_paths_keep_history_and_changed_blob_invalidates_proof(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old = item("docs/old.md", "a" * 40, "in_progress", evidence)
        old["stale_evidence"] = [{"type": "old_test"}]
        retired = reconcile(manifest([old]), {}, "c" * 40, "b" * 40, "2026-12-16")
        restored = reconcile(
            retired,
            {"docs/old.md": {"blob_sha": "a" * 40, "size_bytes": 20}},
            "d" * 40,
            "e" * 40,
            "2026-12-17",
        )
        self.assertEqual(restored["retired_items"], [])
        self.assertEqual(restored["items"][0]["evidence"], evidence)
        self.assertEqual(restored["items"][0]["restored_at_commit"], "e" * 40)
        changed = reconcile(
            retired,
            {"docs/old.md": {"blob_sha": "f" * 40, "size_bytes": 21}},
            "d" * 40,
            "e" * 40,
            "2026-12-17",
        )
        updated = changed["items"][0]
        self.assertEqual(updated["audit_state"], "not_started")
        self.assertEqual(updated["evidence"], [])
        self.assertEqual(updated["stale_evidence"], [{"type": "old_test"}, *evidence])

    def test_committed_snapshots_include_retired_items_archive(self):
        root = Path(__file__).resolve().parents[1]
        config = json.loads(
            (root / "config/markdown-requirements-audit.json").read_text()
        )
        website = json.loads(
            (root / "website/data/markdown-requirements-audit.json").read_text()
        )
        self.assertIn("retired_items", config)
        self.assertIn("retired_items", website)
        self.assertEqual(config["retired_items"], website["retired_items"])

    def test_counts_and_source_revision_are_refreshed(self):
        result = reconcile(
            manifest([]),
            {
                "README.md": {"blob_sha": "e" * 40, "size_bytes": 100},
                "docs/new.md": {"blob_sha": "f" * 40, "size_bytes": 200},
            },
            "c" * 40,
            "b" * 40,
            "2026-12-16",
        )
        self.assertEqual(result["source_tree_sha"], "c" * 40)
        self.assertEqual(
            result["counts"],
            {
                "markdown_files": 2,
                "completed": 0,
                "in_progress": 0,
                "not_started": 2,
                "blocked": 0,
            },
        )


if __name__ == "__main__":
    unittest.main()
