import unittest
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from tools.github_issue_snapshot import IssueSnapshotError, fetch_open_issues

REPO = "DreamCo-Technologies/Dreamcobots"


def row(number, **extra):
    return {"number": number, "state": "open", **extra}


class SnapshotTests(unittest.TestCase):
    @patch("tools.github_issue_snapshot._page")
    def test_all_pages_and_ignore_pr_rows(self, page):
        page.side_effect = [
            [row(i) for i in range(1, 101)],
            [row(101, pull_request={"url": "example"}), row(102)],
        ]
        self.assertEqual(len(fetch_open_issues(REPO, "fixture-token")), 101)
        self.assertEqual(page.call_count, 2)

    @patch("tools.github_issue_snapshot._page")
    def test_duplicate_and_incomplete_page_never_returns_partial(self, page):
        page.side_effect = [[row(i) for i in range(1, 101)], [row(100)]]
        with self.assertRaises(IssueSnapshotError):
            fetch_open_issues(REPO, "fixture-token")

    @patch("tools.github_issue_snapshot.time.sleep")
    @patch("tools.github_issue_snapshot.urlopen")
    def test_retry_short_rate_limit_then_succeed(self, open_url, sleep):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = (
            b'[{"number":1,"state":"open"}]'
        )
        open_url.side_effect = [
            HTTPError(
                "https://api.github.com",
                429,
                "limited",
                {"Retry-After": "3"},
                BytesIO(),
            ),
            response,
        ]
        self.assertEqual(len(fetch_open_issues(REPO, "fixture-token")), 1)
        sleep.assert_called_once_with(3.0)

    @patch("tools.github_issue_snapshot.time.sleep")
    @patch("tools.github_issue_snapshot.urlopen")
    def test_long_quota_reset_and_permission_failure_fail_closed(self, open_url, sleep):
        for headers in ({"Retry-After": "600"}, {}):
            open_url.side_effect = HTTPError(
                "https://api.github.com", 403, "denied", headers, BytesIO()
            )
            with self.assertRaises(IssueSnapshotError):
                fetch_open_issues(REPO, "fixture-token")
        sleep.assert_not_called()
