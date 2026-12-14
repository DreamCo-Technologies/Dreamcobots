"""Buddy bot manifest refresh remains isolated and review-only."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-bot-manifest-refresh.yml"


class BuddyBotManifestRefreshWorkflowTests(unittest.TestCase):
    def test_refresh_can_run_from_the_dedicated_review_trigger_branch(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("automation/bot-manifest-refresh-trigger-20261214", text)
        self.assertIn("pull_request:", text)
        self.assertIn("tests/test_buddy_bot_manifest_refresh_workflow.py", text)
        self.assertIn("ref: main", text)

    def test_manifest_generator_is_checked_before_proposing_outputs(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("python3 tools/generate_bot_manifests.py", text)
        self.assertIn("python3 tools/generate_bot_manifests.py --check", text)
        self.assertIn("tests.test_division_model_manifest", text)

    def test_refresh_only_proposes_a_review_branch_and_never_merges(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("automation/bot-manifest-refresh-20261214", text)
        self.assertIn("peter-evans/create-pull-request@v7", text)
        self.assertNotIn("gh pr merge", text)
        self.assertNotIn("gh workflow run", text)


if __name__ == "__main__":
    unittest.main()
