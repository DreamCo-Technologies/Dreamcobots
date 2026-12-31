import json
from unittest.mock import patch

from tools import repository_health_audit as audit


class FakeResponse:
    def __init__(self, items, link=""):
        self.body = json.dumps(items).encode("utf-8")
        self.headers = {"Link": link}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.body


def make_pr(number, draft=False):
    return {
        "number": number,
        "title": f"PR {number}",
        "draft": draft,
        "html_url": f"https://github.com/owner/repo/pull/{number}",
        "updated_at": "2026-12-26T00:00:00Z",
        "head": {"sha": f"{number:040x}"},
        "mergeable": None,
        "mergeable_state": "unknown",
    }


def test_github_open_prs_paginates_past_the_first_hundred():
    first_page = [make_pr(number, draft=number % 2 == 0) for number in range(1, 101)]
    second_page = [make_pr(number, draft=number % 2 == 0) for number in range(101, 115)]
    next_link = (
        "<https://api.github.com/repos/owner/repo/pulls?"
        'state=open&per_page=100&page=2>; rel="next"'
    )
    responses = [FakeResponse(first_page, next_link), FakeResponse(second_page)]

    with (
        patch.object(audit, "TOKEN", "local"),
        patch.object(audit, "REPO", "owner/repo"),
        patch.object(audit.urllib.request, "urlopen", side_effect=responses) as urlopen,
    ):
        result = audit.github_open_prs()

    assert result["available"] is True
    assert result["count"] == 114
    assert result["pages_fetched"] == 2
    assert result["truncated"] is False
    assert [item["number"] for item in result["items"]] == list(range(1, 115))
    assert urlopen.call_count == 2


def test_github_open_prs_deduplicates_items_returned_on_adjacent_pages():
    first_page = [make_pr(number) for number in range(1, 101)]
    second_page = [make_pr(100), make_pr(101)]
    next_link = (
        "<https://api.github.com/repos/owner/repo/pulls?"
        'state=open&per_page=100&page=2>; rel="next"'
    )
    responses = [FakeResponse(first_page, next_link), FakeResponse(second_page)]

    with (
        patch.object(audit, "TOKEN", "local"),
        patch.object(audit, "REPO", "owner/repo"),
        patch.object(audit.urllib.request, "urlopen", side_effect=responses),
    ):
        result = audit.github_open_prs()

    assert result["available"] is True
    assert result["count"] == 101
    assert result["coverage"] == "partial"
    assert result["pages_fetched"] == 2
    assert result["truncated"] is True
    assert [item["number"] for item in result["items"]] == list(range(1, 102))
    assert "duplicate PR rows" in result["reason"]


def test_github_open_prs_stops_at_the_safe_page_limit_and_marks_incomplete():
    responses = [
        FakeResponse(
            [make_pr(number + page * 100) for number in range(1, 101)],
            (
                f"<https://api.github.com/repos/owner/repo/pulls?"
                f'state=open&per_page=100&page={page + 1}>; rel="next"'
            ),
        )
        for page in range(1, 21)
    ]

    with (
        patch.object(audit, "TOKEN", "local"),
        patch.object(audit, "REPO", "owner/repo"),
        patch.object(audit.urllib.request, "urlopen", side_effect=responses) as urlopen,
    ):
        result = audit.github_open_prs()

    assert result["available"] is True
    assert result["pages_fetched"] == 20
    assert result["count"] == 2000
    assert result["truncated"] is True
    assert urlopen.call_count == 20
