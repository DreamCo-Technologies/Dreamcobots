from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
RUN_ALL = ROOT / ".github/workflows/run-everything-now.yml"
PUBLISHER = ROOT / ".github/workflows/run-everything-now-repair-issue.yml"


class RunEverythingNowWorkflowSecurityTests(unittest.TestCase):
    def test_execution_workflow_is_read_only_and_checkout_does_not_persist_credentials(self):
        text = RUN_ALL.read_text(encoding="utf-8")
        self.assertIn("contents: read", text)
        self.assertIn("actions: read", text)
        self.assertIn("pull-requests: read", text)
        self.assertIn("issues: read", text)
        self.assertIn("checks: read", text)
        self.assertNotIn("contents: write", text)
        self.assertNotIn("actions: write", text)
        self.assertNotIn("issues: write", text)
        self.assertNotIn("pull-requests: write", text)
        self.assertIn("GH_TOKEN: ${{ github.token }}", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn('default: "maximum"', text)
        self.assertIn("uses: ./.github/workflows/buddy-trusted-daily-distillation.yml", text)
        self.assertIn("uses: ./.github/workflows/continuous-learning-runner.yml", text)
        self.assertIn("github.event.inputs.mode == 'daily'", text)
        self.assertIn("github.event.inputs.mode == 'maximum'", text)
        self.assertIn("fetch-depth: 0", text)
        self.assertNotIn("schedule:", text)
        self.assertIn("Upload sanitized run summary for trusted issue publisher", text)
        self.assertIn("Upload all evidence", text)
        self.assertIn("Fail workflow when Run Everything found blockers", text)

    def test_privileged_issue_publisher_uses_trusted_workflow_run_without_checkout(self):
        text = PUBLISHER.read_text(encoding="utf-8")
        self.assertIn('workflows: ["Run Everything Now"]', text)
        self.assertIn("types: [completed]", text)
        self.assertIn("github.event.workflow_run.conclusion == 'failure'", text)
        self.assertIn("github.event.workflow_run.head_branch == 'main'", text)
        self.assertIn("issues: write", text)
        self.assertIn("actions: read", text)
        self.assertIn("actions/download-artifact@v7", text)
        self.assertIn("run-id: ${{ github.event.workflow_run.id }}", text)
        self.assertNotIn("actions/checkout", text)
        self.assertIn("GH_TOKEN: ${{ github.token }}", text)
        self.assertIn("candidate.get(\"commit_sha\") == head_sha", text)
        self.assertIn("candidate.get(\"repository\") == repository", text)
        self.assertIn("gh", text)
        self.assertNotIn("stderr_tail", text)
        self.assertNotIn("stdout_tail", text)

    def test_issue_publisher_only_parses_failure_metadata_and_never_executes_artifacts(self):
        text = PUBLISHER.read_text(encoding="utf-8")
        self.assertIn("json.loads(candidates[0].read_text", text)
        self.assertIn('re.fullmatch(r"[A-Za-z0-9_. /:-]{1,120}", value)', text)
        self.assertIn("Detailed stdout/stderr is intentionally not copied", text)
        self.assertNotIn("subprocess.run([sys.executable", text)
        self.assertNotIn("run-evidence/", text.split("run: |", 1)[-1].split("PY", 1)[0])


if __name__ == "__main__":
    unittest.main()
