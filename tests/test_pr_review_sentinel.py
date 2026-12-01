import unittest

from scripts.pr_review_sentinel import linked_issue_numbers, path_findings, secret_findings, title_findings


class PRReviewSentinelTests(unittest.TestCase):
    def test_conventional_commit_title_is_accepted(self):
        self.assertEqual(title_findings("feat(router): add safe routing"), [])

    def test_invalid_title_is_rejected(self):
        self.assertTrue(title_findings("Update stuff"))

    def test_closing_issue_references_are_extracted_and_deduplicated(self):
        self.assertEqual(linked_issue_numbers("Fixes #12 and closes #12; resolves #34"), [12, 34])

    def test_sensitive_paths_are_blocked_but_examples_are_allowed(self):
        self.assertTrue(path_findings(["config/.env", "keys/signing.pem"]))
        self.assertEqual(path_findings([".env.example", "docs/configuration.md"]), [])

    def test_secret_scanner_detects_common_tokens_without_echoing_values(self):
        self.assertTrue(secret_findings("token = ghp_" + "a" * 36))
        self.assertTrue(secret_findings("-----BEGIN " + "PRIVATE KEY-----"))
        self.assertEqual(secret_findings("ordinary documentation with no credentials"), [])


if __name__ == "__main__":
    unittest.main()
