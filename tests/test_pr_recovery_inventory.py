"""Offline recovery inventory regressions: no actual PR writes or network."""

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import pr_recovery_engine as engine


def row(number, *, mergeable="MERGEABLE", draft=False, base="main"):
    return {
        "number": number,
        "title": "Test PR",
        "headRefName": "test",
        "headRefOid": "a" * 40,
        "baseRefName": base,
        "baseRefOid": "b" * 40,
        "mergeable": mergeable,
        "isDraft": draft,
        "changedFiles": 1,
        "state": "OPEN",
        "headRepository": {"nameWithOwner": "owner/repo"},
    }


def page(rows, total, next_page=False, cursor=None):
    return {
        "data": {
            "repository": {
                "pullRequests": {
                    "totalCount": total,
                    "nodes": rows,
                    "pageInfo": {"hasNextPage": next_page, "endCursor": cursor},
                }
            }
        }
    }


class RecoveryInventoryTests(unittest.TestCase):
    def test_actual_graphql_enum_conflict_not_skipped(self):
        self.assertEqual(
            engine.recovery_reasons(row(1, mergeable="CONFLICTING")),
            ["github reports merge conflict"],
        )
        self.assertEqual(engine.recovery_reasons(row(1)), [])
        self.assertEqual(
            engine.recovery_reasons(row(1, draft=True, base="other")),
            ["draft", "base is other, not main"],
        )
        self.assertEqual(
            engine.recovery_reasons(row(1, mergeable="UNKNOWN")),
            ["github mergeability is unknown"],
        )

    def test_cursor_pages_and_exact_base_sha(self):
        rows = [row(n) for n in range(1, 102)]
        with patch.object(
            engine,
            "gh_json",
            side_effect=[
                page(rows[:100], 101, True, "cursor-A"),
                page(rows[100:], 101),
            ],
        ) as query:
            self.assertEqual(engine.fetch_open_prs("owner/repo", 101), rows)
            self.assertIn("count=100", query.call_args_list[0].args[0])
            self.assertIn("count=1", query.call_args_list[1].args[0])
            self.assertIn("cursor=cursor-A", query.call_args_list[1].args[0])
            self.assertIn("baseRefOid", engine.PR_QUERY)

    def test_empty_is_valid_only_with_confirmed_zero(self):
        with patch.object(engine, "gh_json", return_value=page([], 0)):
            self.assertEqual(engine.fetch_open_prs("owner/repo", 1000), [])

    def test_incomplete_or_duplicate_pages_fail_closed(self):
        invalid_pages = [
            [page([], 1)],
            [page([row(1), row(1)], 2)],
            [page([row(1)], 1001)],
            [page([row(1)], 2, True, None)],
            [page([row(1)], 2, True, "same"), page([row(2)], 2, True, "same")],
            [page([row(1)], 2, True, "first"), page([row(2)], 3)],
            [{"data": None, "errors": [{"message": "private detail"}]}],
        ]
        for responses in invalid_pages:
            with (
                self.subTest(responses=len(responses)),
                patch.object(engine, "gh_json", side_effect=responses),
                self.assertRaises(engine.InventoryError),
            ):
                engine.fetch_open_prs("owner/repo", 1000)

    def test_cli_error_class_without_raw_private_details(self):
        for stderr, reason in [
            ("API rate limit exceeded - private data", "rate limited"),
            ("HTTP 403 - private data", "access forbidden"),
            ("gh auth login - private data", "authentication unavailable"),
            ("Unknown JSON field private data", "field unsupported"),
        ]:
            with (
                self.subTest(stderr=stderr),
                patch.object(
                    engine.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess([], 1, "", stderr),
                ),
                self.assertRaises(engine.InventoryError) as error,
            ):
                engine.gh_json(["api", "graphql"])
            self.assertIn(reason, str(error.exception))
            self.assertNotIn("private data", str(error.exception))

    def test_failed_inventory_overwrites_stale_queue_and_stops(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "queue.json"
            output.write_text('{"candidates":[{"status":"replayable"}]}')
            with (
                patch(
                    "sys.argv",
                    ["engine", "--repo", "owner/repo", "--output", str(output)],
                ),
                patch.object(
                    engine,
                    "fetch_open_prs",
                    side_effect=engine.InventoryError("API unavailable"),
                ),
                patch.object(engine, "run") as git,
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(engine.main(), 1)
            git.assert_not_called()
            payload = json.loads(output.read_text())
            self.assertFalse(payload["coverage_complete"])
            self.assertEqual(payload["candidates"], [])

    def test_unknown_mergeability_never_replays_and_conflict_is_inspected(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "queue.json"
            conflict = row(2, mergeable="CONFLICTING")
            with (
                patch(
                    "sys.argv",
                    ["engine", "--repo", "owner/repo", "--output", str(output)],
                ),
                patch.object(
                    engine,
                    "fetch_open_prs",
                    return_value=[row(1, mergeable="UNKNOWN"), conflict],
                ),
                patch.object(
                    engine,
                    "run",
                    side_effect=[
                        subprocess.CompletedProcess([], 0, "", ""),
                        subprocess.CompletedProcess([], 1, "", ""),
                        subprocess.CompletedProcess(
                            [], 0, ".github/workflows/test.yml\0", ""
                        ),
                    ],
                ) as git,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(engine.main(), 0)
            self.assertEqual(git.call_count, 3)
            payload = json.loads(output.read_text())
            self.assertTrue(payload["coverage_complete"])
            self.assertEqual(
                [r["status"] for r in payload["candidates"]],
                ["blocked", "blocked_sensitive"],
            )

    def test_failed_path_inspection_cannot_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "queue.json"
            with (
                patch(
                    "sys.argv",
                    ["engine", "--repo", "owner/repo", "--output", str(output)],
                ),
                patch.object(
                    engine,
                    "fetch_open_prs",
                    return_value=[row(1, mergeable="CONFLICTING")],
                ),
                patch.object(
                    engine,
                    "run",
                    side_effect=[
                        subprocess.CompletedProcess([], 0, "", ""),
                        subprocess.CompletedProcess([], 1, "", ""),
                        subprocess.CompletedProcess([], 128, "", "bad diff"),
                    ],
                ) as git,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(engine.main(), 0)
            self.assertEqual(git.call_count, 3)
            self.assertEqual(
                json.loads(output.read_text())["candidates"][0]["status"], "blocked"
            )


if __name__ == "__main__":
    unittest.main()
