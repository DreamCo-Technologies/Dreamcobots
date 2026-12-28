import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-ci-safe-repair.yml"
INTAKE_WORKFLOW = ROOT / ".github/workflows/buddy-complaint-intake.yml"


class BuddyComplaintRepairWorkflowTests(unittest.TestCase):
    def test_complaint_repair_dispatch_requires_approval_and_labels(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", source)
        self.assertIn("inputs.complaint_issue_number", source)
        self.assertRegex(source, r"(?m)^  issues:\s*read\s*$")
        self.assertNotIn("\n  issues: write", source)
        triggers = source.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertNotIn("\n  issues:", triggers)
        self.assertNotIn("\n  issue_comment:", triggers)
        self.assertNotIn("\n  pull_request_target:", triggers)
        self.assertIn("environment:", source)
        self.assertRegex(
            source,
            r"(?s)environment:\s+name:\s+\$\{\{.*'buddy-complaint-repair-approval'.*\}\}",
        )
        self.assertIn("inputs.complaint_issue_number != ''", source)
        self.assertIn("|| 'buddy-ci-safe-repair'", source)
        self.assertIn("vars.BUDDY_COMPLAINT_REPAIR_ENABLED == 'true'", source)
        self.assertIn("buddy-safe-repair-approved", source)
        self.assertIn("buddy-repair:generated-index", source)

    def test_repair_workflow_uses_only_the_existing_safe_repair_and_review_branch(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("python -m tools.buddy_safe_repair", source)
        self.assertIn("tests.test_buddy_safe_repair", source)
        self.assertIn("git switch -c", source)
        self.assertRegex(
            source,
            r'git -c core\.hooksPath=/dev/null -c http\.extraheader=.* push "https://github\.com/\$GITHUB_REPOSITORY\.git"',
        )
        self.assertIn(' "HEAD:refs/heads/$REPAIR_BRANCH"', source)
        self.assertNotIn("HEAD:refs/heads/main", source)
        self.assertNotIn("push --force", source)
        self.assertIn("persist-credentials: false", source)
        self.assertNotIn("gh pr merge", source)
        self.assertNotIn("gh issue close", source)
        self.assertNotIn("pull_request:", source)
        self.assertNotIn("openai", source.lower())
        self.assertNotIn("ANTHROPIC_API_KEY", source)

    def test_portfolio_repair_tests_run_under_pytest(self):
        api_workflow = ROOT / ".github/workflows/buddy-complaint-api-tests.yml"
        api_source = api_workflow.read_text(encoding="utf-8")
        self.assertIn(
            "python -m pytest -q tests/test_buddy_portfolio_repair_intake.py",
            api_source,
        )
        self.assertNotIn("tests.test_buddy_portfolio_repair_intake", api_source)

    def test_issue_intake_is_read_only_and_never_runs_issue_text(self):
        source = INTAKE_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("contents: read", source)
        self.assertIn("issues: read", source)
        self.assertNotIn("contents: write", source)
        self.assertNotIn("pull-requests: write", source)
        self.assertNotIn("gh issue close", source)
        self.assertIn("GITHUB_EVENT_NAME", source)
        self.assertIn("triggering_comment", source)
        self.assertIn("tools.greenkeeper_orchestrator", source)
        self.assertIn("tools.greenkeeper_root_cause", source)
        self.assertIn("tools.buddy_failure_learning import recommend", source)
        self.assertIn("training_eligible", source)


if __name__ == "__main__":
    unittest.main()
