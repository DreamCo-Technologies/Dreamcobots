"""Bounded, read-only GitHub issue inventory; never publish partial results."""

from __future__ import annotations

import json
import re
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from tools.buddy_complaint_intake import MAX_ISSUES

PAGE_SIZE = 100
MAX_PAGES = 80
MAX_RETRY_WAIT = 120


class IssueSnapshotError(RuntimeError):
    """Inventory is incomplete and must not feed downstream classification."""


def _retry_delay(exc: HTTPError) -> float | None:
    headers = exc.headers or {}
    remaining = headers.get("X-RateLimit-Remaining")
    retry_after = headers.get("Retry-After")
    if exc.code != 429 and not (exc.code == 403 and (remaining == "0" or retry_after)):
        return None
    # Primary and secondary limits may both apply; respect the later deadline.
    try:
        delay = float(retry_after) if retry_after is not None else 60.0
        if remaining == "0":
            reset = headers.get("X-RateLimit-Reset")
            if reset is None:
                return None
            delay = max(
                delay if retry_after is not None else 1.0,
                float(reset) - time.time() + 1,
            )
    except (ValueError, TypeError):
        return None
    return delay if 0 < delay <= MAX_RETRY_WAIT else None


def _page(request: Request, deadline: float) -> list[dict[str, Any]]:
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise IssueSnapshotError(
                "Issue snapshot time budget exhausted; no complete report"
            )
        try:
            with urlopen(request, timeout=min(20, remaining)) as response:
                payload = json.loads(response.read())
        except HTTPError as exc:
            delay = _retry_delay(exc)
            if (
                delay is not None
                and attempt < 2
                and time.monotonic() + delay < deadline
            ):
                time.sleep(delay)
                continue
            raise IssueSnapshotError(
                f"Issue snapshot incomplete: GitHub HTTP {exc.code}; quota or access unavailable"
            ) from None
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise IssueSnapshotError(
                f"Issue snapshot incomplete: {type(exc).__name__}"
            ) from None
        if not isinstance(payload, list) or any(
            not isinstance(item, dict) for item in payload
        ):
            raise IssueSnapshotError(
                "Unexpected issue inventory page; refusing partial report"
            )
        return payload
    raise IssueSnapshotError("Issue snapshot retry budget exhausted")


def fetch_open_issues(repo: str, token: str) -> list[dict[str, Any]]:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not token:
        raise IssueSnapshotError("GitHub repository and authorized token required")
    deadline = time.monotonic() + 240
    seen: set[int] = set()
    issues: list[dict[str, Any]] = []
    for page in range(1, MAX_PAGES + 1):
        request = Request(
            f"https://api.github.com/repos/{repo}/issues?state=open&sort=created&direction=asc&per_page={PAGE_SIZE}&page={page}",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "DreamCo-Complaint-Intake",
            },
        )
        rows = _page(request, deadline)
        for item in rows:
            number = item.get("number")
            if (
                type(number) is not int
                or number <= 0
                or number in seen
                or item.get("state") != "open"
            ):
                raise IssueSnapshotError(
                    "Issue inventory changed or contains an invalid row; refusing partial report"
                )
            seen.add(number)
            if "pull_request" not in item:
                issues.append(item)
                if len(issues) > MAX_ISSUES:
                    raise IssueSnapshotError(
                        "Issue inventory exceeds intake capacity; refusing partial report"
                    )
        if len(rows) < PAGE_SIZE:
            return issues
    raise IssueSnapshotError(
        "Issue inventory page limit reached; refusing partial report"
    )
