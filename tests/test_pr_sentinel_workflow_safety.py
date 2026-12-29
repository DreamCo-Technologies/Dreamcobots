import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PRSentinelWorkflowSafetyTests(unittest.TestCase):
    def test_pr_policy_job_is_read_only_and_does_not_persist_checkout_credentials(self):
        workflow = (ROOT / ".github/workflows/dreamco-pr-sentinel.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("pull-requests: read", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("issues: read", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertNotIn("pull_request_target:", workflow)

    def test_comment_publisher_is_separate_and_checks_same_repository_origin(self):
        workflow = (
            ROOT / ".github/workflows/dreamco-pr-sentinel-comment.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("workflow_run:", workflow)
        self.assertIn("head_repository.full_name == github.repository", workflow)
        self.assertIn("pull-requests: write", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("dreamco-pr-sentinel-report", workflow)

    def test_cancelled_upstream_does_not_publish_incomplete_review(self):
        workflow = (
            ROOT / ".github/workflows/dreamco-pr-sentinel-comment.yml"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "Upstream review was cancelled; no completed review report is published.",
            workflow,
        )
        for step in (
            "Download report from completed Sentinel run",
            "Upsert one PR review comment",
        ):
            block = workflow.split(f"- name: {step}\n", 1)[1]
            self.assertTrue(
                block.lstrip().startswith(
                    "if: github.event.workflow_run.conclusion != 'cancelled'"
                )
            )
        self.assertNotIn("continue-on-error: true", workflow)

    def test_no_workflow_repairs_branches_automatically(self):
        for workflow in (ROOT / ".github/workflows").glob("*.yml"):
            text = workflow.read_text(encoding="utf-8")
            if "repo_auto_healer.py" in text:
                self.assertEqual(workflow.name, "dreamco-pr-branch-healer.yml")
                self.assertNotIn("workflow_run:", text)
                self.assertNotIn("schedule:", text)

    def test_healer_is_manual_non_main_and_never_executes_project_tests_with_write_token(
        self,
    ):
        workflow = (ROOT / ".github/workflows/dreamco-pr-branch-healer.yml").read_text(
            encoding="utf-8"
        )
        script = (ROOT / "scripts/repo_auto_healer.py").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("contents: write", workflow)
        self.assertIn("inputs.branch", workflow)
        self.assertIn("Push only the selected PR branch", workflow)
        self.assertIn("main_push", script)
        self.assertIn("DEFERRED_TO_PULL_REQUEST_CI", script)
        self.assertNotIn("pytest", script)
        self.assertNotIn("git push origin main", workflow + script)


if __name__ == "__main__":
    unittest.main()
