import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRIAGE = ROOT / ".github/workflows/dreamco-ci-incident-triage.yml"
FORMATTER = ROOT / ".github/workflows/dreamco-safe-formatter.yml"


class DreamCoAutomationWorkflowTests(unittest.TestCase):
    def test_incident_triage_is_run_idempotent_and_never_checks_out_pr_code(self):
        text = TRIAGE.read_text(encoding="utf-8")
        self.assertIn("workflow_run:", text)
        self.assertIn("startup_failure", text)
        self.assertIn("dreamco-ci-run:", text)
        self.assertIn("fingerprintInput", text)
        self.assertIn("createComment", text)
        self.assertIn("getWorkflowRun", text)
        self.assertIn('context.eventName === "workflow_dispatch"', text)
        self.assertIn("annotation_scope", text)
        self.assertIn("listJobsForWorkflowRun", text)
        self.assertIn("check-runs/{check_run_id}/annotations", text)
        self.assertIn("annotation_count", text)
        self.assertIn("annotations", text)
        self.assertIn("issues.create", text)
        self.assertIn("issues.listForRepo", text)
        self.assertNotIn("search.issuesAndPullRequests", text)
        self.assertIn('sort: "updated"', text)
        self.assertIn('direction: "desc"', text)
        self.assertIn("Recorded run IDs (dedupe index)", text)
        self.assertNotIn("github.paginate", text)
        self.assertIn("checks: read", text)
        self.assertNotIn("actions/checkout", text)
        self.assertNotIn("pull-requests: write", text)
        self.assertNotIn("contents: write", text)
        self.assertIn("does not", text)

    def test_formatter_versions_match_between_check_and_fix(self):
        installs = [
            line.split("pip install ", 1)[-1].strip()
            for line in FORMATTER.read_text(encoding="utf-8").splitlines()
            if "pip install " in line
        ]
        self.assertEqual(len(installs), 2)
        self.assertEqual(installs[0], installs[1])
        self.assertIn("ruff==", installs[0])
        self.assertIn("black==", installs[0])

    def test_formatter_check_is_read_only_and_auto_fix_is_manual_and_same_repo_only(
        self,
    ):
        text = FORMATTER.read_text(encoding="utf-8")
        self.assertIn("pull_request:", text)
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("github.ref == 'refs/heads/main'", text)
        self.assertIn("head.repo?.full_name", text)
        self.assertIn('pr.head.ref === "main"', text)
        self.assertIn('ruff check "${files[@]}"', text)
        self.assertIn("ruff format --check", text)
        self.assertIn("ruff check --fix", text)
        self.assertIn('ruff format "${files[@]}"', text)
        self.assertIn("git push origin", text)
        self.assertIn("persist-credentials: false", text)


if __name__ == "__main__":
    unittest.main()
