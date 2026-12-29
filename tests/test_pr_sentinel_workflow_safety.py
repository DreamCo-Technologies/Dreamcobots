from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PRSentinelWorkflowSafetyTests(unittest.TestCase):
    def test_pr_policy_job_is_read_only_and_does_not_persist_checkout_credentials(self):
        workflow = (ROOT / ".github/workflows/dreamco-pr-sentinel.yml").read_text(encoding="utf-8")
        self.assertIn("pull-requests: read", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("issues: read", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertNotIn("pull_request_target:", workflow)

    def test_comment_publisher_is_separate_and_checks_same_repository_origin(self):
        workflow = (ROOT / ".github/workflows/dreamco-pr-sentinel-comment.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_run:", workflow)
        self.assertIn("head_repository.full_name == github.repository", workflow)
        self.assertIn("pull-requests: write", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("dreamco-pr-sentinel-report", workflow)

    def test_automatic_failure_healer_is_same_repo_scoped_and_never_pushes_main(self):
        workflow = (ROOT / ".github/workflows/dreamco-auto-heal-failures.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_run:", workflow)
        self.assertIn("conclusion == 'failure'", workflow)
        self.assertIn("event == 'pull_request'", workflow)
        self.assertIn("head_repository.full_name == github.repository", workflow)
        self.assertIn("head_branch != 'main'", workflow)
        self.assertIn("actions: write", workflow)
        self.assertIn("gh pr create", workflow)
        self.assertIn("gh workflow run repository-test-matrix.yml", workflow)
        self.assertIn("gh workflow run fleet-runtime-truth.yml", workflow)
        self.assertNotIn("git push origin main", workflow)
        self.assertIn("head_branch == 'main'", workflow)
        self.assertIn("EXPECTED_SHA", workflow)
        self.assertIn("PR branch advanced since the failed run", workflow)
        self.assertIn("ruff check --fix", workflow)
        self.assertIn("persist-credentials: true", workflow)

    def test_healer_is_manual_non_main_and_never_executes_project_tests_with_write_token(self):
        workflow = (ROOT / ".github/workflows/dreamco-pr-branch-healer.yml").read_text(encoding="utf-8")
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
