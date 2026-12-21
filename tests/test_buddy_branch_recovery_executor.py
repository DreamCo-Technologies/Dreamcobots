from __future__ import annotations

import unittest

from tools.buddy_branch_recovery_executor import (
    classify_recovery,
    recovery_branch_name,
    validate_source_branch,
)


class BuddyBranchRecoveryExecutorTests(unittest.TestCase):
    def test_classifies_recovery_without_discarding_unique_work(self):
        self.assertEqual(classify_recovery(0, 5000), "ALREADY_IN_MAIN")
        self.assertEqual(classify_recovery(0, 0), "UP_TO_DATE")
        self.assertEqual(classify_recovery(1, 0), "AHEAD_OF_MAIN")
        self.assertEqual(classify_recovery(3, 5000), "READY_FOR_REBASE")
        self.assertEqual(
            classify_recovery(101, 5000, max_unique_commits=100),
            "MANUAL_REVIEW_TOO_MANY_COMMITS",
        )
        self.assertEqual(classify_recovery(None, None, False), "UNRELATED_HISTORY")

    def test_validates_source_branch_names(self):
        self.assertEqual(
            validate_source_branch("feature/safe-branch"), "feature/safe-branch"
        )
        for value in ("../main", "feature//bad", "feature/..", "-option", "bad branch"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_source_branch(value)

    def test_recovery_branch_name_is_deterministic_and_safe(self):
        name = recovery_branch_name("feature/my work", "a" * 40)
        self.assertTrue(name.startswith("buddy/recovery/feature-my-work-"))
        self.assertTrue(name.endswith("a" * 10))


if __name__ == "__main__":
    unittest.main()
