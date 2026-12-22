import unittest

from scripts.dreamco_recovery_metrics import check_state


class FakeGitHub:
    def __init__(self, payload):
        self.payload = payload

    def get(self, path):
        return self.payload


class RecoveryCheckStateTests(unittest.TestCase):
    def test_missing_checks_are_not_passed(self):
        state, counts = check_state(FakeGitHub({"check_runs": []}), "owner/repo", "abc")
        self.assertEqual(state, "no_check_runs")
        self.assertEqual(counts, {})

    def test_pending_checks_remain_pending(self):
        state, _ = check_state(
            FakeGitHub({"check_runs": [{"status": "in_progress", "conclusion": None}]}),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_pending")

    def test_failed_check_is_failure(self):
        state, _ = check_state(
            FakeGitHub({"check_runs": [{"status": "completed", "conclusion": "failure"}]}),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_neutral_is_not_a_pass(self):
        state, _ = check_state(
            FakeGitHub({"check_runs": [{"status": "completed", "conclusion": "neutral"}]}),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_skipped_is_not_a_pass(self):
        state, _ = check_state(
            FakeGitHub({"check_runs": [{"status": "completed", "conclusion": "skipped"}]}),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_success_still_requires_review(self):
        state, _ = check_state(
            FakeGitHub({"check_runs": [{"status": "completed", "conclusion": "success"}]}),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_completed_successfully_review_required")


if __name__ == "__main__":
    unittest.main()
