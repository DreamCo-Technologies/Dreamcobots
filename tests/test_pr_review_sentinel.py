import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.pr_review_sentinel import (
    inspect_pr,
    leak_findings,
    linked_issue_numbers,
    path_findings,
    render,
    title_findings,
)


class PRReviewSentinelTests(unittest.TestCase):
    def test_conventional_commit_title_is_accepted(self):
        self.assertEqual(title_findings("feat(router): add safe routing"), [])

    def test_dependabot_prefixes_follow_conventional_commit_policy(self):
        path = Path(__file__).resolve().parents[1] / ".github" / "dependabot.yml"
        prefixes = [
            line.split(":", 1)[1].strip().strip('"')
            for line in path.read_text().splitlines()
            if line.strip().startswith("prefix:")
        ]
        self.assertTrue(prefixes)
        for prefix in prefixes:
            self.assertEqual(title_findings(prefix + ": bump dependency"), [])

    def test_invalid_title_is_rejected(self):
        self.assertTrue(title_findings("Update stuff"))

    def test_closing_issue_references_are_extracted_and_deduplicated(self):
        self.assertEqual(
            linked_issue_numbers("Fixes #12 and closes #12; resolves #34"), [12, 34]
        )

    def test_sensitive_paths_are_blocked_but_examples_are_allowed(self):
        self.assertTrue(path_findings(["config/.env", "keys/signing.pem"]))
        self.assertEqual(path_findings([".env.example", "docs/configuration.md"]), [])

    def test_secret_scanner_detects_common_tokens_without_echoing_values(self):
        self.assertTrue(leak_findings("token = ghp_" + "a" * 36))
        self.assertTrue(leak_findings("-----BEGIN " + "PRIVATE KEY-----"))
        self.assertEqual(
            leak_findings("ordinary documentation with no credentials"), []
        )

    def inspect_merge(self, title, files, base=None):
        """Run the sentinel in a throwaway repository shaped like GitHub's pull request checkout."""
        with tempfile.TemporaryDirectory() as tmp:

            def git(*args):
                subprocess.run(
                    [
                        "git",
                        "-c",
                        "user.name=t",
                        "-c",
                        "user.email=t@example.com",
                        "-c",
                        "commit.gpgsign=false",
                        *args,
                    ],
                    cwd=tmp,
                    check=True,
                    capture_output=True,
                )

            git("init", "-q", "-b", "main")
            for name, text in (base or {}).items():
                (Path(tmp) / name).write_text(text, encoding="utf-8")
            git("add", "-A")
            git("commit", "-q", "--allow-empty", "-m", "base")
            git("checkout", "-q", "-b", "change")
            for name, text in files.items():
                if text is None:
                    (Path(tmp) / name).unlink()
                else:
                    (Path(tmp) / name).write_text(text, encoding="utf-8")
            git("add", "-A")
            git("commit", "-q", "-m", "change")
            git("checkout", "-q", "main")
            git("merge", "-q", "--no-ff", "-m", "merge", "change")
            event = {
                "pull_request": {
                    "number": 7,
                    "title": title,
                    "body": "",
                    "head": {"sha": "abc"},
                    "base": {"ref": "main"},
                }
            }
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                with (
                    patch.dict(os.environ, {"GITHUB_REPOSITORY": "example/repo"}),
                    patch(
                        "scripts.pr_review_sentinel.gh_json",
                        side_effect=AssertionError("no API call expected"),
                    ),
                ):
                    return inspect_pr(event)
            finally:
                os.chdir(previous)

    def test_changed_files_come_from_the_local_merge_commit(self):
        report = self.inspect_merge(
            "feat: add café notes", {"café notes.md": "hello\n"}
        )
        self.assertEqual(report["changed_files"], ["café notes.md"])
        self.assertEqual(report["policy_status"], "PASS")
        self.assertEqual((report["head_sha"], report["base_branch"]), ("abc", "main"))

    def test_no_credential_value_reaches_the_published_report(self):
        token = "ghp_" + "a" * 36
        report = self.inspect_merge(
            f"feat: use {token}", {"app.txt": f"key={token}\n", f"{token}.txt": "x\n"}
        )
        self.assertEqual(report["policy_status"], "FAIL")
        self.assertIn("GitHub token", " ".join(report["findings"]))
        self.assertNotIn(token, json.dumps(report) + render(report))

    def test_removing_a_leaked_key_is_not_blocked(self):
        token = "ghp_" + "a" * 36
        report = self.inspect_merge(
            "fix: remove leaked key",
            {"app.txt": "key=\n", "signing.pem": None},
            base={"app.txt": f"key={token}\n", "signing.pem": "x\n"},
        )
        self.assertEqual(report["changed_files"], ["app.txt", "signing.pem"])
        self.assertEqual(report["findings"], [])


if __name__ == "__main__":
    unittest.main()
