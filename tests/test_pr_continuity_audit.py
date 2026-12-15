import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.pr_continuity_audit import classify_preservation, git_diff_changed_files, pull_request_changed_files


class TestPRContinuityAudit(unittest.TestCase):
    def test_merged_pr_requires_merge_commit_in_main_history(self):
        self.assertEqual(classify_preservation("closed", True, True, False, False, True), "MERGED_COMMIT_REACHABLE_IN_MAIN")
        self.assertEqual(classify_preservation("closed", True, True, False, False, False), "MERGED_COMMIT_NOT_IN_MAIN")

    def test_closed_unmerged_pr_work_is_not_silently_lost(self):
        self.assertEqual(classify_preservation("closed", False, True, True, False, False), "CLOSED_BRANCH_RETAINED_NOT_MERGED")
        self.assertEqual(classify_preservation("closed", False, True, False, False, False), "CLOSED_UNMERGED_WORK_NOT_FOUND")
        self.assertEqual(classify_preservation("closed", False, True, False, True, False), "CLOSED_HEAD_REACHABLE_IN_MAIN")

    def test_open_fork_pr_is_not_mislabeled_as_missing(self):
        self.assertEqual(classify_preservation("open", False, False, False, False, False), "OPEN_WORK_RETAINED")

    def test_git_diff_fallback_returns_complete_changed_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "ci@example.invalid"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "CI Test"], cwd=root, check=True)
            (root / "tracked.txt").write_text("before\n", encoding="utf-8")
            subprocess.run(["git", "add", "tracked.txt"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
            base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
            (root / "tracked.txt").write_text("after\n", encoding="utf-8")
            (root / "new.txt").write_text("new\n", encoding="utf-8")
            subprocess.run(["git", "add", "tracked.txt", "new.txt"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "head"], cwd=root, check=True)
            head_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
            self.assertEqual(git_diff_changed_files(base_sha, head_sha, root), ["new.txt", "tracked.txt"])

    def test_pull_request_file_scan_falls_back_after_github_api_422(self):
        with (
            patch("tools.pr_continuity_audit.gh_pages", side_effect=RuntimeError("HTTP 422 diff unavailable")),
            patch("tools.pr_continuity_audit.git_fetch_pr_commits") as fetch,
            patch("tools.pr_continuity_audit.git_diff_changed_files", return_value=["src/a.py", "tests/test_a.py"]),
        ):
            files, coverage, method, error = pull_request_changed_files(
                "DreamCo-Technologies/Dreamcobots", 123, "a" * 40, "b" * 40
            )
        fetch.assert_called_once_with(123, "a" * 40, "b" * 40)
        self.assertEqual([row["filename"] for row in files], ["src/a.py", "tests/test_a.py"])
        self.assertTrue(coverage["complete"])
        self.assertEqual(method, "git_diff_fallback")
        self.assertIn("HTTP 422", error)

    def test_failed_api_and_git_fallback_remain_explicitly_incomplete(self):
        with (
            patch("tools.pr_continuity_audit.gh_pages", side_effect=RuntimeError("HTTP 422")),
            patch("tools.pr_continuity_audit.git_fetch_pr_commits", side_effect=RuntimeError("ref unavailable")),
        ):
            files, coverage, method, error = pull_request_changed_files(
                "DreamCo-Technologies/Dreamcobots", 123, "a" * 40, "b" * 40
            )
        self.assertEqual(files, [])
        self.assertFalse(coverage["complete"])
        self.assertEqual(method, "unavailable")
        self.assertIn("ref unavailable", error)

    def test_open_same_repository_pr_requires_its_branch_to_exist(self):
        self.assertEqual(classify_preservation("open", False, True, True, False, False), "OPEN_WORK_RETAINED")
        self.assertEqual(classify_preservation("open", False, True, False, False, False), "OPEN_HEAD_BRANCH_MISSING")


if __name__ == "__main__":
    unittest.main()
