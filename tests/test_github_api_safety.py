from __future__ import annotations

import unittest
from urllib.request import Request

from tools.github_api_safety import GitHubOriginError, SameOriginRedirectHandler


class GitHubApiSafetyTests(unittest.TestCase):
    def test_same_origin_https_redirect_is_allowed(self):
        request = Request("https://api.github.com/repos/a/b")
        handler = SameOriginRedirectHandler("api.github.com")
        redirected = handler.redirect_request(
            request,
            None,
            302,
            "Found",
            {},
            "https://api.github.com/repos/a/b/branches",
        )
        self.assertEqual(
            redirected.full_url, "https://api.github.com/repos/a/b/branches"
        )

    def test_cross_origin_redirect_is_rejected(self):
        request = Request("https://api.github.com/repos/a/b")
        handler = SameOriginRedirectHandler("api.github.com")
        with self.assertRaises(GitHubOriginError):
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                {},
                "https://attacker.example/collect",
            )

    def test_https_downgrade_is_rejected(self):
        request = Request("https://api.github.com/repos/a/b")
        handler = SameOriginRedirectHandler("api.github.com")
        with self.assertRaises(GitHubOriginError):
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                {},
                "http://api.github.com/repos/a/b",
            )

    def test_wrong_initial_origin_is_rejected(self):
        request = Request("https://attacker.example/collect")
        handler = SameOriginRedirectHandler("api.github.com")
        with self.assertRaises(GitHubOriginError):
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                {},
                "https://attacker.example/next",
            )


if __name__ == "__main__":
    unittest.main()
