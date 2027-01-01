from __future__ import annotations

import unittest

from tools.build_documentation_catalog import (
    OUTPUTS,
    build_catalog,
    canonical,
    classify_path,
    validate_override,
)


class DocumentationCatalogTests(unittest.TestCase):
    def test_plan_paths_are_triaged_as_plans(self):
        self.assertEqual(classify_path("docs/plans/launch-plan.md")[0], "plan")
        self.assertEqual(classify_path("docs/PRODUCT_ROADMAP.md")[0], "plan")
        self.assertEqual(classify_path("docs/product-roadmap.md")[0], "plan")
        self.assertEqual(classify_path("docs/roadmap-product.md")[0], "plan")
        self.assertEqual(classify_path("docs/strategy.md")[0], "plan")

    def test_draft_and_backlog_paths_need_work(self):
        self.assertEqual(classify_path("docs/drafts/feature.md")[0], "needs_work")
        self.assertEqual(classify_path("docs/incomplete-audit.md")[0], "needs_work")

    def test_unmarked_document_defaults_to_needs_testing(self):
        self.assertEqual(classify_path("docs/architecture.md")[0], "needs_testing")

    def test_tested_override_requires_exact_commit_run_and_test_paths(self):
        commit = "a" * 40
        paths = ["docs/architecture.md", "tests/test_architecture.py"]
        override = {
            "overrides": [
                {
                    "path": "docs/architecture.md",
                    "status": "tested",
                    "verified_commit": commit,
                    "workflow_run_url": "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/123",
                    "test_paths": ["tests/test_architecture.py"],
                }
            ]
        }
        result = build_catalog(paths, override, commit)
        item = result["items"][0]
        self.assertEqual(item["status"], "tested")
        self.assertEqual(
            result["summary"]["status_counts"]["tested"]["percent_tenths"], 1000
        )

    def test_stale_or_missing_test_evidence_cannot_claim_tested(self):
        paths = ["docs/architecture.md", "tests/test_architecture.py"]
        record = {
            "path": "docs/architecture.md",
            "status": "tested",
            "verified_commit": "b" * 40,
            "workflow_run_url": "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/123",
            "test_paths": ["tests/test_architecture.py"],
        }
        with self.assertRaises(ValueError):
            validate_override(
                record["path"], record, set(paths), "a" * 40, {"docs/architecture.md"}
            )

    def test_all_markdown_files_are_counted_and_percentages_are_bounded(self):
        payload = build_catalog(
            ["README.md", "docs/plans/a.md", "tests/test_docs.py"],
            {"overrides": []},
            "a" * 40,
        )
        self.assertEqual(payload["summary"]["markdown_file_count"], 2)
        self.assertEqual(payload["summary"]["classified_markdown_count"], 2)
        self.assertEqual(
            sum(row["count"] for row in payload["summary"]["status_counts"].values()), 2
        )
        self.assertTrue(
            all(
                0 <= row["percent_tenths"] <= 1000
                for row in payload["summary"]["status_counts"].values()
            )
        )

    def test_committed_copies_are_compact_so_the_public_site_stays_small(self):
        payload = {"b": [1, {"c": "é"}], "a": 2}
        self.assertEqual(canonical(payload), '{"a":2,"b":[1,{"c":"é"}]}\n')
        for output in OUTPUTS:
            self.assertEqual(output.read_text(encoding="utf-8").count("\n"), 1, output)


if __name__ == "__main__":
    unittest.main()
