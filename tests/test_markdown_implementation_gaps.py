"""Tests for the dynamic Markdown-to-implementation gap audit."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.audit_markdown_implementation_gaps import (
    analyze_document,
    build,
    candidate_external_paths,
    candidate_path_templates,
    candidate_paths,
    render_report,
    tracked_markdown,
)

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads(
    (ROOT / "config/buddy/markdown-implementation-gap-policy.json").read_text(
        encoding="utf-8"
    )
)


class MarkdownImplementationGapTests(unittest.TestCase):
    def test_extracts_inline_and_markdown_link_paths(self):
        tick = chr(96)
        text = (
            "See "
            + tick
            + "tools/run.py"
            + tick
            + " and [the test](tests/test_run.py)."
        )
        self.assertEqual(candidate_paths(text), {"tools/run.py", "tests/test_run.py"})

    def test_ignores_empty_inline_code_and_empty_link_targets(self):
        tick = chr(96)
        self.assertEqual(
            candidate_paths("Empty " + tick + tick + " and [blank]()."), set()
        )

    def test_detects_missing_implementation_references(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tick = chr(96)
            row = analyze_document(
                "docs/plan.md",
                "Buddy must implement this. See "
                + tick
                + "server/missing.ts"
                + tick
                + ".",
                POLICY,
                root,
            )
            self.assertEqual(row["gap_status"], "broken_path_references")
            self.assertEqual(row["missing_paths"], ["server/missing.ts"])

    def test_distinguishes_code_paths_from_test_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "server").mkdir()
            (root / "tests").mkdir()
            (root / "server/app.ts").write_text("export const app = true")
            (root / "tests/app.test.ts").write_text("test('app', () => {})")
            tick = chr(96)
            text = (
                "Build "
                + tick
                + "server/app.ts"
                + tick
                + " and verify "
                + tick
                + "tests/app.test.ts"
                + tick
                + "."
            )
            row = analyze_document("docs/plan.md", text, POLICY, root)
            self.assertEqual(
                row["gap_status"],
                "implementation_and_test_paths_referenced_not_verified",
            )
            self.assertFalse(row["execution_verified"])

    def test_parent_relative_links_resolve_from_document_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "docs/nested").mkdir(parents=True)
            (root / "server").mkdir()
            (root / "tests").mkdir()
            (root / "server/app.ts").write_text("export const app = true")
            (root / "tests/app.test.ts").write_text("test('app', () => {})")
            row = analyze_document(
                "docs/nested/plan.md",
                "Build [app](../../server/app.ts) and test [app](../../tests/app.test.ts).",
                POLICY,
                root,
            )
            self.assertEqual(row["implementation_paths"], ["server/app.ts"])
            self.assertEqual(row["test_paths"], ["tests/app.test.ts"])
            self.assertEqual(row["missing_paths"], [])
            self.assertFalse(row["execution_verified"])

    def test_parent_relative_links_remain_missing_when_target_does_not_exist(self):
        with tempfile.TemporaryDirectory() as temp:
            row = analyze_document(
                "docs/plan.md",
                "See [missing](../server/missing.ts).",
                POLICY,
                Path(temp),
            )
            self.assertEqual(row["missing_paths"], ["server/missing.ts"])
            self.assertEqual(row["gap_status"], "broken_path_references")

    def test_parent_relative_reference_cannot_escape_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            root = parent / "repo"
            root.mkdir()
            (parent / "outside.py").write_text("private = True")
            row = analyze_document(
                "docs/plan.md", "See [outside](../../outside.py).", POLICY, root
            )
            self.assertEqual(row["referenced_paths"], [])
            self.assertEqual(row["missing_paths"], ["../../outside.py"])
            self.assertEqual(row["gap_status"], "broken_path_references")
            root_row = analyze_document(
                "README.md", "See [outside](../outside.py).", POLICY, root
            )
            self.assertEqual(root_row["referenced_paths"], [])
            self.assertEqual(root_row["missing_paths"], ["../outside.py"])

    def test_repository_symlink_cannot_claim_external_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            root = parent / "repo"
            (root / "server").mkdir(parents=True)
            (parent / "outside.py").write_text("private = True")
            (root / "server/outside.py").symlink_to(parent / "outside.py")
            row = analyze_document(
                "docs/plan.md", "See [outside](../server/outside.py).", POLICY, root
            )
            self.assertEqual(row["referenced_paths"], [])
            self.assertEqual(row["missing_paths"], ["../server/outside.py"])

    def test_document_relative_markdown_links_prefer_document_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for path in ("docs/pkg/lib/engine.py", "lib/engine.py"):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("pass")
            row = analyze_document(
                "docs/pkg/README.md", "[engine](lib/engine.py)", POLICY, root
            )
            self.assertEqual(row["referenced_paths"], ["docs/pkg/lib/engine.py"])
            self.assertEqual(row["missing_paths"], [])
            self.assertFalse(row["execution_verified"])

    def test_root_inline_reference_and_unique_package_relative_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for path in ("buddy/runtime.py", "pkg/data/input.json"):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("fixture")
            row = analyze_document(
                "pkg/notes/README.md",
                "See `buddy/runtime.py` and `data/input.json`.",
                POLICY,
                root,
            )
            self.assertEqual(
                row["referenced_paths"], ["buddy/runtime.py", "pkg/data/input.json"]
            )
            self.assertEqual(row["missing_paths"], [])

    def test_ambiguous_package_relative_inline_reference_remains_unresolved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for path in ("pkg/data/input.json", "pkg/notes/data/input.json"):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("fixture")
            row = analyze_document(
                "pkg/notes/README.md", "`data/input.json`", POLICY, root
            )
            self.assertEqual(row["referenced_paths"], [])
            self.assertEqual(row["missing_paths"], ["data/input.json"])

    def test_explicit_dot_relative_does_not_fall_back_to_repository_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "buddy").mkdir()
            (root / "buddy/runtime.py").write_text("pass")
            row = analyze_document(
                "docs/README.md", "[engine](./buddy/runtime.py)", POLICY, root
            )
            self.assertEqual(row["referenced_paths"], [])
            self.assertEqual(row["missing_paths"], ["docs/buddy/runtime.py"])

    def test_package_fallback_never_counts_untracked_or_outside_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            (root / "pkg/data").mkdir(parents=True)
            (root / "pkg/data/untracked.json").write_text("{}")
            outside = root.parent / "outside.json"
            outside.write_text("{}")
            (root / "pkg/data/outside.json").symlink_to(outside)
            (root / "pkg/data/linked.json").symlink_to(root / "pkg/data/untracked.json")
            row = analyze_document(
                "pkg/README.md",
                "`data/untracked.json` and `data/outside.json` and `data/linked.json`",
                POLICY,
                root,
                {"pkg/data/outside.json", "pkg/data/linked.json"},
            )
            self.assertEqual(row["referenced_paths"], [])
            self.assertEqual(
                row["missing_paths"],
                ["data/linked.json", "data/outside.json", "data/untracked.json"],
            )
            self.assertFalse(row["execution_verified"])

    def test_flags_inventory_counts_for_review(self):
        row = analyze_document(
            "README.md", "We have 1,051 bots across 45 divisions.", POLICY, ROOT
        )
        self.assertTrue(row["count_claim_review_required"])
        self.assertGreaterEqual(len(row["numeric_inventory_claims"]), 2)

    def test_path_templates_and_machine_local_paths_are_not_broken_repo_references(
        self,
    ):
        text = (
            "See `data/evidence/<asset_id>/<run>.json`, "
            "`benchmarks/america_gov/{sandbox.py,test_sandbox.py,catalog.json}`, "
            "and `/home/box/roadmap/_crons.json`."
        )
        templates = candidate_path_templates(text)
        external = candidate_external_paths(text)
        self.assertIn("data/evidence/<asset_id>/<run>.json", templates)
        self.assertIn(
            "benchmarks/america_gov/{sandbox.py,test_sandbox.py,catalog.json}",
            templates,
        )
        self.assertEqual(external, {"/home/box/roadmap/_crons.json"})
        self.assertEqual(candidate_paths(text), set())
        with tempfile.TemporaryDirectory() as temp:
            row = analyze_document("docs/template.md", text, POLICY, Path(temp))
            self.assertEqual(row["missing_paths"], [])
            self.assertEqual(set(row["path_templates"]), templates)
            self.assertEqual(set(row["external_paths"]), external)

    def test_dot_prefixed_github_workflow_paths_remain_repository_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            workflow = root / ".github/workflows/pages.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_text("name: Pages", encoding="utf-8")
            text = "See `.github/workflows/pages.yml` for the publishing workflow."
            self.assertEqual(candidate_paths(text), {".github/workflows/pages.yml"})
            row = analyze_document("docs/pages.md", text, POLICY, root)
            self.assertEqual(row["referenced_paths"], [".github/workflows/pages.yml"])
            self.assertEqual(row["missing_paths"], [])

    def test_generated_report_strips_trailing_whitespace(self):
        data = {
            "generated_at": "2026-11-24T00:00:00Z",
            "document_count": 1,
            "actionable_claim_lines": 1,
            "documents_with_missing_paths": 0,
            "documents_without_implementation_references": 1,
            "documents_without_test_references": 0,
            "documents_with_count_claims": 1,
            "numeric_inventory_claim_count": 1,
            "documents": [
                {
                    "numeric_inventory_claims": [
                        {"line": 1, "excerpt": "copied excerpt  "}
                    ],
                    "path": "docs/example.md",
                    "gap_status": "reference_only",
                    "actionable_claim_lines": 1,
                    "implementation_paths": [],
                    "test_paths": [],
                    "missing_paths": [],
                    "next_action": "Review evidence.",
                }
            ],
            "truth_boundary": "Reference mapping only.",
        }
        report = render_report(data)
        self.assertTrue(report.endswith("\n"))
        self.assertTrue(all(line == line.rstrip() for line in report.splitlines()))
        self.assertIn("- docs/example.md:1 — copied excerpt", report)

    def test_tracked_markdown_includes_md_and_mdx_and_respects_exclusions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "config/buddy").mkdir(parents=True)
            (root / "config/buddy/markdown-implementation-gap-policy.json").write_text(
                json.dumps(
                    {
                        "excluded_path_segments": ["node_modules"],
                        "excluded_paths": ["docs/excluded.md"],
                    }
                ),
                encoding="utf-8",
            )
            for relative in (
                "README.md",
                "docs/page.mdx",
                "docs/excluded.md",
                "docs/notes.txt",
                "node_modules/ignored.mdx",
            ):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            found = {
                path.relative_to(root).as_posix() for path in tracked_markdown(root)
            }
            self.assertEqual(found, {"README.md", "docs/page.mdx"})

    def test_build_embeds_structured_capability_compilation_summary(self):
        compiler = {
            "schema": "dreamco.markdown_capability_compilation.v1",
            "canonical_lane_count": 65,
            "markdown_documents_scanned": 12,
            "specifications_found": 3,
            "valid_specifications": 2,
            "candidate_ready": 1,
            "specification_only": 1,
            "example_blocks_ignored": 1,
            "errors": [{"source": "docs/bad.md", "error": "invalid JSON"}],
        }
        with (
            patch(
                "tools.audit_markdown_implementation_gaps.tracked_markdown",
                return_value=[],
            ),
            patch(
                "tools.audit_markdown_implementation_gaps.compile_repository",
                return_value=compiler,
            ),
        ):
            data = build(ROOT)
        summary = data["structured_capability_compilation"]
        self.assertEqual(summary["canonical_lane_count"], 65)
        self.assertEqual(summary["valid_specifications"], 2)
        self.assertEqual(summary["example_blocks_ignored"], 1)
        self.assertEqual(len(summary["errors"]), 1)
        self.assertFalse(summary["execution_performed"])
        self.assertFalse(summary["mastery_claimed"])

    def test_generator_factory_registers_the_shared_markdown_compiler(self):
        factory = json.loads(
            (ROOT / "config/dreamco-generator-factory.json").read_text(encoding="utf-8")
        )
        entries = [
            row
            for row in factory["generator_types"]
            if row["id"] == "markdown_capability_compiler"
        ]
        self.assertEqual(len(entries), 1)
        self.assertTrue(
            (ROOT / "buddy/builder/markdown_capability_compiler.py").is_file()
        )
        self.assertTrue(
            any(
                "explicit dreamco-capability-json" in rule
                for rule in factory["shared_rules"]
            )
        )

    def test_no_fixed_document_or_reference_ceiling(self):
        self.assertIsNone(POLICY["fixed_document_ceiling"])
        self.assertIsNone(POLICY["fixed_claim_ceiling"])
        self.assertIsNone(POLICY["fixed_reference_ceiling"])


if __name__ == "__main__":
    unittest.main()
