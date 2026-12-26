from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "dependabot-auto-merge.yml"


class DependabotAutoMergePolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_auto_merge_is_opt_in_and_scoped_to_same_repo_main(self):
        for contract in (
            "vars.DREAMCO_DEPENDABOT_AUTOMERGE_ENABLED == 'true'",
            "github.event.pull_request.base.ref == 'main'",
            "github.event.pull_request.head.repo.full_name == github.repository",
            "github.event.pull_request.draft == false",
            "github.event.pull_request.user.login == 'dependabot[bot]'",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.workflow)

    def test_protection_check_uses_admin_read_token_and_exact_event_head(self):
        for contract in (
            "secrets.DREAMCO_REPO_ADMIN_TOKEN",
            "PR_HEAD_SHA",
            "headRefOid",
            "current_head",
            "branches/main/protection",
            ".required_status_checks.strict == true",
            ".required_pull_request_reviews.required_approving_review_count",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.workflow)

    def test_auto_merge_is_limited_to_patch_or_reviewed_security_minor(self):
        self.assertIn("version-update:semver-patch", self.workflow)
        self.assertIn("version-update:semver-minor", self.workflow)
        self.assertIn("contains(github.event.pull_request.labels.*.name, 'security')", self.workflow)
        self.assertIn("gh pr merge --auto --squash", self.workflow)

    def test_merge_write_token_is_separate_from_protection_read_token(self):
        self.assertIn("GH_TOKEN: ${{ secrets.DREAMCO_REPO_ADMIN_TOKEN }}", self.workflow)
        self.assertIn("GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}", self.workflow)


if __name__ == "__main__":
    unittest.main()
