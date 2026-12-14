import unittest

from tools.pr_continuity_audit import classify_preservation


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

    def test_open_same_repository_pr_requires_its_branch_to_exist(self):
        self.assertEqual(classify_preservation("open", False, True, True, False, False), "OPEN_WORK_RETAINED")
        self.assertEqual(classify_preservation("open", False, True, False, False, False), "OPEN_HEAD_BRANCH_MISSING")


if __name__ == "__main__":
    unittest.main()
