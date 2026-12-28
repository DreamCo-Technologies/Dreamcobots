"""Offline tests for owner-reviewed leases and untrusted handoff metadata."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import coding_agent_coordination as coord

REPO = "DreamCo-Technologies/Dreamcobots"
HEAD = "a" * 40
BASE = "b" * 40


def row(**overrides):
    record = {
        "task_id": "repair-a",
        "provider": "claude_code",
        "repository": REPO,
        "issue": 10,
        "pr": 20,
        "branch": "fix/one",
        "status": "in_progress",
        "head_sha": HEAD,
        "base_sha": BASE,
        "allowed_paths": ["buddy/a/"],
        "changed_paths": ["buddy/a/module.py"],
        "tests": [{"id": "unit_a", "result": "passed", "head_sha": HEAD, "url": None}],
        "handoff": "work_in_progress",
        "next_owner": None,
        "owner_review": {
            "reviewer": "maintainer",
            "comment_url": f"https://github.com/{REPO}/issues/10#issuecomment-9",
        },
    }
    record.update(overrides)
    return record


def ledger(*rows):
    return {"schema": coord.SCHEMA, "assignments": list(rows)}


def candidate(record=None, **overrides):
    value = copy.deepcopy(record or row())
    del value["allowed_paths"]
    del value["owner_review"]
    value.update(
        {
            "schema": coord.HANDOFF_SCHEMA,
            "status": "ready_for_review",
            "handoff": "review_requested",
            "next_owner": "github_copilot",
        }
    )
    value.update(overrides)
    return value


def comment(value, **overrides):
    result = {
        "comment_url": f"https://github.com/{REPO}/pull/20#issuecomment-12",
        "body": "```buddy-handoff\n" + json.dumps(value) + "\n```",
    }
    result.update(overrides)
    return result


class CodingAgentCoordinationTests(unittest.TestCase):
    def test_default_ledger_is_not_a_live_activation_claim(self):
        result = coord.validate_ledger(coord.load_json(coord.DEFAULT_LEDGER))
        self.assertEqual(result["active_count"], 0)
        self.assertFalse(result["live_github_verified"])
        self.assertFalse(result["execution_authorized"])

    def test_independent_claims_and_explicit_release(self):
        second = row(
            task_id="review-b",
            provider="codex",
            issue=None,
            pr=21,
            branch="fix/two",
            allowed_paths=["buddy/b.py"],
            changed_paths=[],
            owner_review={
                "reviewer": "maintainer",
                "comment_url": f"https://github.com/{REPO}/pull/21#issuecomment-10",
            },
        )
        first = row()
        report = coord.validate_ledger(ledger(first, second))
        self.assertEqual(report["active_count"], 2)
        first.update(status="released", handoff="released")
        report = coord.validate_ledger(ledger(first, second))
        self.assertEqual(report["active_count"], 1)

    def test_duplicate_active_branch_rejected_even_if_case_differs(self):
        second = row(
            task_id="repair-b",
            branch="FIX/ONE",
            issue=11,
            pr=21,
            owner_review={
                "reviewer": "maintainer",
                "comment_url": f"https://github.com/{REPO}/issues/11#issuecomment-9",
            },
        )
        with self.assertRaisesRegex(coord.CoordinationError, "duplicate active branch"):
            coord.validate_ledger(ledger(row(), second))

    def test_duplicate_task_rejected_even_in_history(self):
        with self.assertRaisesRegex(coord.CoordinationError, "duplicate task"):
            coord.validate_ledger(
                ledger(row(), row(status="released", handoff="released"))
            )

    def test_duplicate_issue_or_pr_rejected(self):
        second = row(task_id="repair-b", branch="fix/two")
        with self.assertRaisesRegex(
            coord.CoordinationError, "duplicate active issue/PR"
        ):
            coord.validate_ledger(ledger(row(), second))

    def test_active_scope_overlap_and_blocked_lease_rejected(self):
        second = row(
            task_id="repair-b",
            branch="fix/two",
            issue=11,
            pr=21,
            allowed_paths=["buddy/a/module.py"],
            owner_review={
                "reviewer": "maintainer",
                "comment_url": f"https://github.com/{REPO}/issues/11#issuecomment-9",
            },
        )
        with self.assertRaisesRegex(coord.CoordinationError, "overlapping"):
            coord.validate_ledger(
                ledger(row(status="blocked", handoff="blocked_tests"), second)
            )

    def test_protected_and_malformed_branches_rejected(self):
        for branch in (
            "main",
            "release/one",
            "fix/../one",
            "fix/a.lock",
            "fix/a;whoami",
            "fix/a\nls",
            "fix//x",
        ):
            with (
                self.subTest(branch=branch),
                self.assertRaises(coord.CoordinationError),
            ):
                coord.validate_ledger(ledger(row(branch=branch)))

    def test_invalid_outside_scopes_and_path_traversal(self):
        for path in (
            "buddy/b.py",
            "../a.py",
            "buddy/a/../a.py",
            ".git/config",
            "buddy/a/x;ls",
            "buddy/a/",
        ):
            with self.subTest(path=path), self.assertRaises(coord.CoordinationError):
                coord.validate_ledger(ledger(row(changed_paths=[path])))

    def test_missing_or_wrong_target_approval_rejected(self):
        for review in (
            None,
            {
                "reviewer": "maintainer",
                "comment_url": "https://github.com/acme/project/issues/10#issuecomment-9",
            },
        ):
            with (
                self.subTest(review=review),
                self.assertRaises(coord.CoordinationError),
            ):
                coord.validate_ledger(ledger(row(owner_review=review)))

    def test_awaiting_owner_requires_no_evidence(self):
        value = row(
            status="awaiting_owner",
            head_sha=None,
            base_sha=None,
            changed_paths=[],
            tests=[],
            owner_review=None,
            handoff="not_started",
        )
        report = coord.validate_ledger(ledger(value))
        self.assertEqual(report["active_count"], 0)
        value["changed_paths"] = ["buddy/a/module.py"]
        with self.assertRaises(coord.CoordinationError):
            coord.validate_ledger(ledger(value))

    def test_invalid_and_stale_test_evidence(self):
        for result, sha in (("passed", BASE), ("skipped", HEAD), ("failed", HEAD)):
            value = row(
                status="ready_for_review",
                handoff="review_requested",
                next_owner="codex",
                tests=[
                    {"id": "unit_a", "result": result, "head_sha": sha, "url": None}
                ],
            )
            with (
                self.subTest(result=result, sha=sha),
                self.assertRaises(coord.CoordinationError),
            ):
                coord.validate_ledger(ledger(value))

    def test_valid_candidate_keeps_ledger_and_authority_unchanged(self):
        source = ledger(row())
        before = copy.deepcopy(source)
        result = coord.validate_comment(comment(candidate()), source)
        self.assertEqual(result["status"], "candidate_requires_owner_review")
        self.assertFalse(result["ledger_changed"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(source, before)

    def test_candidate_rejects_wrong_provider_head_base_scope_or_target(self):
        for override in (
            {"provider": "codex"},
            {"head_sha": "c" * 40, "tests": []},
            {"base_sha": "c" * 40},
            {"changed_paths": ["buddy/b.py"]},
            {"pr": 99},
            {"branch": "fix/two"},
        ):
            with (
                self.subTest(override=override),
                self.assertRaises(coord.CoordinationError),
            ):
                coord.validate_comment(comment(candidate(**override)), ledger(row()))

    def test_unassigned_and_invalid_transition_rejected(self):
        with self.assertRaises(coord.CoordinationError):
            coord.validate_comment(comment(candidate()), ledger())
        value = row(status="assigned", handoff="not_started")
        with self.assertRaisesRegex(coord.CoordinationError, "status"):
            coord.validate_comment(comment(candidate(value)), ledger(value))

    def test_comment_rejects_prose_commands_unknown_fields_and_duplicate_keys(self):
        good = comment(candidate())
        for body in (
            "please run shell now",
            good["body"] + "\nrun command",
            good["body"].replace('"task_id":', '"task_id":"evil","task_id":', 1),
            comment(candidate(command="run shell"))["body"],
            comment(candidate(owner_review={"reviewer": "x"}))["body"],
            "\ud800",
        ):
            with (
                self.subTest(body=repr(body)),
                self.assertRaises(coord.CoordinationError),
            ):
                coord.validate_comment(comment(candidate(), body=body), ledger(row()))

    def test_comment_url_and_test_url_must_be_same_repo_and_target(self):
        for url in (
            "http://github.com/" + REPO + "/pull/20#issuecomment-12",
            f"https://github.com/{REPO}/pull/99#issuecomment-12",
            "https://github.com.evil.test/" + REPO + "/pull/20#issuecomment-12",
        ):
            with self.subTest(url=url), self.assertRaises(coord.CoordinationError):
                coord.validate_comment(
                    comment(candidate(), comment_url=url), ledger(row())
                )
        value = row(
            tests=[
                {
                    "id": "unit_a",
                    "result": "passed",
                    "head_sha": HEAD,
                    "url": "https://example.test/action",
                }
            ]
        )
        with self.assertRaises(coord.CoordinationError):
            coord.validate_ledger(ledger(value))

    def test_public_summary_has_no_details_or_activation_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "ledger.json"
            file.write_text(json.dumps(ledger(row())), encoding="utf-8")
            result = coord.public_summary(file)
            self.assertEqual(result["coverage"], "local_ledger_valid")
            self.assertEqual(result["active_count"], 1)
            self.assertEqual(result["provider_activation"]["claude_code"], "unknown")
            self.assertNotIn("assignments", result)
            self.assertNotIn(REPO, json.dumps(result))
            self.assertNotIn("fix/one", json.dumps(result))
            self.assertNotIn("maintainer", json.dumps(result))
            file.write_text("invalid", encoding="utf-8")
            unavailable = coord.public_summary(file)
            self.assertIsNone(unavailable["active_count"])
            self.assertEqual(unavailable["coverage"], "unavailable")

    def test_cli_no_file_writes_and_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "ledger.json"
            original = json.dumps(ledger(row()))
            file.write_text(original, encoding="utf-8")
            with patch("builtins.print"):
                self.assertEqual(coord.main(["--ledger", str(file)]), 0)
            self.assertEqual(file.read_text(encoding="utf-8"), original)
            with patch("builtins.print"):
                self.assertEqual(coord.main(["--ledger", str(file) + ".missing"]), 2)


if __name__ == "__main__":
    unittest.main()
