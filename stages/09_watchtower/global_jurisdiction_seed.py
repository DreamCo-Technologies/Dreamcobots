"""Normalize the official UN M49 country-or-area table into discovery seeds.

M49 is a statistical geography reference. These records do not establish sovereignty,
recognition, government authority, program eligibility or service availability.
"""
from __future__ import annotations

from datetime import date
from html.parser import HTMLParser
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any, Iterable

M49_URL = "https://unstats.un.org/unsd/methodology/m49/overview/"
M49_RE = re.compile(r"^\d{3}$")
ISO2_RE = re.compile(r"^[A-Z]{2}$")
ISO3_RE = re.compile(r"^[A-Z]{3}$")


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _code(value: Any, pattern: re.Pattern[str], field: str, *, optional: bool = False) -> str | None:
    text = _clean(value).upper()
    if not text and optional:
        return None
    if not pattern.fullmatch(text):
        raise ValueError(f"{field} must match {pattern.pattern}")
    return text


def normalize_m49_rows(
    rows: Iterable[dict[str, Any]],
    *,
    source_checked_on: date | None = None,
) -> list[dict[str, Any]]:
    """Convert extracted English M49 table rows into stable statistical seed records."""
    if isinstance(rows, (str, bytes, dict)):
        raise ValueError("rows must be an iterable of M49 row objects")
    rows = list(rows)
    if not rows:
        raise ValueError("M49 rows cannot be empty")
    checked_on = (source_checked_on or date.today()).isoformat()
    normalized: list[dict[str, Any]] = []
    seen_m49: set[str] = set()
    seen_iso3: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"row {index} must be an object")
        name = _clean(row.get("Country or Area") or row.get("country_or_area_name"))
        raw_m49 = row.get("M49 Code") or row.get("m49_code")
        if not name or raw_m49 is None:
            raise ValueError(f"row {index} requires a country/area name and M49 code")
        m49 = _code(str(raw_m49).zfill(3), M49_RE, "m49_code")
        if m49 in seen_m49:
            raise ValueError(f"duplicate M49 code: {m49}")
        seen_m49.add(m49)
        iso2 = _code(row.get("ISO-alpha2 Code") or row.get("iso_alpha2"), ISO2_RE, "iso_alpha2", optional=True)
        iso3 = _code(row.get("ISO-alpha3 Code") or row.get("iso_alpha3"), ISO3_RE, "iso_alpha3", optional=True)
        if iso3 and iso3 in seen_iso3:
            raise ValueError(f"duplicate ISO alpha-3 code: {iso3}")
        if iso3:
            seen_iso3.add(iso3)
        normalized.append({
            "jurisdiction_id": f"M49-{m49}",
            "jurisdiction_type": "statistical_seed",
            "m49_record_kind": _clean(row.get("record_kind")) if _clean(row.get("record_kind")) in {"country_or_area", "statistical_region"} else "unclassified",
            "country_or_area_name": name,
            "m49_code": m49,
            "iso_alpha2": iso2,
            "iso_alpha3": iso3,
            "region_code": _clean(row.get("Region Code") or row.get("region_code")) or None,
            "region_name": _clean(row.get("Region Name") or row.get("region_name")) or None,
            "subregion_code": _clean(row.get("Sub-region Code") or row.get("subregion_code")) or None,
            "subregion_name": _clean(row.get("Sub-region Name") or row.get("subregion_name")) or None,
            "intermediate_region_code": _clean(row.get("Intermediate Region Code") or row.get("intermediate_region_code")) or None,
            "intermediate_region_name": _clean(row.get("Intermediate Region Name") or row.get("intermediate_region_name")) or None,
            "seed_source": M49_URL,
            "source_checked_on": checked_on,
            "seed_status": "statistical_seed_only",
            "sovereignty_or_recognition_determined": False,
            "government_portal_status": "not_discovered",
            "local_authority_directory_status": "not_discovered",
            "service_coverage_status": "not_discovered",
            "statistical_groupings": sorted(
                grouping for field, grouping in (
                    ("Least Developed Countries (LDC)", "LDC"),
                    ("Land Locked Developing Countries (LLDC)", "LLDC"),
                    ("Small Island Developing States (SIDS)", "SIDS"),
                ) if _clean(row.get(field)).casefold() == "x"
            ),
        })
    if not normalized:
        raise ValueError("M49 input contained no country-or-area records")
    return normalized


def validate_m49_seed(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate stored M49 seeds without interpreting political status."""
    items = list(records)
    if not items:
        raise ValueError("M49 seed cannot be empty")
    seen: set[str] = set()
    for row in items:
        if not isinstance(row, dict):
            raise ValueError("M49 seed records must be objects")
        code = _code(row.get("m49_code"), M49_RE, "m49_code")
        if code in seen:
            raise ValueError(f"duplicate M49 code: {code}")
        seen.add(code)
        if row.get("jurisdiction_id") != f"M49-{code}":
            raise ValueError("jurisdiction_id must be derived from the exact M49 code")
        if row.get("jurisdiction_type") != "statistical_seed":
            raise ValueError("M49 records must remain statistical seeds until authority classification")
        if row.get("m49_record_kind") not in {"country_or_area", "statistical_region", "unclassified"}:
            raise ValueError("M49 record kind must be explicitly classified or unclassified")
        if row.get("sovereignty_or_recognition_determined") is not False:
            raise ValueError("M49 seed must not claim sovereignty or recognition determination")
        if row.get("government_portal_status") != "not_discovered":
            raise ValueError("M49 seed cannot imply a government portal was discovered")
        if row.get("service_coverage_status") != "not_discovered":
            raise ValueError("M49 seed cannot imply service coverage")
    return items


class _M49TableParser(HTMLParser):
    """Collect simple HTML tables without depending on a third-party parser."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._table_depth = 0
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "table":
            if self._table_depth == 0:
                self._table = []
            self._table_depth += 1
        elif self._table_depth and tag == "tr":
            self._row = []
        elif self._table_depth and tag in {"th", "td"}:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"th", "td"} and self._cell is not None:
            value = " ".join("".join(self._cell).split())
            if self._row is not None:
                self._row.append(value)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._table is not None:
                self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table_depth:
            self._table_depth -= 1
            if self._table_depth == 0 and self._table is not None:
                self.tables.append(self._table)
                self._table = None
                self._row = None
                self._cell = None


def parse_m49_overview_html(
    html: str, *, source_checked_on: date | None = None
) -> list[dict[str, Any]]:
    """Extract the English M49 overview table and normalize its country/area rows."""
    if not isinstance(html, str) or not html.strip():
        raise ValueError("M49 HTML document is empty")
    parser = _M49TableParser()
    parser.feed(html)
    expected = [
        "global code", "global name", "region code", "region name",
        "sub-region code", "sub-region name", "intermediate region code",
        "intermediate region name", "country or area", "m49 code",
        "iso-alpha2 code", "iso-alpha3 code",
        "least developed countries (ldc)", "land locked developing countries (lldc)",
        "small island developing states (sids)",
    ]
    for table in parser.tables:
        if not table:
            continue
        header = [cell.strip().casefold() for cell in table[0]]
        if header[:len(expected)] != expected:
            continue
        rows = []
        for cells in table[1:]:
            if len(cells) < 12:
                continue
            name = _clean(cells[8])
            code = _clean(cells[9])
            if not name or not code:
                continue
            rows.append({
                "Global Code": cells[0],
                "Global Name": cells[1],
                "Region Code": cells[2],
                "Region Name": cells[3],
                "Sub-region Code": cells[4],
                "Sub-region Name": cells[5],
                "Intermediate Region Code": cells[6],
                "Intermediate Region Name": cells[7],
                "Country or Area": name,
                "M49 Code": code,
                "ISO-alpha2 Code": cells[10],
                "ISO-alpha3 Code": cells[11],
                "Least Developed Countries (LDC)": cells[12] if len(cells) > 12 else "",
                "Land Locked Developing Countries (LLDC)": cells[13] if len(cells) > 13 else "",
                "Small Island Developing States (SIDS)": cells[14] if len(cells) > 14 else "",
                "record_kind": "country_or_area",
            })
        return normalize_m49_rows(rows, source_checked_on=source_checked_on)
    raise ValueError("official M49 overview country/area table was not found")


class _RejectM49Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "M49 source redirects are refused", headers, fp)


def fetch_m49_overview_seed(
    *,
    timeout_seconds: float = 15,
    max_bytes: int = 2_000_000,
    source_checked_on: date | None = None,
    opener: Any | None = None,
) -> list[dict[str, Any]]:
    """Fetch and normalize the fixed official UN M49 overview URL, failing closed."""
    if not 1 <= timeout_seconds <= 30:
        raise ValueError("timeout_seconds must be between 1 and 30")
    if not 1024 <= max_bytes <= 5_000_000:
        raise ValueError("max_bytes must be between 1024 and 5000000")
    request = Request(
        M49_URL,
        headers={
            "User-Agent": "DreamCo-Global-Jurisdiction-Seed/1.0",
            "Accept": "text/html",
        },
    )
    client = opener or build_opener(_RejectM49Redirects())
    try:
        with client.open(request, timeout=timeout_seconds) as response:
            final = urlparse(response.geturl())
            if final.scheme != "https" or final.hostname != "unstats.un.org" or final.username or final.password:
                raise ValueError("M49 source resolved outside the official HTTPS host")
            content_type = response.headers.get_content_type()
            if content_type != "text/html":
                raise ValueError("M49 source did not return HTML")
            payload = response.read(max_bytes + 1)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"official M49 source fetch failed: {type(exc).__name__}") from exc
    if len(payload) > max_bytes:
        raise ValueError("M49 source exceeded the configured response-size limit")
    html = payload.decode("utf-8", errors="strict")
    return parse_m49_overview_html(html, source_checked_on=source_checked_on)
