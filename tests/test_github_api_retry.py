from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock

from scripts.github_api_retry import gh

PR_AUDIT_WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github/workflows/dreamco-pr-review-issue-gate.yml"
)


class GitHubApiRetryTests(unittest.TestCase):
    def test_retries_explicit_rate_limit_then_succeeds(self):
        run = Mock(
            side_effect=[
                subprocess.CompletedProcess(["gh"], 1, "", "API rate limit exceeded"),
                subprocess.CompletedProcess(["gh"], 0, "[]", ""),
            ]
        )
        sleep = Mock()

        self.assertEqual(
            gh(["api", "repos/example/repo/issues"], run=run, sleep=sleep),
            "[]",
        )
        self.assertEqual(run.call_count, 2)
        sleep.assert_called_once_with(2.0)

    def test_retries_secondary_rate_limit_with_bounded_backoff(self):
        run = Mock(
            side_effect=[
                subprocess.CompletedProcess(
                    ["gh"], 1, "", "You have exceeded a secondary rate limit"
                ),
                subprocess.CompletedProcess(["gh"], 1, "", "HTTP 429"),
                subprocess.CompletedProcess(["gh"], 0, "ok", ""),
            ]
        )
        sleep = Mock()

        self.assertEqual(gh(["api", "repos/example/repo"], run=run, sleep=sleep), "ok")
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [2.0, 4.0])

    def test_does_not_retry_permission_errors(self):
        run = Mock(
            return_value=subprocess.CompletedProcess(
                ["gh"], 1, "", "Resource not accessible by integration"
            )
        )
        sleep = Mock()

        with self.assertRaisesRegex(RuntimeError, "Resource not accessible"):
            gh(["api", "repos/example/repo"], run=run, sleep=sleep)

        run.assert_called_once()
        sleep.assert_not_called()

    def test_redacts_token_like_values_from_error_output(self):
        token = "ghp_" + ("A" * 40)
        run = Mock(
            return_value=subprocess.CompletedProcess(
                ["gh"], 1, "", f"request failed with {token}"
            )
        )

        with self.assertRaises(RuntimeError) as raised:
            gh(["api", "repos/example/repo"], run=run, sleep=Mock())

        self.assertNotIn(token, str(raised.exception))
        self.assertIn("[REDACTED]", str(raised.exception))

    def test_pr_audit_workflow_uses_shared_retry_helper(self):
        workflow = PR_AUDIT_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("from scripts.github_api_retry import gh", workflow)
        self.assertIn("--paginate", workflow)
        self.assertNotIn("check=True, capture_output=True", workflow)

    def test_patch_step_receives_every_value_it_checks(self):
        workflow = PR_AUDIT_WORKFLOW.read_text(encoding="utf-8")
        step = workflow.split("- name: Fetch PR patch", 1)[1].split("- name:", 1)[0]
        settings, script = step.split("run: |", 1)
        for name in re.findall(r"\[\[ \"\$([A-Z_]+)\"", script):
            self.assertIn(f"{name}: ${{{{", settings)

    def test_rejects_empty_retry_budget(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            gh(["api", "repos/example/repo"], max_attempts=0)


if __name__ == "__main__":
    unittest.main()
