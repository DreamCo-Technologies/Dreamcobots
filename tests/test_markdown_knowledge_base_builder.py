from __future__ import annotations

import unittest

from scripts.build_markdown_knowledge_base import (
    build_catalog,
    build_outputs,
    classify_new_document,
)


def catalog_fixture():
    return {
        "schema_version": "1.0.0",
        "categories": [
            {
                "key": "reports-evidence",
                "name": "Reports & Evidence",
                "description": "Generated and reviewed engineering reports.",
                "index_path": "docs/knowledge-base/categories/reports.md",
                "count": 1,
            },
            {
                "key": "other-review",
                "name": "Other — Review Required",
                "description": "Documents requiring classification review.",
                "index_path": "docs/knowledge-base/categories/other-review.md",
                "count": 1,
            },
        ],
        "documents": [
            {
                "path": "reports/old.md",
                "source_blob_sha": "a" * 40,
                "size_bytes": 10,
                "category": "reports-evidence",
                "artifact_type": "report",
                "documentation_lifecycle_intent": "report",
                "evidence_status": "not_assessed",
                "tags": ["old"],
            }
        ],
        "duplicate_blob_groups": [],
        "source_commit": "1" * 40,
        "source_tree_sha": "2" * 40,
        "total_markdown_documents": 1,
    }


class MarkdownKnowledgeBaseBuilderTests(unittest.TestCase):
    def test_new_document_classification_is_deterministic_and_conservative(self):
        self.assertEqual(
            classify_new_document("reports/CI_FAILURE.md")[:3],
            ("reports-evidence", "report", "report"),
        )
        self.assertEqual(
            classify_new_document("docs/training/lesson.md")[:3],
            ("training-education", "implementation-guide", "learn"),
        )
        self.assertEqual(
            classify_new_document("unmapped/topic.md")[:3],
            ("other-review", "reference-document", "reference"),
        )

    def test_catalog_preserves_existing_classification_and_records_new_provenance(self):
        existing = catalog_fixture()
        source = {
            "reports/old.md": {"sha": "b" * 40, "size_bytes": 20},
            "unmapped/topic.md": {"sha": "c" * 40, "size_bytes": 30},
        }
        result = build_catalog(
            existing,
            source,
            source_commit="3" * 40,
            source_tree_sha="4" * 40,
            generated_at="2026-12-27",
        )
        documents = {item["path"]: item for item in result["documents"]}
        self.assertEqual(documents["reports/old.md"]["category"], "reports-evidence")
        self.assertEqual(documents["reports/old.md"]["source_blob_sha"], "b" * 40)
        self.assertEqual(documents["unmapped/topic.md"]["category"], "other-review")
        self.assertEqual(documents["unmapped/topic.md"]["evidence_status"], "not_assessed")
        self.assertEqual(result["source_commit"], "3" * 40)
        self.assertEqual(result["source_tree_sha"], "4" * 40)
        self.assertEqual(result["total_markdown_documents"], 2)

    def test_catalog_refuses_unreviewed_source_removal(self):
        existing = catalog_fixture()
        with self.assertRaisesRegex(ValueError, "source documents disappeared"):
            build_catalog(
                existing,
                {},
                source_commit="3" * 40,
                source_tree_sha="4" * 40,
                generated_at="2026-12-27",
            )

    def test_catalog_refuses_evidence_promotion_without_independent_review(self):
        existing = catalog_fixture()
        existing["documents"][0]["evidence_status"] = "production_ready"
        with self.assertRaisesRegex(ValueError, "must remain not_assessed"):
            build_catalog(
                existing,
                {"reports/old.md": {"sha": "b" * 40, "size_bytes": 20}},
                source_commit="3" * 40,
                source_tree_sha="4" * 40,
                generated_at="2026-12-27",
            )

    def test_generated_outputs_include_catalog_and_safe_relative_category_links(self):
        existing = catalog_fixture()
        source = {
            "reports/old.md": {"sha": "b" * 40, "size_bytes": 20},
            "unmapped/topic.md": {"sha": "c" * 40, "size_bytes": 30},
        }
        catalog = build_catalog(
            existing,
            source,
            source_commit="3" * 40,
            source_tree_sha="4" * 40,
            generated_at="2026-12-27",
        )
        outputs = build_outputs(catalog, repository_file_count=12)
        self.assertIn("docs/knowledge-base/catalog.json", outputs)
        self.assertIn("docs/knowledge-base/README.md", outputs)
        self.assertIn("docs/knowledge-base/TAXONOMY.md", outputs)
        self.assertIn("docs/knowledge-base/QUALITY_REPORT.md", outputs)
        self.assertIn("../../../reports/old.md", outputs["docs/knowledge-base/categories/reports.md"])
        self.assertIn("../../../unmapped/topic.md", outputs["docs/knowledge-base/categories/other-review.md"])
        self.assertIn('"evidence_status": "not_assessed"', outputs["docs/knowledge-base/catalog.json"])


if __name__ == "__main__":
    unittest.main()
