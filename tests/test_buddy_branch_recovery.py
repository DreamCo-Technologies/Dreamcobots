from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.buddy_branch_recovery import (
    GitCommandError,
    build_report,
    classify_branch,
    find_merge_base,
    inspect_branch,
    list_remote_branches,
    render_markdown,
    write_report,
)


class BranchRecoveryTests(unittest.TestCase):
    def test_large_inventory_uses_blobless_git_fetch(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (
            root / ".github" / "workflows" / "buddy-branch-recovery-inventory.yml"
        ).read_text(encoding="utf-8")
        source = (root / "tools" / "buddy_branch_recovery.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("filter: blob:none", workflow)
        self.assertRegex(source, r'git\(\s*"fetch",\s*"--filter=blob:none"')

    def test_workflows_keep_stored_history_and_can_rebase(self):
        workflows = Path(__file__).resolve().parents[1] / ".github" / "workflows"
        inventory = (workflows / "buddy-branch-recovery-inventory.yml").read_text(
            encoding="utf-8"
        )
        restore = inventory.index("git show FETCH_HEAD:ledger/history.jsonl")
        build = inventory.index("python tools/buddy_branch_recovery_ledger.py")
        self.assertLess(restore, build)
        recovery = (workflows / "buddy-isolated-branch-recovery.yml").read_text(
            encoding="utf-8"
        )
        identity = recovery.index("git config user.email")
        rebase = recovery.index("python tools/buddy_branch_recovery_executor.py")
        self.assertLess(identity, rebase)

    def test_branch_states_distinguish_old_refs_from_unique_work(self):
        self.assertEqual(classify_branch(0, 0), ("UP_TO_DATE", "NO_ACTION"))
        self.assertEqual(
            classify_branch(0, 5001),
            (
                "ALREADY_INTEGRATED_OLD_REF",
                "VERIFY_PR_AND_CONTENT_THEN_ARCHIVE_CANDIDATE",
            ),
        )
        self.assertEqual(
            classify_branch(12, 0),
            ("AHEAD_OF_MAIN", "CHECK_LINKED_PR_AND_EXACT_HEAD_TESTS"),
        )
        self.assertEqual(
            classify_branch(12, 5001),
            ("DIVERGED_WITH_UNIQUE_WORK", "ISOLATED_REBASE_OR_CHERRY_PICK_REVIEW"),
        )

    def test_unrelated_and_incomplete_histories_fail_closed(self):
        self.assertEqual(
            classify_branch(None, None, False),
            ("UNRELATED_HISTORY", "MANUAL_HISTORY_REVIEW"),
        )
        self.assertEqual(
            classify_branch(None, 4), ("INSPECTION_INCOMPLETE", "RETRY_INVENTORY")
        )

    def test_merge_base_distinguishes_no_common_ancestor_from_git_error(self):
        no_base = subprocess.CompletedProcess(
            ["git", "merge-base"], 1, stdout="", stderr=""
        )
        with patch("tools.buddy_branch_recovery.subprocess.run", return_value=no_base):
            self.assertIsNone(find_merge_base("a" * 40, "b" * 40))

        failure = subprocess.CompletedProcess(
            ["git", "merge-base"], 128, stdout="", stderr="fatal: missing object"
        )
        with (
            patch("tools.buddy_branch_recovery.subprocess.run", return_value=failure),
            self.assertRaisesRegex(GitCommandError, "missing object"),
        ):
            find_merge_base("a" * 40, "b" * 40)

    def test_branch_inspection_does_not_mislabel_git_errors_as_unrelated_history(self):
        with patch(
            "tools.buddy_branch_recovery.find_merge_base",
            side_effect=GitCommandError("object database unavailable"),
        ):
            row = inspect_branch("feature/broken", "a" * 40, "b" * 40)
        self.assertEqual(row["status"], "INSPECTION_INCOMPLETE")
        self.assertEqual(row["recommended_action"], "RETRY_INVENTORY")

    def test_remote_branch_inventory_rejects_missing_exact_sha(self):
        with (
            patch(
                "tools.buddy_branch_recovery.git",
                return_value="origin/feature/broken\tshort",
            ),
            self.assertRaisesRegex(GitCommandError, "exact commit SHA"),
        ):
            list_remote_branches()

    def test_remote_branch_inventory_skips_its_own_ledger_branch(self):
        sha = "a" * 40
        rows = "\n".join(
            [
                f"origin/HEAD\t{sha}",
                f"origin/buddy-branch-recovery-ledger\t{sha}",
                f"origin/feature/keep\t{sha}",
            ]
        )
        with patch("tools.buddy_branch_recovery.git", return_value=rows):
            self.assertEqual(list_remote_branches(), [("feature/keep", sha)])

    def test_ledger_branches_are_not_under_the_existing_buddy_branch(self):
        # The repository has a branch named exactly `buddy`, so git refuses any
        # `buddy/...` branch ("directory file conflict"). Ledgers use flat names.
        workflows = Path(__file__).resolve().parents[1] / ".github" / "workflows"
        for wf in sorted(workflows.glob("*.y*ml")):
            text = wf.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"refs/heads/buddy/", wf.name)
            self.assertNotRegex(text, r"HEAD:buddy/", wf.name)
        inventory = (workflows / "buddy-branch-recovery-inventory.yml").read_text(
            encoding="utf-8"
        )
        readiness = (workflows / "production-readiness-registry.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("HEAD:refs/heads/buddy-branch-recovery-ledger", inventory)
        self.assertIn("HEAD:refs/heads/buddy-production-readiness-ledger", readiness)

    def test_report_binds_exact_shas_and_prohibits_mutations(self):
        rows = [
            {
                "branch": "old",
                "head_sha": "a" * 40,
                "main_sha": "b" * 40,
                "ahead_by": 0,
                "behind_by": 5001,
                "status": "ALREADY_INTEGRATED_OLD_REF",
                "recommended_action": "VERIFY_PR_AND_CONTENT_THEN_ARCHIVE_CANDIDATE",
            },
            {
                "branch": "feature",
                "head_sha": "c" * 40,
                "main_sha": "b" * 40,
                "ahead_by": 7,
                "behind_by": 900,
                "status": "DIVERGED_WITH_UNIQUE_WORK",
                "recommended_action": "ISOLATED_REBASE_OR_CHERRY_PICK_REVIEW",
            },
        ]
        report = build_report(
            "DreamCo-Technologies/Dreamcobots",
            "main",
            "b" * 40,
            rows,
            "2026-12-21T00:00:00Z",
        )
        self.assertEqual(report["branch_count"], 2)
        self.assertEqual(report["status_counts"]["DIVERGED_WITH_UNIQUE_WORK"], 1)
        self.assertFalse(report["mutation_policy"]["branches_deleted"])
        self.assertFalse(report["mutation_policy"]["merges_performed"])
        self.assertEqual(report["branches"][1]["head_sha"], "c" * 40)
        self.assertIn("exact main SHA", report["truth_boundary"])
        self.assertIn("DIVERGED_WITH_UNIQUE_WORK", render_markdown(report))

    def test_report_marks_incomplete_git_inspection_as_incomplete_inventory(self):
        rows = [
            {
                "branch": "feature/unavailable",
                "head_sha": "a" * 40,
                "main_sha": "b" * 40,
                "ahead_by": None,
                "behind_by": None,
                "status": "INSPECTION_INCOMPLETE",
                "recommended_action": "RETRY_INVENTORY",
            }
        ]
        report = build_report(
            "DreamCo-Technologies/Dreamcobots", "main", "b" * 40, rows
        )
        self.assertFalse(report["inventory_complete"])

    def test_report_writer_persists_json_and_markdown_without_ref_changes(self):
        report = build_report("DreamCo-Technologies/Dreamcobots", "main", "b" * 40, [])
        with tempfile.TemporaryDirectory() as directory:
            json_path, markdown_path = write_report(report, Path(directory))
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertFalse(data["mutation_policy"]["branches_updated"])
            self.assertIn(
                "Branch Recovery Inventory", markdown_path.read_text(encoding="utf-8")
            )

    def test_ahead_only_branches_remain_in_the_recovery_queue(self):
        rows = [
            {
                "branch": "ahead-only",
                "head_sha": "a" * 40,
                "main_sha": "b" * 40,
                "ahead_by": 3,
                "behind_by": 0,
                "status": "AHEAD_OF_MAIN",
                "recommended_action": "CHECK_LINKED_PR_AND_EXACT_HEAD_TESTS",
            }
        ]
        report = build_report(
            "DreamCo-Technologies/Dreamcobots", "main", "b" * 40, rows
        )
        self.assertEqual(report["recovery_queue_count"], 1)
        self.assertEqual(report["recovery_queue"][0]["branch"], "ahead-only")

    def test_open_pr_mapping_prioritizes_active_recovery_work(self):
        rows = [
            {
                "branch": "small-change",
                "head_sha": "a" * 40,
                "main_sha": "b" * 40,
                "ahead_by": 1,
                "behind_by": 5000,
                "status": "DIVERGED_WITH_UNIQUE_WORK",
                "recommended_action": "ISOLATED_REBASE_OR_CHERRY_PICK_REVIEW",
            },
            {
                "branch": "active-pr",
                "head_sha": "c" * 40,
                "main_sha": "b" * 40,
                "ahead_by": 12,
                "behind_by": 9000,
                "status": "DIVERGED_WITH_UNIQUE_WORK",
                "recommended_action": "ISOLATED_REBASE_OR_CHERRY_PICK_REVIEW",
            },
        ]
        prs = [
            {
                "number": 4321,
                "title": "Active recovery",
                "headRefName": "active-pr",
                "headRefOid": "c" * 40,
                "baseRefName": "main",
                "baseRefOid": "d" * 40,
                "isDraft": False,
                "url": "https://github.com/DreamCo-Technologies/Dreamcobots/pull/4321",
            }
        ]
        report = build_report(
            "DreamCo-Technologies/Dreamcobots",
            "main",
            "b" * 40,
            rows,
            open_prs=prs,
        )
        self.assertEqual(report["open_pr_count"], 1)
        self.assertEqual(report["branches_with_open_pr"], 1)
        self.assertEqual(report["recovery_queue"][0]["branch"], "active-pr")
        self.assertEqual(report["recovery_queue"][0]["open_prs"][0]["number"], 4321)
        self.assertEqual(
            report["recovery_queue"][0]["open_prs"][0]["head_sha"], "c" * 40
        )
        self.assertEqual(
            report["recovery_queue"][0]["open_prs"][0]["base_sha"], "d" * 40
        )


if __name__ == "__main__":
    unittest.main()
