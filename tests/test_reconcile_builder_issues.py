"""Safety tests for the builder issue reconciliation policy."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BuilderIssueReconcilerPolicyTests(unittest.TestCase):
    def test_reconciler_never_closes_issues_automatically(self):
        source = (ROOT / "tools" / "reconcile_builder_issues.mjs").read_text(encoding="utf-8")
        self.assertNotIn('state: "closed"', source)
        self.assertNotIn("state_reason", source)
        self.assertIn("This bot never closes issues", source)
        self.assertIn("linked PR is merged", source)
        self.assertIn("post-merge verification is confirmed", source)

    def test_reconciliation_verification_is_required_before_human_ready_status(self):
        source = (ROOT / "tools" / "reconcile_builder_issues.mjs").read_text(encoding="utf-8")
        self.assertIn("&& verify)", source)
        self.assertIn("verificationPassed = result.status === 0", source)
        self.assertIn("run_universal_verification", source)


if __name__ == "__main__":
    unittest.main()
