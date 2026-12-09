"""Normalize the official UN M49 country-or-area table into discovery seeds.

M49 is a statistical geography reference. These records do not establish sovereignty,
recognition, government authority, program eligibility or service availability.
"""
from __future__ import annotations

from datetime import date
import re
from typing import Any, Iterable

M49_URL = "https://unstats.un.org/unsd/methodology/m49/"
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
