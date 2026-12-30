from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from scripts import approve_web_research


class ApproveWebResearchCliTests(unittest.TestCase):
    def test_cli_fails_closed_when_hmac_secret_is_missing(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("sys.argv", ["approve_web_research.py", "--target", "Qwen"]),
        ):
            self.assertEqual(approve_web_research.main(), 2)

    def test_cli_fails_closed_when_google_credentials_are_missing(self):
        env = {"BUDDY_WEB_RESEARCH_HMAC_KEY": "a" * 48}
        with (
            patch.dict(os.environ, env, clear=True),
            patch("sys.argv", ["approve_web_research.py", "--target", "Qwen"]),
        ):
            self.assertEqual(approve_web_research.main(), 2)

    def test_cli_requires_exact_interactive_approval(self):
        env = {
            "BUDDY_WEB_RESEARCH_HMAC_KEY": "a" * 48,
            "GOOGLE_SEARCH_API_KEY": "key",
            "GOOGLE_SEARCH_CX": "cx",
        }
        with (
            patch.dict(os.environ, env, clear=True),
            patch("sys.argv", ["approve_web_research.py", "--target", "Qwen"]),
            patch("builtins.input", return_value="yes"),
            patch.object(approve_web_research, "GoogleCustomSearchAdapter") as adapter,
        ):
            self.assertEqual(approve_web_research.main(), 1)
            adapter.assert_not_called()


if __name__ == "__main__":
    unittest.main()
