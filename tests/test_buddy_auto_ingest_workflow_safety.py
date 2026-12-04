from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class AutoIngestWorkflowSafetyTests(unittest.TestCase):
    def setUp(self):
        self.workflow = (
            ROOT / ".github/workflows/dreamco_auto_ingest_and_mastery.yml"
        ).read_text(encoding="utf-8")

    def test_auto_ingest_never_pushes_generated_changes_directly_to_main(self):
        workflow = self.workflow
        self.assertIn("pull-requests: write", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn(
            "Open an evidence update PR (never push generated evidence to main)",
            workflow,
        )
        self.assertIn("gh pr create", workflow)
        self.assertIn('git switch -c "$BRANCH"', workflow)
        self.assertNotIn("git push origin HEAD:", workflow)
        self.assertIn("Router baseline is NOT_CERTIFIED", workflow)
        self.assertIn("neural_weights_updated", workflow)
        self.assertIn("BLOCKED_BRANCH_PUSH_PERMISSION", workflow)
        self.assertIn("BLOCKED_PULL_REQUEST_CREATION_PERMISSION", workflow)
        self.assertIn("pr-creation-status.json", workflow)
        self.assertIn("main_modified", workflow)

    def test_auto_ingest_main_job_is_not_suppressed_by_repository_name_case(self):
        job = self.workflow.split("jobs:", 1)[1].split("steps:", 1)[0]
        self.assertIn("intake-plan-and-verify:", job)
        self.assertIn("runs-on: ubuntu-latest", job)
        self.assertNotIn("if: github.repository", job)

    def test_auto_ingest_pr_trigger_does_not_run_the_writeback_step(self):
        triggers = self.workflow.split("permissions:", 1)[0]
        self.assertNotIn("  pull_request:", triggers)
        step = self.workflow.split(
            "Open an evidence update PR (never push generated evidence to main)",
            1,
        )[1]
        condition = step.splitlines()[1].strip()
        self.assertIn("github.event_name == 'push'", condition)
        self.assertIn("workflow_dispatch", condition)
        self.assertNotIn("pull_request", condition)


if __name__ == "__main__":
    unittest.main()
