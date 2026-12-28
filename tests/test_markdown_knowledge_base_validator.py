from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.validate_markdown_knowledge_base import validate_catalog


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()


class MarkdownKnowledgeBaseValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="markdown-kb-validator-")
        self.root = Path(self.temporary.name)
        git(self.root, "init", "-b", "main")
        git(self.root, "config", "user.name", "Knowledge Base Test")
        git(self.root, "config", "user.email", "kb-test@example.invalid")
        (self.root / "source.md").write_text(
            "# Source\n\nA governed reference document.\n", encoding="utf-8"
        )
        git(self.root, "add", "source.md")
        git(self.root, "commit", "-m", "source snapshot")
        self.source_commit = git(self.root, "rev-parse", "HEAD")
        self.source_tree_sha = git(
            self.root, "rev-parse", f"{self.source_commit}^{{tree}}"
        )
        self.blob_sha = git(self.root, "rev-parse", f"{self.source_commit}:source.md")
        self.size_bytes = int(git(self.root, "cat-file", "-s", self.blob_sha))

        index_path = self.root / "docs/knowledge-base/categories/reference.md"
        index_path.parent.mkdir(parents=True)
        index_path.write_text(
            "# Reference\n\n**Documents:** 1\n\n- [Source](../../../source.md)\n",
            encoding="utf-8",
        )
        git(self.root, "add", "docs/knowledge-base/categories/reference.md")
        git(self.root, "commit", "-m", "knowledge-base index")

        self.catalog = {
            "schema_version": "1.0.0",
            "source_commit": self.source_commit,
            "source_tree_sha": self.source_tree_sha,
            "total_markdown_documents": 1,
            "classification_method": "repository_path_and_filename_rules_v1",
            "categories": [
                {
                    "key": "reference-knowledge",
                    "name": "Reference & Knowledge Library",
                    "count": 1,
                    "index_path": "docs/knowledge-base/categories/reference.md",
                }
            ],
            "duplicate_blob_groups": [],
            "documents": [
                {
                    "path": "source.md",
                    "category": "reference-knowledge",
                    "artifact_type": "reference-document",
                    "documentation_lifecycle_intent": "reference",
                    "evidence_status": "not_assessed",
                    "classification_method": "repository_path_and_filename_rules_v1",
                    "source_blob_sha": self.blob_sha,
                    "size_bytes": self.size_bytes,
                    "tags": ["source", "reference"],
                }
            ],
        }

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_valid_catalog_passes_provenance_and_link_checks(self) -> None:
        self.assertEqual(validate_catalog(self.catalog, self.root), [])

    def test_rejects_stale_blob_sha(self) -> None:
        self.catalog["documents"][0]["source_blob_sha"] = "0" * 40
        errors = validate_catalog(self.catalog, self.root)
        self.assertTrue(any("source_blob_sha" in error for error in errors))

    def test_rejects_wrong_category_count(self) -> None:
        self.catalog["categories"][0]["count"] = 2
        errors = validate_catalog(self.catalog, self.root)
        self.assertTrue(any("declared count" in error for error in errors))

    def test_rejects_missing_category_link(self) -> None:
        index = self.root / "docs/knowledge-base/categories/reference.md"
        index.write_text("# Empty index\n", encoding="utf-8")
        errors = validate_catalog(self.catalog, self.root)
        self.assertTrue(any("missing relative link" in error for error in errors))

    def test_rejects_evidence_status_promotion_without_review(self) -> None:
        self.catalog["documents"][0]["evidence_status"] = "production_ready"
        errors = validate_catalog(self.catalog, self.root)
        self.assertTrue(any("must remain not_assessed" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
