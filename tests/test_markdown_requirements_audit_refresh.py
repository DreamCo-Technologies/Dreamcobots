from __future__ import annotations

import hashlib
import unittest

from tools.refresh_markdown_requirements_audit import (
    CHECKS,
    inventory_fingerprint,
    is_regular_markdown_blob,
    reconcile,
)


def manifest(items):
    return {
        "schema": "dreamco.markdown_requirements_audit.v1",
        "generated_from": "test",
        "source_tree_sha": "0" * 40,
        "generated_at": "2026-01-01",
        "scope": "test",
        "counts": {"markdown_files": len(items), "completed": 0, "in_progress": 0,
                   "not_started": len(items), "blocked": 0},
        "criteria": [{"id": key, "label": key} for key in CHECKS],
        "items": items,
    }


def item(path, sha, state="not_started", evidence=None):
    return {
        "path": path, "size_bytes": 10, "blob_sha": sha, "group": "docs",
        "audit_state": state, "checklist": {key: "pending" for key in CHECKS},
        "evidence": evidence or [], "reviewed_at": None, "reviewer": None, "notes": "",
    }


class MarkdownRequirementsAuditRefreshTests(unittest.TestCase):
    def test_inventory_accepts_only_regular_markdown_blobs(self):
        self.assertTrue(is_regular_markdown_blob(b"100644", b"blob", "docs/guide.md"))
        self.assertTrue(is_regular_markdown_blob(b"100755", b"blob", "scripts/guide.mdx"))
        self.assertFalse(is_regular_markdown_blob(b"120000", b"blob", "docs/linked.md"))
        self.assertFalse(is_regular_markdown_blob(b"160000", b"commit", "docs/submodule.md"))
        self.assertFalse(is_regular_markdown_blob(b"100644", b"blob", "docs/guide.txt"))

    def test_inventory_fingerprint_uses_null_and_newline_delimiters(self):
        actual = {
            "docs/b.md": {"blob_sha": "b" * 40, "size_bytes": 20},
            "docs/a.md": {"blob_sha": "a" * 40, "size_bytes": 10},
        }
        expected_bytes = (
            b"docs/a.md\0" + b"a" * 40 + b"\0" + b"10\n"
            + b"docs/b.md\0" + b"b" * 40 + b"\0" + b"20\n"
        )
        self.assertEqual(inventory_fingerprint(actual), hashlib.sha1(expected_bytes).hexdigest())

    def test_unchanged_records_and_evidence_are_preserved(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old = item("docs/one.md", "a" * 40, "in_progress", evidence)
        result = reconcile(manifest([old]), {"docs/one.md": {"blob_sha": "a" * 40, "size_bytes": 12}}, "c" * 40, "b" * 40, "2026-12-16")
        self.assertEqual(result["items"][0]["audit_state"], "in_progress")
        self.assertEqual(result["items"][0]["evidence"], evidence)
        self.assertEqual(result["items"][0]["size_bytes"], 12)

    def test_new_paths_are_added_as_not_started(self):
        result = reconcile(manifest([]), {"docs/new.md": {"blob_sha": "c" * 40, "size_bytes": 20}}, "c" * 40, "b" * 40, "2026-12-16")
        self.assertEqual(result["counts"]["markdown_files"], 1)
        self.assertEqual(result["items"][0]["audit_state"], "not_started")
        self.assertEqual(result["items"][0]["checklist"], {key: "pending" for key in CHECKS})

    def test_changed_blob_invalidates_review_but_preserves_old_evidence(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old = item("docs/one.md", "a" * 40, "in_progress", evidence)
        old["checklist"]["read_studied"] = "complete"
        result = reconcile(manifest([old]), {"docs/one.md": {"blob_sha": "d" * 40, "size_bytes": 30}}, "c" * 40, "b" * 40, "2026-12-16")
        updated = result["items"][0]
        self.assertEqual(updated["audit_state"], "not_started")
        self.assertEqual(updated["checklist"], {key: "pending" for key in CHECKS})
        self.assertEqual(updated["evidence"], [])
        self.assertEqual(updated["stale_evidence"], evidence)
        self.assertEqual(updated["previous_blob_sha"], "a" * 40)

    def test_case_only_path_rename_preserves_audit_history(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old = item(".github/PULL_REQUEST_TEMPLATE.md", "a" * 40, "in_progress", evidence)
        actual = {
            ".github/pull_request_template.md": {
                "blob_sha": "a" * 40,
                "size_bytes": 12,
            }
        }
        result = reconcile(
            manifest([old]), actual, "c" * 40, "b" * 40, "2026-12-16"
        )
        migrated = result["items"][0]
        self.assertEqual(migrated["path"], ".github/pull_request_template.md")
        self.assertEqual(
            migrated["path_migration"],
            {
                "from": ".github/PULL_REQUEST_TEMPLATE.md",
                "to": ".github/pull_request_template.md",
                "kind": "case_only_path_rename",
            },
        )
        self.assertEqual(migrated["audit_state"], "in_progress")
        self.assertEqual(migrated["evidence"], evidence)

    def test_case_only_rename_merges_duplicate_records_without_losing_history(self):
        evidence = [{"type": "full_markdown_read", "blob_sha": "a" * 40}]
        old_upper = item(".github/PULL_REQUEST_TEMPLATE.md", "a" * 40, "in_progress", evidence)
        current_lower = item(".github/pull_request_template.md", "a" * 40)
        actual = {
            ".github/pull_request_template.md": {
                "blob_sha": "a" * 40,
                "size_bytes": 12,
            }
        }
        result = reconcile(
            manifest([old_upper, current_lower]),
            actual,
            "c" * 40,
            "b" * 40,
            "2026-12-16",
        )
        self.assertEqual(len(result["items"]), 1)
        migrated = result["items"][0]
        self.assertEqual(migrated["path"], ".github/pull_request_template.md")
        self.assertEqual(migrated["audit_state"], "not_started")
        self.assertEqual(
            migrated["path_migrations"][0]["prior_record"]["evidence"],
            evidence,
        )
        self.assertEqual(
            migrated["path_migrations"][0]["prior_record"]["audit_state"],
            "in_progress",
        )

    def test_ambiguous_case_only_rename_still_fails_closed(self):
        old = item(".github/PULL_REQUEST_TEMPLATE.md", "a" * 40)
        actual = {
            ".github/pull_request_template.md": {"blob_sha": "a" * 40, "size_bytes": 10},
            ".github/Pull_Request_Template.md": {"blob_sha": "b" * 40, "size_bytes": 11},
        }
        with self.assertRaisesRegex(ValueError, "refusing to discard"):
            reconcile(
                manifest([old]), actual, "c" * 40, "b" * 40, "2026-12-16"
            )

    def test_removed_paths_fail_instead_of_silently_dropping_records(self):
        with self.assertRaisesRegex(ValueError, "refusing to discard"):
            reconcile(manifest([item("docs/old.md", "a" * 40)]), {}, "c" * 40, "b" * 40, "2026-12-16")

    def test_counts_and_source_revision_are_refreshed(self):
        result = reconcile(manifest([]), {
            "README.md": {"blob_sha": "e" * 40, "size_bytes": 100},
            "docs/new.md": {"blob_sha": "f" * 40, "size_bytes": 200},
        }, "c" * 40, "b" * 40, "2026-12-16")
        self.assertEqual(result["source_tree_sha"], "c" * 40)
        self.assertEqual(result["counts"], {"markdown_files": 2, "completed": 0, "in_progress": 0,
                                             "not_started": 2, "blocked": 0})


if __name__ == "__main__":
    unittest.main()
