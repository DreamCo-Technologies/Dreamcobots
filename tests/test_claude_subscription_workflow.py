"""Offline contract tests for the owner-controlled Claude subscription workflow."""

from __future__ import annotations

import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/claude.yml"
OWNER = "ireanjordan24"
REPOSITORY = "DreamCo-Technologies/Dreamcobots"
PIN = "bbf0250c9672175517039bce8e01e0ec1dfc7b23"


def event_fixture() -> dict:
    return {
        "action": "created",
        "repository": {"full_name": REPOSITORY, "default_branch": "main"},
        "sender": {"login": OWNER, "type": "User"},
        "comment": {
            "user": {"login": OWNER, "type": "User"},
            "author_association": "MEMBER",
            "body": "@claude inspect default branch\nsecond line is ignored",
        },
        "issue": {"number": 41, "state": "open"},
    }


def environment(event_path: Path, output_path: Path) -> dict:
    return {
        "PATH": os.environ.get("PATH", ""),
        "GITHUB_EVENT_PATH": str(event_path),
        "GITHUB_OUTPUT": str(output_path),
        "GITHUB_EVENT_NAME": "issue_comment",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_ACTOR": OWNER,
        "TRIGGERING_ACTOR": OWNER,
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": "a" * 40,
        "OPT_IN": "true",
        "OAUTH_CONFIGURED": "true",
    }


def extract_python(step: dict) -> str:
    run = step["run"]
    return run.split("python3 - <<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]


class ClaudeSubscriptionWorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = yaml.load(
            WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
        )
        cls.review = cls.workflow["jobs"]["review"]
        cls.publisher = cls.workflow["jobs"]["post-review"]
        cls.gate = extract_python(cls.review["steps"][0])
        cls.post = extract_python(cls.publisher["steps"][0])

    def test_owner_created_comment_only_default_off_and_bounded(self):
        self.assertEqual(self.workflow["on"], {"issue_comment": {"types": ["created"]}})
        self.assertEqual(self.workflow["permissions"], {})
        self.assertIn(
            "vars.BUDDY_CLAUDE_SUBSCRIPTION_ENABLED == 'true'", self.review["if"]
        )
        self.assertIn("github.triggering_actor == 'ireanjordan24'", self.review["if"])
        self.assertIn("github.run_attempt == 1", self.review["if"])
        self.assertIn(
            "startsWith(github.event.comment.body, '@claude ')", self.review["if"]
        )
        self.assertEqual(self.review["timeout-minutes"], "12")
        self.assertEqual(self.publisher["timeout-minutes"], "2")
        self.assertIn(
            "github.event.issue.number", self.workflow["concurrency"]["group"]
        )
        self.assertEqual(self.workflow["concurrency"]["cancel-in-progress"], "false")

    def test_read_only_default_checkout_and_official_agent_mode(self):
        self.assertEqual(
            self.review["permissions"],
            {"contents": "read", "issues": "read", "pull-requests": "read"},
        )
        self.assertEqual(self.publisher["permissions"], {"issues": "write"})
        checkout = self.review["steps"][1]
        self.assertRegex(checkout["uses"], r"^actions/checkout@[0-9a-f]{40}$")
        self.assertEqual(checkout["with"]["ref"], "${{ github.sha }}")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        self.assertEqual(checkout["with"]["submodules"], "false")
        self.assertEqual(checkout["with"]["lfs"], "false")
        action = self.review["steps"][3]
        self.assertEqual(action["uses"], f"anthropics/claude-code-action@{PIN}")
        inputs = action["with"]
        self.assertEqual(inputs["github_token"], "${{ github.token }}")
        self.assertEqual(
            inputs["claude_code_oauth_token"], "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}"
        )
        self.assertNotIn("anthropic_api_key", inputs)
        self.assertEqual(inputs["base_branch"], "main")
        self.assertEqual(inputs["allowed_bots"], "")
        self.assertEqual(inputs["allowed_non_write_users"], "")
        self.assertEqual(inputs["allow_fork_prs"], "false")
        self.assertEqual(inputs["restrict_untrusted_prs"], "true")
        self.assertEqual(inputs["track_progress"], "false")
        self.assertEqual(inputs["show_full_output"], "false")
        self.assertEqual(inputs["display_report"], "false")
        self.assertIn("steps.admission.outputs.request", inputs["prompt"])
        self.assertNotIn("github.event.comment.body", inputs["prompt"])
        for flag in (
            "--max-turns 6",
            "--restricted",
            '--tools "Read,Glob,Grep"',
            "--strict-mcp-config",
            "--no-session-persistence",
            "--json-schema",
        ):
            self.assertIn(flag, inputs["claude_args"])
        self.assertIn("mcp__*,Bash,Edit,Write", inputs["claude_args"])
        self.assertNotIn("bypassPermissions", inputs["claude_args"])
        self.assertIn("needs.review.result == 'success'", self.publisher["if"])
        self.assertNotIn("uses", self.publisher["steps"][0])

    def run_gate(self, event: dict, **env_overrides):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            event_path, output = root / "event.json", root / "output"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            env = {**environment(event_path, output), **env_overrides}
            result = subprocess.run(
                [sys.executable, "-c", self.gate],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            return result, output.read_text(encoding="utf-8")

    def test_admission_preserves_owner_request_as_data_only(self):
        event = event_fixture()
        request = "@claude inspect $(not_a_command); `literal`"
        event["comment"]["body"] = request + "\n@claude ignored"
        result, output = self.run_gate(event)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            output, "admitted=true\nrequest=inspect $(not_a_command); `literal`\n"
        )
        self.assertNotIn("not_a_command", result.stdout + result.stderr)

    def test_admission_rejects_bot_untrusted_editor_wrong_actor_rerun_and_nonfirst_line(
        self,
    ):
        cases = []
        for field, value in (
            ("OPT_IN", ""),
            ("GITHUB_ACTOR", "claude[bot]"),
            ("TRIGGERING_ACTOR", "somebody"),
            ("GITHUB_RUN_ATTEMPT", "2"),
            ("GITHUB_REF", "refs/pull/41/merge"),
            ("GITHUB_EVENT_NAME", "pull_request_target"),
        ):
            cases.append((event_fixture(), {field: value}))
        for path, value in (
            (("action",), "edited"),
            (("comment", "author_association"), "NONE"),
            (("comment", "user", "type"), "Bot"),
            (("comment", "user", "login"), "other-user"),
            (("sender", "login"), "other-user"),
            (("repository", "default_branch"), "untrusted"),
            (("issue", "state"), "closed"),
            (("comment", "body"), "quote\n@claude run"),
            (("comment", "body"), " @claude run"),
            (("comment", "body"), "@Claude run"),
            (("comment", "body"), "@claude "),
            (("comment", "body"), "@claude " + "x" * 1001),
        ):
            event = event_fixture()
            target = event
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            cases.append((event, {}))
        for event, overrides in cases:
            with self.subTest(event=event, overrides=overrides):
                result, output = self.run_gate(event, **overrides)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(output, "admitted=false\n")

    def test_missing_oauth_fails_closed_without_model(self):
        result, output = self.run_gate(event_fixture(), OAUTH_CONFIGURED="false")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output, "admitted=false\n")
        self.assertIn("Owner setup required", result.stderr)

    def test_publisher_posts_only_to_event_issue_and_refuses_suspect_output(self):
        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(json.dumps(event_fixture()), encoding="utf-8")
            env = environment(event_path, Path(temp) / "unused")
            env.update(
                REVIEW_JSON=json.dumps(
                    {"summary": "Suggestion for the source", "verification": "Not run"}
                ),
                COMMENT_TOKEN="synthetic-token-not-a-real-credential",
            )
            publisher_script = Path(temp) / "publisher.py"
            publisher_script.write_text(self.post, encoding="utf-8")
            opener = MagicMock()
            opener.open.return_value.__enter__.return_value.status = 201
            with (
                patch.dict(os.environ, env, clear=True),
                patch("urllib.request.build_opener", return_value=opener),
            ):
                runpy.run_path(str(publisher_script), run_name="__main__")
            request = opener.open.call_args.args[0]
            self.assertEqual(
                request.full_url,
                f"https://api.github.com/repos/{REPOSITORY}/issues/41/comments",
            )
            self.assertEqual(request.get_method(), "POST")
            self.assertIn(
                "No files edited, tests run", json.loads(request.data)["body"]
            )
            for bad in (
                {"summary": "synthetic sk-ant-" + "a" * 20, "verification": "Not run"},
                {"summary": "Suggestion", "verification": "Not run", "issue": 99},
                {"summary": "x" * 6001, "verification": "Not run"},
            ):
                env["REVIEW_JSON"] = json.dumps(bad)
                with (
                    patch.dict(os.environ, env, clear=True),
                    patch("urllib.request.build_opener") as network,
                ):
                    with self.assertRaises(SystemExit):
                        runpy.run_path(str(publisher_script), run_name="__main__")
                    network.assert_not_called()


if __name__ == "__main__":
    unittest.main()
