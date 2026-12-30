"""Google Custom Search JSON API adapter with signed, scoped approval."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .permissions import ScopedResearchPermit, domain_allowed


class GoogleSearchError(RuntimeError):
    """Sanitized Google Search failure."""


class GoogleCustomSearchAdapter:
    ENDPOINT = "https://customsearch.googleapis.com/customsearch/v1"

    def __init__(
        self,
        api_key: str | None = None,
        cx_id: str | None = None,
        timeout_sec: float = 10.0,
        *,
        permit: ScopedResearchPermit | None = None,
        signing_key: str | None = None,
    ):
        self.api_key = api_key or os.environ.get("GOOGLE_SEARCH_API_KEY", "")
        self.cx_id = cx_id or os.environ.get("GOOGLE_SEARCH_CX", "")
        self.timeout_sec = float(timeout_sec)
        self.permit = permit
        self.signing_key = signing_key or os.environ.get(
            "BUDDY_WEB_RESEARCH_HMAC_KEY", ""
        )
        self._queries_used = 0
        if not self.api_key or not self.cx_id:
            raise OSError("Missing GOOGLE_SEARCH_API_KEY or GOOGLE_SEARCH_CX.")
        if not 1 <= self.timeout_sec <= 60:
            raise ValueError("timeout_sec must be between 1 and 60 seconds.")

    def search(self, query: str, max_results: int = 5) -> list[dict[str, str]]:
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise ValueError("query must contain 1 to 500 characters.")
        if self.permit is None or not self.permit.verify(self.signing_key):
            raise PermissionError(
                "A valid, unexpired signed research permit is required."
            )
        if not self.permit.authorizes(query):
            raise PermissionError("Research query is outside the approved topic scope.")
        if self._queries_used >= self.permit.max_queries:
            raise PermissionError("Research permit query limit has been reached.")
        if not isinstance(max_results, int) or isinstance(max_results, bool):
            raise TypeError("max_results must be an integer.")
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise ValueError("query must contain 1 to 500 characters.")
        num = max(1, min(10, max_results))
        params = urllib.parse.urlencode(
            {
                "key": self.api_key,
                "cx": self.cx_id,
                "q": query,
                "num": num,
                "safe": "active",
            }
        )
        request = urllib.request.Request(
            f"{self.ENDPOINT}?{params}",
            headers={
                "Accept": "application/json",
                "User-Agent": "DreamCo-Buddy-Research/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_sec) as response:
                payload: dict[str, Any] = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # Do not echo request URLs: they contain the API key.
            raise GoogleSearchError(
                f"Google Custom Search returned HTTP {exc.code}."
            ) from None
        except (
            urllib.error.URLError,
            TimeoutError,
            json.JSONDecodeError,
            UnicodeDecodeError,
        ):
            raise GoogleSearchError(
                "Google Custom Search request failed or returned invalid JSON."
            ) from None
        self._queries_used += 1
        results = []
        for item in payload.get("items", []):
            url = str(item.get("link", ""))
            if not domain_allowed(url, self.permit.allowed_domains):
                continue
            results.append(
                {
                    "title": str(item.get("title", "")),
                    "url": url,
                    "snippet": str(item.get("snippet", "")),
                }
            )
        return results
