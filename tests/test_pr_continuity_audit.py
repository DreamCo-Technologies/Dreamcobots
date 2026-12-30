import unittest
from pathlib import Path
from unittest.mock import patch

from tools.pr_continuity_audit import changed_files_for_pr, classify_preservation


class TestPRContinuityAudit(unittest.TestCase):
    def test_daily_workflow_preserves_incomplete_pr_inventory_artifact(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github/workflows/branch-health-daily.yml"
        ).read_text(encoding="utf-8")
        upload = workflow.split("- name: Upload branch health report", 1)[1]
        self.assertIn("if: always()", upload)
        self.assertIn("reports/pr-work-preservation-audit.json", upload)
        self.assertNotIn("continue-on-error: true", workflow)

    def test_merged_pr_requires_merge_commit_in_main_history(self):
        self.assertEqual(
            classify_preservation("closed", True, True, False, False, True),
            "MERGED_COMMIT_REACHABLE_IN_MAIN",
        )
        self.assertEqual(
            classify_preservation("closed", True, True, False, False, False),
            "MERGED_COMMIT_NOT_IN_MAIN",
        )

    def test_closed_unmerged_pr_work_is_not_silently_lost(self):
        self.assertEqual(
            classify_preservation("closed", False, True, True, False, False),
            "CLOSED_BRANCH_RETAINED_NOT_MERGED",
        )
        self.assertEqual(
            classify_preservation("closed", False, True, False, False, False),
            "CLOSED_UNMERGED_WORK_NOT_FOUND",
        )
        self.assertEqual(
            classify_preservation("closed", False, True, False, True, False),
            "CLOSED_HEAD_REACHABLE_IN_MAIN",
        )

    def test_open_fork_pr_is_not_mislabeled_as_missing(self):
        self.assertEqual(
            classify_preservation("open", False, False, False, False, False),
            "OPEN_WORK_RETAINED",
        )

    def test_open_same_repository_pr_requires_its_branch_to_exist(self):
        self.assertEqual(
            classify_preservation("open", False, True, True, False, False),
            "OPEN_WORK_RETAINED",
        )
        self.assertEqual(
            classify_preservation("open", False, True, False, False, False),
            "OPEN_HEAD_BRANCH_MISSING",
        )

    @patch("tools.pr_continuity_audit.gh_pages")
    @patch("tools.pr_continuity_audit.git_changed_files")
    def test_same_repository_pr_uses_exact_local_diff_before_api(self, local_diff, api):
        local_diff.return_value = ["src/example.py"]
        pr = {
            "number": 42,
            "head": {
                "sha": "b" * 40,
                "repo": {"full_name": "DreamCo-Technologies/Dreamcobots"},
            },
            "base": {"sha": "a" * 40},
        }
        files, coverage = changed_files_for_pr("DreamCo-Technologies/Dreamcobots", pr)
        self.assertEqual(files, ["src/example.py"])
        self.assertTrue(coverage["complete"])
        self.assertEqual(coverage["source"], "local_git_diff")
        api.assert_not_called()

    @patch("tools.pr_continuity_audit.gh_pages")
    @patch("tools.pr_continuity_audit.git_changed_files")
    def test_fork_pr_uses_github_file_api(self, local_diff, api):
        local_diff.assert_not_called()
        api.return_value = (
            [{"filename": "fork/change.py"}],
            {
                "pages_read": 1,
                "items_returned": 1,
                "complete": True,
            },
        )
        pr = {
            "number": 43,
            "head": {"sha": "b" * 40, "repo": {"full_name": "contributor/Dreamcobots"}},
            "base": {"sha": "a" * 40},
        }
        files, coverage = changed_files_for_pr("DreamCo-Technologies/Dreamcobots", pr)
        self.assertEqual(files, ["fork/change.py"])
        self.assertTrue(coverage["complete"])
        self.assertEqual(coverage["source"], "github_api")

    @patch(
        "tools.pr_continuity_audit.gh_pages",
        side_effect=RuntimeError("GitHub API request failed: HTTP 422"),
    )
    @patch("tools.pr_continuity_audit.git_changed_files", return_value=None)
    def test_unavailable_diff_is_recorded_incomplete_without_aborting_audit(
        self, local_diff, api
    ):
        pr = {
            "number": 44,
            "head": {
                "sha": "b" * 40,
                "repo": {"full_name": "DreamCo-Technologies/Dreamcobots"},
            },
            "base": {"sha": "a" * 40},
        }
        files, coverage = changed_files_for_pr("DreamCo-Technologies/Dreamcobots", pr)
        self.assertEqual(files, [])
        self.assertFalse(coverage["complete"])
        self.assertEqual(coverage["source"], "github_api_unavailable")
        self.assertEqual(coverage["error_code"], "github_diff_422")
        api.assert_called_once()


if __name__ == "__main__":
    unittest.main()
