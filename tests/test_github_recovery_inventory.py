import datetime as dt
import unittest
import urllib.parse
from unittest.mock import patch

from tools import github_recovery_inventory as inventory


class GitHubRecoveryInventoryTests(unittest.TestCase):
    def test_next_link_extracts_next_page(self):
        self.assertEqual(
            inventory._next_link(
                '<https://api.github.com/page/2>; rel="next", <https://api.github.com/page/9>; rel="last"'
            ),
            "https://api.github.com/page/2",
        )
        self.assertIsNone(inventory._next_link(None))

    def test_paginate_follows_every_page(self):
        pages = {
            "https://api.test/repos/a/b/branches?per_page=100": (
                [{"name": "one"}],
                "https://api.test/page/2",
            ),
            "https://api.test/page/2": ([{"name": "two"}], None),
        }
        with patch.object(
            inventory, "_request", side_effect=lambda url, token, api: pages[url]
        ):
            records, complete, page_count = inventory._paginate(
                "repos/a/b/branches?per_page=100", "token", "https://api.test"
            )
        self.assertEqual([row["name"] for row in records], ["one", "two"])
        self.assertTrue(complete)
        self.assertEqual(page_count, 2)

    def test_pagination_loop_fails_closed(self):
        with (
            patch.object(
                inventory, "_request", return_value=([], "https://api.test/repeat")
            ),
            self.assertRaises(inventory.GitHubApiError),
        ):
            inventory._paginate("repeat", "token", "https://api.test")

    def test_workflow_run_pagination_requires_exact_total_count(self):
        pages = {
            "https://api.test/repos/a/b/actions/runs?per_page=100": (
                {"total_count": 2, "workflow_runs": [{"id": 1}]},
                "https://api.test/page/2",
            ),
            "https://api.test/page/2": (
                {"total_count": 2, "workflow_runs": [{"id": 2}]},
                None,
            ),
        }
        with patch.object(
            inventory, "_request", side_effect=lambda url, token, api: pages[url]
        ):
            rows, complete, page_count = inventory._paginate(
                "repos/a/b/actions/runs?per_page=100", "token", "https://api.test"
            )
        self.assertEqual([row["id"] for row in rows], [1, 2])
        self.assertTrue(complete)
        self.assertEqual(page_count, 2)

    def test_workflow_run_pagination_rejects_missing_records(self):
        with (
            patch.object(
                inventory,
                "_request",
                return_value=({"total_count": 2, "workflow_runs": [{"id": 1}]}, None),
            ),
            self.assertRaisesRegex(inventory.GitHubApiError, "received 1 of 2"),
        ):
            inventory._paginate(
                "repos/a/b/actions/runs?per_page=100", "token", "https://api.test"
            )

    def test_workflow_runs_split_windows_github_would_cut_short(self):
        start = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
        end = start + dt.timedelta(hours=2)
        created = [start + dt.timedelta(seconds=4 * n) for n in range(1500)]

        def fake_request(url, token, api):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            low, high = (
                dt.datetime.fromisoformat(value)
                for value in query["created"][0].split("..")
            )
            rows = [
                {"id": n} for n, moment in enumerate(created) if low <= moment <= high
            ]
            page = int(query.get("page", ["1"])[0])
            following = f"{url.split('&page=')[0]}&page={page + 1}"
            more = page * 100 < min(len(rows), 1000)
            return (
                {
                    "total_count": len(rows),
                    "workflow_runs": rows[(page - 1) * 100 : page * 100],
                },
                following if more else None,
            )

        with patch.object(inventory, "_request", side_effect=fake_request):
            rows, complete, _pages = inventory._workflow_runs(
                "repos/a/b", "token", "https://api.test", start, end
            )
        self.assertEqual([row["id"] for row in rows], list(range(1500)))
        self.assertTrue(complete)

    def test_api_pagination_never_sends_token_to_another_origin(self):
        with self.assertRaisesRegex(inventory.GitHubApiError, "different or non-HTTPS"):
            inventory._request(
                "https://attacker.test/steal", "secret", "https://api.test"
            )

    def test_collect_rejects_incomplete_exact_commit_identity(self):
        def fake_paginate(endpoint, token, api):
            if endpoint.endswith("/branches?per_page=100"):
                return (
                    [{"name": "main", "commit": {"sha": "short"}, "protected": False}],
                    True,
                    1,
                )
            return ([], True, 1)

        with (  # noqa: SIM117
            patch.object(inventory, "_paginate", side_effect=fake_paginate),
            patch.object(inventory, "_workflow_runs", return_value=([], True, 1)),
        ):
            with self.assertRaisesRegex(inventory.GitHubApiError, "non-exact head SHA"):
                inventory.collect("a/b", "token", "https://api.test", 90)

    def test_collect_records_exact_source_commit_head_and_tree(self):
        def fake_paginate(endpoint, token, api):
            if endpoint.endswith("/branches?per_page=100"):
                return (
                    [{"name": "main", "commit": {"sha": "a" * 40}, "protected": True}],
                    True,
                    1,
                )
            return ([], True, 1)

        with (
            patch.object(inventory, "_paginate", side_effect=fake_paginate),
            patch.object(inventory, "_workflow_runs", return_value=([], True, 1)),
        ):
            result = inventory.collect(
                "a/b",
                "token",
                "https://api.test",
                90,
                source_commit_sha="b" * 40,
                source_head_sha="c" * 40,
                source_tree_sha="d" * 40,
            )
        self.assertEqual(result["schema_version"], "1.1.0")
        self.assertEqual(result["source_commit_sha"], "b" * 40)
        self.assertEqual(result["source_head_sha"], "c" * 40)
        self.assertEqual(result["source_tree_sha"], "d" * 40)

    def test_collect_filters_pull_requests_from_issue_endpoint(self):
        def fake_paginate(endpoint, token, api):
            if endpoint.endswith("/branches?per_page=100"):
                return (
                    [{"name": "main", "commit": {"sha": "a" * 40}, "protected": True}],
                    True,
                    1,
                )
            if endpoint.endswith("/pulls?state=open&per_page=100"):
                return (
                    [
                        {
                            "number": 7,
                            "title": "PR",
                            "head": {"ref": "fix", "sha": "b" * 40},
                            "base": {"ref": "main", "sha": "a" * 40},
                        }
                    ],
                    True,
                    1,
                )
            if endpoint.endswith("/issues?state=open&per_page=100"):
                return (
                    [
                        {"number": 8, "title": "Issue"},
                        {
                            "number": 9,
                            "title": "PR issue",
                            "pull_request": {"url": "x"},
                        },
                    ],
                    True,
                    1,
                )
            raise AssertionError(endpoint)

        runs = (
            [
                {
                    "id": 10,
                    "workflow_id": 5,
                    "name": "CI",
                    "status": "completed",
                    "conclusion": "failure",
                    "head_sha": "c" * 40,
                }
            ],
            True,
            1,
        )
        with (
            patch.object(inventory, "_paginate", side_effect=fake_paginate),
            patch.object(inventory, "_workflow_runs", return_value=runs),
        ):
            result = inventory.collect("a/b", "token", "https://api.test", 90)
        self.assertEqual(result["collection"]["branches"]["count"], 1)
        self.assertEqual(result["collection"]["open_pull_requests"]["count"], 1)
        self.assertEqual([x["number"] for x in result["open_issues"]], [8])
        self.assertEqual(result["workflow_runs"][0]["conclusion"], "failure")
        self.assertFalse(result["safety"]["mutations_performed"])
        self.assertNotIn("body", result["open_pull_requests"][0])


if __name__ == "__main__":
    unittest.main()
