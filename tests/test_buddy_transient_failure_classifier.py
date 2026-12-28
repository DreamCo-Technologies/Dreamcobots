import unittest
from pathlib import Path

from tools.buddy_transient_failure_classifier import SAFE_RERUN_WORKFLOWS, classify_log, is_safe_rerun_target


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


    def test_retry_workflow_triggers_match_the_safe_rerun_allowlist(self):
        workflow = Path(".github/workflows/buddy-bounded-transient-actions-retry.yml").read_text(encoding="utf-8")
        trigger_block = workflow.split("  workflow_run:\n", 1)[1].split("  workflow_dispatch:", 1)[0]
        actual = {
            line.strip()[3:-1]
            for line in trigger_block.splitlines()
            if line.strip().startswith('- "') and line.strip().endswith('"')
        }
        self.assertEqual(actual, SAFE_RERUN_WORKFLOWS)
        self.assertEqual(len(actual), len(SAFE_RERUN_WORKFLOWS))
        self.assertIn("branches: [main]", trigger_block)
        self.assertIn("no-retry-needed:", workflow)
        self.assertIn("workflow_run.conclusion != 'failure'", workflow)
        self.assertIn("No retry is eligible", workflow)
        self.assertNotIn("skip-retry-with-explicit-reason:", workflow)
        self.assertIn("github.event.workflow_run.conclusion == 'failure'", workflow)
        classifier = Path("tools/buddy_transient_failure_classifier.py").read_text(encoding="utf-8")
        self.assertIn("NO_RETRY_ROOT_CAUSE_TRIAGE_REQUIRED", classifier)
        self.assertIn("manual-run-inspection:", workflow)
        self.assertIn("run_attempt == 1", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn('".github/workflows/buddy-bounded-transient-actions-retry.yml"', workflow)
        self.assertIn("github.event.pull_request.head.sha", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("paths:", workflow)


if __name__ == "__main__":
    unittest.main()
