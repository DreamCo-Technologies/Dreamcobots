from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "dependabot-auto-merge.yml"


class DependabotManualReviewPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_review_gate_is_scoped_to_same_repo_main_dependabot_prs(self):
        for contract in (
            "github.event.pull_request.user.login == 'dependabot[bot]'",
            "github.repository == 'DreamCo-Technologies/Dreamcobots'",
            "github.event.pull_request.base.ref == 'main'",
            "github.event.pull_request.head.repo.full_name == github.repository",
            "github.event.pull_request.draft == false",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.workflow)

    def test_review_gate_uses_a_trigger_that_can_start(self):
        # Every pull_request_target run in this repository ends in startup_failure
        # with zero jobs. This gate only reads, so pull_request is sufficient.
        self.assertRegex(self.workflow, r"(?m)^  pull_request:$")
        self.assertNotRegex(self.workflow, r"(?m)^  pull_request_target:")

    def test_review_gate_checks_exact_event_head_before_reporting(self):
        self.assertIn("PR_HEAD_SHA", self.workflow)
        self.assertIn("headRefOid", self.workflow)
        self.assertIn("Refusing to classify a stale Dependabot event", self.workflow)

    def test_only_patch_or_security_minor_are_marked_for_expedited_human_review(self):
        self.assertIn("version-update:semver-patch", self.workflow)
        self.assertIn("version-update:semver-minor", self.workflow)
        self.assertIn(
            "contains(github.event.pull_request.labels.*.name, 'security')",
            self.workflow,
        )
        self.assertIn("Eligible for expedited human review", self.workflow)

    def test_workflow_is_read_only_and_never_enables_or_performs_a_merge(self):
        self.assertIn("contents: read", self.workflow)
        self.assertIn("pull-requests: read", self.workflow)
        self.assertNotIn("contents: write", self.workflow)
        self.assertNotIn("pull-requests: write", self.workflow)
        self.assertNotIn("gh pr merge", self.workflow)
        self.assertNotIn("--auto", self.workflow)
        self.assertNotIn("enablePullRequestAutoMerge", self.workflow)
        self.assertNotIn("DREAMCO_DEPENDABOT_AUTOMERGE_ENABLED", self.workflow)
        self.assertIn("never enables or performs a merge", self.workflow)


if __name__ == "__main__":
    unittest.main()
