from __future__ import annotations

import unittest

from tools.refresh_markdown_requirements_audit import CHECKS, reconcile


def manifest_fixture():
    return {
        "schema": "dreamco.markdown_requirements_audit.v1",
        "criteria": [{"id": key} for key in CHECKS],
        "items": [
            {
                "path": "current.md",
                "size_bytes": 12,
                "blob_sha": "a" * 40,
                "group": "root",
                "audit_state": "completed",
                "checklist": {key: "complete" for key in CHECKS},
                "evidence": [{"kind": "review", "reference": "prior-review"}],
                "reviewed_at": "2026-12-20T00:00:00Z",
                "reviewer": "owner",
                "notes": "Existing review record.",
            },
            {
                "path": ".github/PULL_REQUEST_TEMPLATE.md",
                "size_bytes": 1470,
                "blob_sha": "b" * 40,
                "group": ".github",
                "audit_state": "not_started",
                "checklist": {key: "pending" for key in CHECKS},
                "evidence": [{"kind": "historical", "reference": "old-snapshot"}],
                "reviewed_at": None,
                "reviewer": None,
                "notes": "Historical template inventory.",
            },
        ],
    }


class MarkdownRequirementsAuditReconciliationTests(unittest.TestCase):
    def test_untracked_source_is_archived_without_discarding_history(self):
        manifest = manifest_fixture()
        result = reconcile(
            manifest,
            {"current.md": {"size_bytes": 14, "blob_sha": "c" * 40}},
            source_tree_sha="d" * 40,
            head_sha="e" * 40,
            generated_at="2026-12-27",
        )
        self.assertEqual([item["path"] for item in result["items"]], ["current.md"])
        self.assertEqual(len(result["archived_items"]), 1)
        archived = result["archived_items"][0]
        self.assertEqual(archived["path"], ".github/PULL_REQUEST_TEMPLATE.md")
        self.assertEqual(archived["source_status"], "not_tracked_at_snapshot")
        self.assertEqual(archived["observed_absent_at_commit"], "e" * 40)
        self.assertEqual(archived["last_known_blob_sha"], "b" * 40)
        self.assertIsNone(archived["current_blob_sha"])
        self.assertEqual(archived["evidence"], [{"kind": "historical", "reference": "old-snapshot"}])
        self.assertEqual(archived["checklist"], {key: "pending" for key in CHECKS})
        self.assertEqual(result["counts"]["archived_markdown_files"], 1)
        self.assertEqual(result["counts"]["markdown_files"], 1)

    def test_changed_current_blob_invalidates_review_but_retains_stale_evidence(self):
        manifest = manifest_fixture()
        result = reconcile(
            manifest,
            {
                "current.md": {"size_bytes": 15, "blob_sha": "f" * 40},
                ".github/PULL_REQUEST_TEMPLATE.md": {"size_bytes": 1470, "blob_sha": "b" * 40},
            },
            source_tree_sha="d" * 40,
            head_sha="e" * 40,
            generated_at="2026-12-27",
        )
        current = next(item for item in result["items"] if item["path"] == "current.md")
        self.assertEqual(current["audit_state"], "not_started")
        self.assertEqual(current["stale_evidence"], [{"kind": "review", "reference": "prior-review"}])
        self.assertEqual(current["previous_blob_sha"], "a" * 40)
        self.assertEqual(result["archived_items"], [])

    def test_rejects_invalid_criteria_and_duplicate_existing_paths(self):
        manifest = manifest_fixture()
        manifest["criteria"] = []
        with self.assertRaisesRegex(ValueError, "criteria"):
            reconcile(manifest, {}, "d" * 40, "e" * 40, "2026-12-27")
        manifest = manifest_fixture()
        manifest["items"].append(dict(manifest["items"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate or missing paths"):
            reconcile(manifest, {}, "d" * 40, "e" * 40, "2026-12-27")


if __name__ == "__main__":
    unittest.main()
