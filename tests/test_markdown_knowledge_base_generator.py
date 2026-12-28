from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.build_markdown_knowledge_base import (
    build_catalog,
    classify_new_document,
    generate,
)


def base_catalog():
    return {
        "schema_version": "1.0.0",
        "repository": "DreamCo-Technologies/Dreamcobots",
        "source_branch": "main",
        "source_commit": "a" * 40,
        "source_tree_sha": "b" * 40,
        "generated_at": "2026-12-17",
        "total_markdown_documents": 1,
        "classification_method": "repository_path_and_filename_rules_v1",
        "categories": [
            {
                "key": "training-education",
                "name": "Training",
                "description": "Courses",
                "count": 1,
                "index_path": "docs/knowledge-base/categories/training.md",
            },
            {
                "key": "infrastructure-devops",
                "name": "Infrastructure",
                "description": "CI",
                "count": 0,
                "index_path": "docs/knowledge-base/categories/infrastructure.md",
            },
            {
                "key": "reports-evidence",
                "name": "Reports",
                "description": "Reports",
                "count": 0,
                "index_path": "docs/knowledge-base/categories/reports.md",
            },
            {
                "key": "other-review",
                "name": "Review",
                "description": "Review",
                "count": 0,
                "index_path": "docs/knowledge-base/categories/review.md",
            },
        ],
        "duplicate_blob_groups": [],
        "documents": [
            {
                "path": "buddy/bootcamp/course.md",
                "category": "training-education",
                "artifact_type": "curriculum",
                "documentation_lifecycle_intent": "learn",
                "evidence_status": "not_assessed",
                "classification_method": "repository_path_and_filename_rules_v1",
                "source_blob_sha": "1" * 40,
                "size_bytes": 10,
                "tags": ["bootcamp", "course"],
            }
        ],
    }


class MarkdownKnowledgeBaseGeneratorTests(unittest.TestCase):
    def test_generated_only_commit_is_idempotent_but_source_change_refreshes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            def run_git(*args):
                return subprocess.check_output(
                    ["git", *args], cwd=root, text=True
                ).strip()

            run_git("init", "-q", "-b", "main")
            run_git("config", "user.name", "Knowledge Test")
            run_git("config", "user.email", "knowledge@example.invalid")
            source = root / "buddy/bootcamp/course.md"
            source.parent.mkdir(parents=True)
            source.write_text("# Source course\n", encoding="utf-8")
            catalog_path = root / "docs/knowledge-base/catalog.json"
            catalog_path.parent.mkdir(parents=True)
            catalog_path.write_text(json.dumps(base_catalog()), encoding="utf-8")
            run_git("add", ".")
            run_git("commit", "-qm", "source and seed")
            source_commit = run_git("rev-parse", "HEAD")
            self.assertTrue(generate(root, check=False))
            first = catalog_path.read_bytes()
            run_git("add", ".")
            run_git("commit", "-qm", "generated views only")
            self.assertNotEqual(run_git("rev-parse", "HEAD"), source_commit)
            self.assertEqual(generate(root, check=False), [])
            self.assertEqual(generate(root, check=True), [])
            self.assertEqual(catalog_path.read_bytes(), first)
            self.assertEqual(json.loads(first)["source_commit"], source_commit)

            source.write_text("# Source course\nNew requirement.\n", encoding="utf-8")
            run_git("add", str(source.relative_to(root)))
            run_git("commit", "-qm", "change canonical input")
            new_source_commit = run_git("rev-parse", "HEAD")
            with self.assertRaisesRegex(ValueError, "tracked Markdown differs"):
                generate(root, check=True)
            self.assertTrue(generate(root, check=False))
            self.assertEqual(
                json.loads(catalog_path.read_bytes())["source_commit"],
                new_source_commit,
            )
            self.assertEqual(generate(root, check=False), [])
            self.assertEqual(generate(root, check=True), [])

    def test_new_document_classification_is_conservative_and_deterministic(self):
        self.assertEqual(
            classify_new_document("docs/BUDDY_ONET_31_TASK_SNAPSHOT_IMPORT.md")[:3],
            ("training-education", "implementation-guide", "learn"),
        )
        self.assertEqual(
            classify_new_document("docs/BUDDY_READ_ONLY_PR_TRIAGE.md")[:3],
            ("infrastructure-devops", "runbook", "operate"),
        )
        self.assertEqual(
            classify_new_document("docs/GITHUB_ACTIONS_CONCURRENCY_POLICY.md")[:3],
            ("infrastructure-devops", "policy", "govern"),
        )
        self.assertEqual(
            classify_new_document("reports/MASTERBOT_ROLE_ASSIGNMENT_STATUS.md")[:3],
            ("reports-evidence", "report", "report"),
        )
        self.assertEqual(
            classify_new_document("unknown/unclear-topic.md")[:3],
            ("other-review", "reference-document", "reference"),
        )

    def test_catalog_preserves_existing_classification_and_adds_new_paths(self):
        existing = base_catalog()
        entries = {
            "buddy/bootcamp/course.md": {"sha": "2" * 40, "size_bytes": 20},
            "reports/new-status.md": {"sha": "3" * 40, "size_bytes": 30},
        }
        catalog = build_catalog(existing, entries, "c" * 40, "d" * 40, "2026-12-17")
        self.assertEqual(catalog["total_markdown_documents"], 2)
        old, new = catalog["documents"]
        self.assertEqual(old["category"], "training-education")
        self.assertEqual(old["artifact_type"], "curriculum")
        self.assertEqual(old["source_blob_sha"], "2" * 40)
        self.assertEqual(new["path"], "reports/new-status.md")
        self.assertEqual(new["category"], "reports-evidence")
        self.assertEqual(new["artifact_type"], "report")
        self.assertEqual(new["documentation_lifecycle_intent"], "report")
        self.assertEqual(new["evidence_status"], "not_assessed")
        self.assertEqual(new["source_blob_sha"], "3" * 40)
        self.assertEqual(new["size_bytes"], 30)
        self.assertEqual(catalog["categories"][2]["count"], 1)

    def test_catalog_refuses_to_drop_existing_source_paths(self):
        with self.assertRaisesRegex(ValueError, "source documents disappeared"):
            build_catalog(base_catalog(), {}, "c" * 40, "d" * 40, "2026-12-17")

    def test_duplicate_groups_are_recomputed_from_source_blob_hashes(self):
        entries = {
            "buddy/bootcamp/course.md": {"sha": "1" * 40, "size_bytes": 10},
            "reports/duplicate.md": {"sha": "1" * 40, "size_bytes": 10},
        }
        catalog = build_catalog(
            base_catalog(), entries, "c" * 40, "d" * 40, "2026-12-17"
        )
        self.assertEqual(
            catalog["duplicate_blob_groups"],
            [
                {
                    "blob_sha": "1" * 40,
                    "paths": ["buddy/bootcamp/course.md", "reports/duplicate.md"],
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
