"""Superbot migration ledger publishes only a lease-checked review branch."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/superbot-migration-ledger.yml"


class SuperbotMigrationLedgerWorkflowTests(unittest.TestCase):
    def test_review_branch_push_refreshes_lease_and_retries_boundedly(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("git fetch origin +refs/heads/automation/division-superbot-manifests", text)
        self.assertIn("git push --force-with-lease origin automation/division-superbot-manifests", text)
        self.assertIn("for attempt in 1 2 3", text)
        self.assertIn("Could not update the generated Division Superbot review branch", text)

    def test_no_direct_main_push_or_merge_is_introduced(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("git push origin main", text)
        self.assertNotIn("gh pr merge", text)
        self.assertIn("automation/division-superbot-manifests", text)
        self.assertIn("automation/division-superbot-manifests-20261214", text)
        self.assertIn("ref: main", text)
        self.assertIn("pull_request", text)


if __name__ == "__main__":
    unittest.main()
