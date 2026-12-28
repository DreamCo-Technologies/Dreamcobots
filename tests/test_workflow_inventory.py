from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.workflow_inventory import (
    WorkflowInventoryError,
    _action_is_pinned,
    build_inventory,
    inspect_workflow,
)


class WorkflowInventoryTests(unittest.TestCase):
    def write(self, root: Path, relative: str, content: str) -> Path:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_action_pinning_requires_full_commit_sha(self):
        self.assertTrue(_action_is_pinned("actions/checkout@" + "a" * 40))
        self.assertFalse(_action_is_pinned("actions/checkout@v4"))
        self.assertFalse(_action_is_pinned("actions/checkout@abcdef"))

    def test_detects_broad_pr_trigger_and_unpinned_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = self.write(
                root,
                ".github/workflows/broad.yml",
                """
name: Broad PR
on:
  pull_request:
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
""",
            )
            result = inspect_workflow(path, root)
            self.assertTrue(result["broad_pull_request_trigger"])
            self.assertEqual(
                result["mutable_action_references"], ["actions/checkout@v4"]
            )
            self.assertEqual(result["jobs_without_timeout"], ["test"])

    def test_path_scoped_workflow_and_full_sha_action_are_recognized(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = self.write(
                root,
                ".github/workflows/scoped.yml",
                """
name: Scoped
on:
  pull_request:
    paths:
      - "buddy/**"
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: "10"
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - uses: ./.github/actions/local-check
""",
            )
            result = inspect_workflow(path, root)
            self.assertFalse(result["broad_pull_request_trigger"])
            self.assertIn("pull_request", result["path_filters"])
            self.assertEqual(result["mutable_action_references"], [])
            self.assertEqual(result["jobs_without_timeout"], [])
            self.assertEqual(result["runs_on"], ["ubuntu-latest"])

    def test_inventory_counts_workflows_and_duplicate_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(
                root,
                ".github/workflows/a.yml",
                "name: Duplicate\non: workflow_dispatch\njobs: {}\n",
            )
            self.write(
                root,
                ".github/workflows/b.yaml",
                "name: Duplicate\non: schedule\njobs: {}\n",
            )
            report = build_inventory(root)
            self.assertEqual(report["workflow_count"], 2)
            self.assertEqual(report["duplicate_workflow_names"], ["Duplicate"])

    def test_invalid_yaml_fails_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = self.write(
                root, ".github/workflows/invalid.yml", "name: [unterminated"
            )
            with self.assertRaises(WorkflowInventoryError):
                inspect_workflow(path, root)

    def test_high_cost_pull_request_workflows_have_path_scopes(self):
        from tools.workflow_inventory import ROOT

        report = build_inventory(ROOT)
        by_path = {item["path"]: item for item in report["workflows"]}
        for path in (
            ".github/workflows/dependency-review.yml",
            ".github/workflows/production-closure-audit.yml",
        ):
            self.assertIn(path, by_path)
            self.assertFalse(by_path[path]["broad_pull_request_trigger"], path)
            self.assertIn("pull_request", by_path[path]["path_filters"], path)
        for path in (
            ".github/workflows/dependency-review.yml",
            ".github/workflows/production-closure-audit.yml",
        ):
            self.assertTrue(by_path[path]["has_concurrency_control"], path)
        for path in (
            ".github/workflows/dependency-review.yml",
            ".github/workflows/repository-test-matrix.yml",
            ".github/workflows/production-closure-audit.yml",
        ):
            self.assertEqual(by_path[path]["mutable_action_references"], [], path)

    def test_broad_matrix_admission_has_only_bounded_cheap_unconditional_job(self):
        import yaml

        from tools.workflow_inventory import ROOT

        path = ROOT / ".github/workflows/repository-test-matrix.yml"
        actual = inspect_workflow(path, ROOT)
        self.assertTrue(actual["broad_pull_request_trigger"])
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        jobs = workflow["jobs"]
        admission = jobs.pop("detect-training-college-changes")
        self.assertLessEqual(int(admission["timeout-minutes"]), 10)
        self.assertNotIn("services", admission)
        self.assertEqual(
            admission["outputs"]["governed"],
            "${{ steps.incoming-inventory.outputs.governed }}",
        )
        step = next(
            step
            for step in admission["steps"]
            if step.get("id") == "incoming-inventory"
        )
        self.assertIn("incoming_test_coverage_receipt.py capture", step["run"])
        for name, job in jobs.items():
            self.assertEqual(job.get("needs"), "detect-training-college-changes", name)
            self.assertTrue(
                job.get("if", "").startswith(
                    "needs.detect-training-college-changes.outputs.governed == 'true'"
                ),
                name,
            )

    def test_cli_writes_a_machine_readable_report(self):
        import contextlib
        import io
        import json

        from tools.workflow_inventory import main

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(
                root,
                ".github/workflows/one.yml",
                "name: One\non: workflow_dispatch\njobs: {}\n",
            )
            report_path = root / "out" / "inventory.json"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["--repo-root", str(root), "--report", str(report_path)])
            self.assertEqual(code, 0)
            self.assertTrue(report_path.is_file())
            self.assertEqual(json.loads(report_path.read_text())["workflow_count"], 1)

    def test_missing_workflow_directory_is_not_treated_as_empty_success(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            self.assertRaises(WorkflowInventoryError),
        ):
            build_inventory(Path(tmp))


if __name__ == "__main__":
    unittest.main()
