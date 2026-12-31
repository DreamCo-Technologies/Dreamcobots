"""Regression tests for the fresh Actions-health evidence pipeline."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProblemRegistryWorkflowTests(unittest.TestCase):
    def test_problem_registry_builds_fresh_actions_evidence_and_preserves_audit_failure(
        self,
    ):
        workflow = (ROOT / ".github/workflows/problem-registry.yml").read_text(
            encoding="utf-8"
        )
        self.assertLess(
            workflow.index("python3 tools/audit_actions_health.py"),
            workflow.index("python3 tools/problem_registry.py"),
        )
        self.assertIn("id: actions_health", workflow)
        self.assertIn("continue-on-error: true", workflow)
        self.assertIn("if: always()", workflow.split("- name: Upload evidence", 1)[1])
        self.assertIn("steps.actions_health.outcome != 'success'", workflow)
        self.assertIn(
            "exit 1", workflow.split("- name: Enforce Actions health result", 1)[1]
        )
        self.assertIn("config/generated/actions-health-report.json", workflow)
        self.assertNotIn("contents: write", workflow)

    def test_problem_registry_keeps_static_failures_as_observed_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            workflows = root / ".github/workflows"
            workflows.mkdir(parents=True)
            (root / "package.json").write_text('{"scripts": {}}', encoding="utf-8")
            (workflows / "broken.yml").write_text(
                "name: fixture\non:\n  workflow_dispatch:\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm run missing-script\n",
                encoding="utf-8",
            )
            for tool in (
                "audit_actions_health.py",
                "problem_registry.py",
                "auto_repair_policy.py",
            ):
                shutil.copyfile(ROOT / "tools" / tool, root / "tools" / tool)

            def run(tool, *args):
                return subprocess.run(
                    [sys.executable, f"tools/{tool}", *args],
                    cwd=root,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=10,
                )

            self.assertEqual(run("problem_registry.py").returncode, 2)
            self.assertFalse((root / "config/generated/problem-registry.json").exists())
            self.assertEqual(run("audit_actions_health.py").returncode, 1)
            self.assertEqual(run("problem_registry.py").returncode, 0)
            path = root / "config/generated/problem-registry.json"
            self.assertEqual(run("auto_repair_policy.py", str(path)).returncode, 0)
            report = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["high"], 1)
            self.assertEqual(report["summary"]["resolved"], 0)
            self.assertTrue(
                all(item["status"] == "observed" for item in report["problems"])
            )
            self.assertTrue(
                all(
                    item["automation"]["decision"] == "owner_review_required"
                    for item in report["problems"]
                )
            )


if __name__ == "__main__":
    unittest.main()
