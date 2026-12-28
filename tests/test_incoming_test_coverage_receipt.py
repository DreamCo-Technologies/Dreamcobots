"""Actual Git fixtures and continuous intake receipt contract tests."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import incoming_test_coverage_receipt as receipt
from tools import offline_component_lab

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/repository-test-matrix.yml"


def git(root, *args):
    return (
        subprocess.check_output(
            ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL
        )
        .decode()
        .strip()
    )


class IncomingTestCoverageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "Synthetic Fixture")
        git(self.root, "config", "user.email", "fixture@example.invalid")
        for name in ("tools", ".github/workflows", "docs", "tests"):
            (self.root / name).mkdir(parents=True)
        (self.root / "package-lock.json").write_text('{"lockfileVersion":3}')
        (self.root / "tools/check.py").write_text("pass\n")
        (self.root / "docs/old.md").write_text("# Old\n")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "base")
        self.base = git(self.root, "rev-parse", "HEAD")
        (self.root / "package-lock.json").write_text(
            '{"lockfileVersion":3,"packages":{}}'
        )
        (self.root / ".github/workflows/check.yml").write_text("name: Fixture\n")
        (self.root / "tools/check.py").write_text("print('synthetic')\n")
        (self.root / "docs/old.md").rename(self.root / "docs/new.md")
        (self.root / "docs/private-note.md").write_text("# Private path withheld\n")
        (self.root / "tests/test_check.py").write_text("assert True\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "incoming")
        self.head = git(self.root, "rev-parse", "HEAD")

    def capture(self, event="pull_request", base=None):
        with patch.object(receipt, "network_guard_status", return_value="unverified"):
            return receipt.capture(
                self.root, self.head, event, self.base if base is None else base
            )

    def test_exact_pr_coverage_includes_dependency_tool_workflow_and_rename(self):
        report = self.capture()
        inventory = report["inventory"]
        self.assertEqual(inventory["source_commit"], self.head)
        self.assertEqual(inventory["event_base_commit"], self.base)
        self.assertEqual(inventory["comparison_base_commit"], self.base)
        self.assertEqual(inventory["coverage_scope"], "pull_request_merge_base_diff")
        categories = inventory["category_counts"]
        self.assertEqual(
            categories,
            {
                "dependency_manifest": 1,
                "workflow": 1,
                "tool_or_script": 1,
                "documentation": 3,
                "tests": 1,
            },
        )
        self.assertEqual(inventory["path_count"], sum(categories.values()))
        rows = {
            row["path"]: row for row in inventory["paths"] if row["path"] is not None
        }
        self.assertEqual(rows["docs/old.md"]["change_status"], "D")
        self.assertEqual(rows["docs/new.md"]["change_status"], "A")
        self.assertIn(
            "Dependency Review",
            rows["package-lock.json"]["expected_verification_lanes"],
        )
        self.assertIn(
            "Actions Health",
            rows[".github/workflows/check.yml"]["expected_verification_lanes"],
        )
        self.assertEqual(inventory["withheld_path_count"], 1)
        self.assertTrue(
            all(not row["per_path_execution_verified"] for row in inventory["paths"])
        )
        self.assertNotIn("private-note", json.dumps(report))
        self.assertFalse(report["production_ready"])
        self.assertEqual(report["status"], "inventory_only_not_tested")

    def test_component_lab_actual_static_checks_and_no_execution_claim(self):
        report = self.capture()
        lab = report["component_lab"]
        self.assertEqual(lab["revision"], self.head)
        self.assertEqual(len(lab["rows"]), report["inventory"]["path_count"])
        rows = {row["path"]: row for row in lab["rows"]}
        self.assertEqual(rows["tools/check.py"]["static_status"], "PASS")
        self.assertEqual(rows["tools/check.py"]["static_check"], "python_ast")
        self.assertEqual(rows["package-lock.json"]["static_status"], "PASS")
        self.assertEqual(
            rows[".github/workflows/check.yml"]["static_status"],
            "PASS" if offline_component_lab.yaml is not None else "UNAVAILABLE",
        )
        self.assertEqual(rows["docs/old.md"]["static_status"], "UNTESTED")
        self.assertEqual(rows[None]["static_status"], "BLOCKED")
        self.assertTrue(
            all(row["execution_status"] == "UNTESTED" for row in lab["rows"])
        )
        self.assertFalse(lab["training_verified"])
        self.assertFalse(lab["production_ready"])

    def test_component_lab_invalid_code_and_skill_bot_categories(self):
        (self.root / "skills").mkdir()
        (self.root / "bots").mkdir()
        (self.root / "skills/SKILL.md").write_text("# Local skill")
        (self.root / "bots/manifest.json").write_text("{bad")
        (self.root / "tools/invalid.py").write_text("def invalid(")
        (self.root / "tools/never_execute.py").write_text(
            "raise RuntimeError('never execute')"
        )
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "static errors")
        self.head = git(self.root, "rev-parse", "HEAD")
        rows = {row["path"]: row for row in self.capture()["component_lab"]["rows"]}
        self.assertIn("skill", rows["skills/SKILL.md"]["categories"])
        self.assertIn("bot", rows["bots/manifest.json"]["categories"])
        self.assertEqual(rows["bots/manifest.json"]["static_status"], "FAIL")
        self.assertEqual(rows["tools/invalid.py"]["static_status"], "FAIL")
        self.assertEqual(rows["tools/never_execute.py"]["static_status"], "PASS")
        self.assertEqual(rows["tools/never_execute.py"]["execution_status"], "UNTESTED")

    def test_component_lab_yaml_absence_is_not_pass(self):
        with patch.object(offline_component_lab, "yaml", None):
            rows = {row["path"]: row for row in self.capture()["component_lab"]["rows"]}
        self.assertEqual(
            rows[".github/workflows/check.yml"]["static_status"], "UNAVAILABLE"
        )

    def test_component_lab_tampered_digest_rejected(self):
        report = self.capture()
        report["component_lab"]["production_ready"] = True
        with self.assertRaises(ValueError):
            receipt.finalize(
                self.root,
                report,
                self.head,
                {key: "success" for key in receipt.STEP_NAMES},
                "success",
            )

    def test_full_schedule_snapshot_and_push_exact_predecessor(self):
        full = self.capture("schedule", "")["inventory"]
        self.assertEqual(full["coverage_scope"], "full_tracked_snapshot")
        self.assertIsNone(full["event_base_commit"])
        self.assertEqual(full["planned_universal_verification_mode"], "full")
        self.assertTrue(
            all(row["change_status"] == "SNAPSHOT" for row in full["paths"])
        )
        self.assertEqual(
            self.capture("push")["inventory"]["coverage_scope"],
            "push_exact_predecessor_diff",
        )
        self.assertEqual(
            self.capture("push", "0" * 40)["inventory"]["coverage_scope"],
            "full_tracked_snapshot",
        )

    def test_docs_only_admission_marks_expensive_lanes_not_applicable(self):
        base = self.head
        (self.root / "docs/new.md").write_text("# Updated document\n")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "docs only")
        self.head = git(self.root, "rev-parse", "HEAD")
        report = self.capture("pull_request", base)
        self.assertFalse(report["inventory"]["governed_required"])
        self.assertEqual(
            report["inventory"]["verification_plan"], "targeted_documentation"
        )
        self.assertEqual(
            report["inventory"]["planned_universal_verification_mode"], "not_applicable"
        )
        outcomes = {key: "unavailable" for key in receipt.STEP_NAMES}
        outcomes["offline_harness_contract"] = "success"
        missing_docs = receipt.finalize(
            self.root, report, self.head, outcomes, "success", "admission"
        )
        self.assertEqual(missing_docs["status"], "admission_contract_not_passed")
        outcomes["documentation_source_check"] = "success"
        completed = receipt.finalize(
            self.root, report, self.head, outcomes, "success", "admission"
        )
        self.assertEqual(
            completed["status"], "targeted_contract_passed_governed_not_applicable"
        )
        self.assertEqual(
            completed["test_outcomes"]["universal_verification"], "not_applicable"
        )
        self.assertFalse(completed["production_ready"])
        with self.assertRaises(ValueError):
            receipt.finalize(
                self.root,
                report,
                self.head,
                {key: "success" for key in receipt.STEP_NAMES},
                "success",
            )

    def test_governed_admission_never_marks_pending_as_pass(self):
        report = self.capture()
        self.assertTrue(report["inventory"]["governed_required"])
        outcomes = {key: "unavailable" for key in receipt.STEP_NAMES}
        outcomes["offline_harness_contract"] = "success"
        completed = receipt.finalize(
            self.root, report, self.head, outcomes, "success", "admission"
        )
        self.assertEqual(
            completed["status"], "admission_contract_passed_governed_pending"
        )
        self.assertEqual(
            completed["test_outcomes"]["universal_verification"], "pending"
        )
        self.assertEqual(
            completed["inventory"]["source_coverage_sha256"],
            report["inventory"]["source_coverage_sha256"],
        )

    def test_missing_or_wrong_head_base_and_dirty_worktree_fail_closed(self):
        with self.assertRaises(ValueError):
            self.capture("pull_request", "")
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            receipt.capture(self.root, self.base, "pull_request", self.base)
        (self.root / "tools/check.py").write_text("dirty")
        with self.assertRaises(ValueError):
            self.capture()

    def test_finalize_does_not_promote_skipped_or_failed_observations(self):
        seed = self.capture()
        outcomes = {name: "success" for name in receipt.STEP_NAMES}
        good = receipt.finalize(self.root, seed, self.head, outcomes, "success")
        self.assertEqual(good["status"], "scoped_named_steps_passed")
        self.assertFalse(good["native_repository_parity_verified"])
        self.assertFalse(good["production_ready"])
        outcomes["offline_harness_contract"] = "skipped"
        bad = receipt.finalize(self.root, seed, self.head, outcomes, "success")
        self.assertEqual(bad["status"], "scoped_named_steps_not_all_passed")
        outcomes["offline_harness_contract"] = "success"
        self.assertEqual(
            receipt.finalize(self.root, seed, self.head, outcomes, "failure")["status"],
            "scoped_named_steps_not_all_passed",
        )

    def test_tampered_inventory_and_unknown_outcome_rejected(self):
        report = self.capture()
        report["inventory"]["source_commit"] = self.base
        outcomes = {name: "success" for name in receipt.STEP_NAMES}
        with self.assertRaises(ValueError):
            receipt.finalize(self.root, report, self.head, outcomes, "success")
        report = self.capture()
        outcomes["actions_health"] = "probably_pass"
        with self.assertRaises(ValueError):
            receipt.finalize(self.root, report, self.head, outcomes, "success")

    def test_tool_availability_is_not_execution(self):
        with patch.object(
            receipt.shutil,
            "which",
            side_effect=lambda name: "/local/bin/python" if name == "python3" else None,
        ):
            rows = receipt.tool_status()
        self.assertEqual(
            next(row["state"] for row in rows if row["tool"] == "python3"),
            "present_on_path",
        )
        self.assertEqual(
            next(row["state"] for row in rows if row["tool"] == "swift"), "unavailable"
        )
        self.assertTrue(all(not row["execution_verified"] for row in rows))

    def test_blocked_capture_writes_machine_readable_failure(self):
        output = self.root / "local-receipt.json"
        code = receipt.main(
            [
                "--repo-root",
                str(self.root),
                "--output",
                str(output),
                "capture",
                "--expected-head",
                self.head,
                "--event",
                "pull_request",
            ]
        )
        self.assertEqual(code, 2)
        result = json.loads(output.read_text())
        self.assertEqual(result["inventory_status"], "incomplete")
        self.assertFalse(result["production_ready"])

    def test_existing_matrix_wiring_keeps_all_incoming_paths_and_full_schedule(self):
        text = WORKFLOW.read_text()
        trigger = text.split("permissions:", 1)[0]
        self.assertNotIn("paths:", trigger)
        self.assertIn("pull_request:", trigger)
        self.assertIn("branches: [main]", trigger)
        self.assertIn("schedule:", trigger)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("id: incoming-inventory", text)
        self.assertIn("id: offline-harness-contract", text)
        self.assertIn("npx tsx tools/run_universal_verification.ts --full", text)
        self.assertIn("steps.incoming-inventory.outcome == 'success'", text)
        self.assertIn("steps.governed-incoming-inventory.outcome == 'success'", text)
        self.assertIn(
            "needs.detect-training-college-changes.outputs.governed == 'true'", text
        )
        self.assertIn("--expected-coverage-sha256", text)
        self.assertIn("--stage admission", text)
        self.assertIn("id: incoming-documentation-check", text)
        self.assertIn(
            "python3 tools/refresh_markdown_requirements_audit.py --check", text
        )
        self.assertIn("tmp/dreamco-verification/incoming-test-coverage.json", text)
        self.assertIn("if: always()", text)
        self.assertIn("contents: read", text)
        self.assertNotIn("contents: write", text)


if __name__ == "__main__":
    unittest.main()
