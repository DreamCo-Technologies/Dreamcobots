"""Read-only Grants.gov public search adapter.

Uses the documented unauthenticated search2 endpoint. No application or write API
is called. Instantiate only behind AuthorizedSourceIngestor's per-source approval gate.
"""
from __future__ import annotations
import json
from typing import Any, Callable
from urllib import request as urllib_request
from urllib.error import URLError
from urllib.parse import urlparse

ENDPOINT = "https://api.grants.gov/v1/api/search2"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024

class _SameHostRedirectHandler(urllib_request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlparse(newurl)
        if parsed.scheme != "https" or parsed.hostname != "api.grants.gov":
            raise URLError("Grants.gov API redirect left the approved API host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

class GrantsGovSearchAdapter:
    """Search public federal grant notices; returns normalized source observations."""
    def __init__(self, keyword: str, *, rows: int = 50, start_record: int = 0,
                 statuses: tuple[str, ...] = ("posted", "forecasted"),
                 timeout_seconds: float = 15.0,
                 post_json: Callable[[str, dict[str, Any], float], bytes] | None = None):
        if not isinstance(keyword, str) or not keyword.strip() or len(keyword) > 200:
            raise ValueError("A non-empty Grants.gov keyword up to 200 characters is required")
        if isinstance(rows, bool) or not isinstance(rows, int) or not 1 <= rows <= 100:
            raise ValueError("rows must be an integer between 1 and 100")
        if isinstance(start_record, bool) or not isinstance(start_record, int) or start_record < 0:
            raise ValueError("start_record must be a non-negative integer")
        allowed = {"posted", "forecasted"}
        if not statuses or any(status not in allowed for status in statuses):
            raise ValueError("Only posted and forecasted opportunity statuses are supported")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not 1 <= timeout_seconds <= 60:
            raise ValueError("timeout_seconds must be between 1 and 60")
        self.keyword = keyword.strip()
        self.rows = rows
        self.start_record = start_record
        self.statuses = tuple(statuses)
        self.timeout_seconds = float(timeout_seconds)
        self.post_json = post_json

    def _request(self) -> bytes:
        body = {"rows": self.rows, "keyword": self.keyword,
                "oppStatuses": "|".join(self.statuses),
                "startRecordNum": self.start_record, "resultType": "json"}
        if self.post_json is not None:
            raw = self.post_json(ENDPOINT, body, self.timeout_seconds)
        else:
            request = urllib_request.Request(
                ENDPOINT, data=json.dumps(body, separators=(",", ":")).encode("utf-8"),
                headers={"Content-Type": "application/json", "Accept": "application/json",
                         "User-Agent": "DreamCo-Watchtower/1.0"}, method="POST")
            opener = urllib_request.build_opener(_SameHostRedirectHandler())
            with opener.open(request, timeout=self.timeout_seconds) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Grants.gov response must be bytes no larger than 2 MiB")
        return raw

    def __call__(self, source) -> list[dict[str, str]]:
        if source.source_id != "grants-search" or source.lane != "grants_and_funding":
            raise ValueError("Grants.gov adapter may only serve the curated grants-search source")
        try:
            payload = json.loads(self._request().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Grants.gov returned an invalid JSON response") from exc
        if not isinstance(payload, dict) or payload.get("errorcode") != 0:
            raise ValueError("Grants.gov search API reported an unsuccessful response")
        data = payload.get("data")
        hits = data.get("oppHits") if isinstance(data, dict) else None
        if not isinstance(hits, list):
            raise ValueError("Grants.gov response is missing data.oppHits")
        results = []
        for hit in hits:
            if not isinstance(hit, dict):
                continue
            opportunity_id, title = hit.get("id"), hit.get("title")
            if opportunity_id is None or not str(opportunity_id).isdigit() or not isinstance(title, str) or not title.strip():
                continue
            number, agency = hit.get("number", ""), hit.get("agencyName", "")
            status, close_date = hit.get("oppStatus", ""), hit.get("closeDate", "")
            summary = "; ".join(value for value in (
                f"Opportunity number: {number}" if number else "",
                f"Agency: {agency}" if agency else "",
                f"Status: {status}" if status else "",
                f"Closing date: {close_date}" if close_date else "") if value)
            results.append({"external_id": str(opportunity_id), "title": title.strip(),
                            "summary": summary,
                            "url": f"https://www.grants.gov/search-results-detail/{opportunity_id}"})
        return results
