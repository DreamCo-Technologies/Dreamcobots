import unittest

from scripts.dreamco_recovery_metrics import check_state


class FakeGitHub:
    def __init__(self, payload):
        self.payload = payload

    def get(self, path):
        if path.endswith("/status"):
            return {
                "state": self.payload.get("combined_state", "pending"),
                "statuses": self.payload.get("statuses", []),
            }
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

    def test_legacy_commit_status_failure_is_not_ignored(self):
        state, _ = check_state(
            FakeGitHub(
                {
                    "check_runs": [{"status": "completed", "conclusion": "success"}],
                    "combined_state": "failure",
                    "statuses": [{"state": "failure"}],
                }
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_legacy_commit_status_success_is_counted(self):
        state, counts = check_state(
            FakeGitHub(
                {
                    "check_runs": [],
                    "combined_state": "success",
                    "statuses": [{"state": "success"}],
                }
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_completed_successfully_review_required")
        self.assertEqual(counts["commit_status:success"], 1)

    def test_success_still_requires_review(self):
        state, _ = check_state(
            FakeGitHub({"check_runs": [{"status": "completed", "conclusion": "success"}]}),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_completed_successfully_review_required")


if __name__ == "__main__":
    unittest.main()
