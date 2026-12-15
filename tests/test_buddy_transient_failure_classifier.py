import unittest
from pathlib import Path

from tools.buddy_transient_failure_classifier import classify_log, is_safe_rerun_target


class TestBuddyTransientFailureClassifier(unittest.TestCase):
    def test_known_network_failures_are_transient(self):
        result = classify_log("Connection reset by peer; ETIMEDOUT from package mirror")
        self.assertEqual(result["classification"], "TRANSIENT_INFRASTRUCTURE")
        self.assertEqual(result["matched_signals"], ["connection_reset", "network_timeout"])
        self.assertFalse(result["raw_log_included"])

    def test_gateway_and_runner_failures_are_transient(self):
        result = classify_log("503 Service Unavailable; hosted runner lost communication")
        self.assertEqual(result["classification"], "TRANSIENT_INFRASTRUCTURE")
        self.assertEqual(result["matched_signals"], ["gateway_503", "runner_communication"])

    def test_code_and_assertion_failures_are_not_retried(self):
        result = classify_log("AssertionError: expected 3, got 2; TypeError in application code")
        self.assertEqual(result["classification"], "NON_TRANSIENT_OR_UNKNOWN")
        self.assertEqual(result["matched_signals"], [])

    def test_empty_logs_do_not_trigger_a_retry(self):
        self.assertEqual(classify_log("")["classification"], "NON_TRANSIENT_OR_UNKNOWN")

    def test_only_allowlisted_read_only_ci_workflows_can_be_retried(self):
        self.assertTrue(is_safe_rerun_target("Repository Test Matrix", "pull_request"))
        self.assertTrue(is_safe_rerun_target("CodeQL Security Scan", "push"))
        self.assertTrue(is_safe_rerun_target("Buddy Hourly Fleet Reconciliation", "schedule"))
        self.assertTrue(is_safe_rerun_target("Daily branch health inventory", "schedule"))
        self.assertFalse(is_safe_rerun_target("Production Deployment", "push"))
        self.assertFalse(is_safe_rerun_target("Repository Test Matrix", "issue_comment"))


    def test_retry_workflow_has_explicit_noop_and_manual_inspection_paths(self):
        workflow = Path(".github/workflows/buddy-bounded-transient-actions-retry.yml").read_text(encoding="utf-8")
        self.assertIn("skip-retry-with-explicit-reason:", workflow)
        self.assertIn("manual-run-inspection:", workflow)
        self.assertIn("run_attempt == 1", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("types: [completed]", workflow)


if __name__ == "__main__":
    unittest.main()
