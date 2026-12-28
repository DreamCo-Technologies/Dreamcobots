"""Evidence-based 211 local coverage registry.

211 is decentralized. This module reports only explicitly catalogued county coverage
and never extrapolates a provider's service area to neighboring jurisdictions.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Mapping
from urllib.parse import urlparse


def _https(url: Any) -> bool:
    parsed = urlparse(url if isinstance(url, str) else "")
    return parsed.scheme == "https" and bool(parsed.netloc) and not parsed.username and not parsed.password


def validate_211_registry(registry: Mapping[str, Any]) -> list[dict[str, Any]]:
    if registry.get("schema") != "dreamco.buddy.211_coverage_registry.v1":
        raise ValueError("unsupported 211 coverage registry schema")
    operators = registry.get("operators")
    if not isinstance(operators, list):
        raise ValueError("operators must be a list")
    seen: set[str] = set()
    for operator in operators:
        if not isinstance(operator, dict):
            raise ValueError("each operator must be an object")
        operator_id = operator.get("operator_id")
        if not isinstance(operator_id, str) or not operator_id.strip() or operator_id in seen:
            raise ValueError("operator_id must be unique and non-empty")
        seen.add(operator_id)
        if not operator.get("name") or not _https(operator.get("official_url")):
            raise ValueError(f"{operator_id}: name and official HTTPS URL are required")
        areas = operator.get("coverage_areas")
        if not isinstance(areas, list) or not areas:
            raise ValueError(f"{operator_id}: at least one explicit coverage area is required")
        for area in areas:
            if not isinstance(area, dict):
                raise ValueError(f"{operator_id}: coverage areas must be objects")
            state = area.get("state_code")
            county = area.get("county_name")
            if not isinstance(state, str) or len(state) != 2 or not state.isalpha():
                raise ValueError(f"{operator_id}: each area requires a two-letter state_code")
            if not isinstance(county, str) or not county.strip():
                raise ValueError(f"{operator_id}: each area requires an explicit county_name")
            if area.get("coverage_status") not in {"verified", "partial", "unverified"}:
                raise ValueError(f"{operator_id}: invalid coverage_status")
            if not _https(area.get("verification_source_url")):
                raise ValueError(f"{operator_id}: each area requires an HTTPS verification source")
            if not isinstance(area.get("service_categories", []), list):
                raise ValueError(f"{operator_id}: service_categories must be a list")
    return operators


def _county_lookup_key(value: str) -> str:
    """Normalize a county label without broadening geographic coverage."""
    normalized = " ".join(value.strip().casefold().split())
    return normalized[:-7].strip() if normalized.endswith(" county") else normalized


def report_211_coverage(
    registry: Mapping[str, Any],
    *,
    state_code: str,
    county_name: str,
    required_categories: list[str] | None = None,
    as_of: date | None = None,
    max_age_days: int = 30,
) -> dict[str, Any]:
    """Return a narrow, county-specific coverage report with explicit freshness."""
    if not isinstance(state_code, str) or len(state_code.strip()) != 2 or not state_code.strip().isalpha():
        raise ValueError("state_code must be a two-letter code")
    if not isinstance(county_name, str) or not county_name.strip():
        raise ValueError("county_name is required")
    if max_age_days < 0:
        raise ValueError("max_age_days cannot be negative")
    operators = validate_211_registry(registry)
    target_state = state_code.strip().upper()
    target_county = _county_lookup_key(county_name)
    today = as_of or date.today()
    required = {str(x).strip().casefold() for x in (required_categories or []) if str(x).strip()}

    matched: list[dict[str, Any]] = []
    for operator in operators:
        for area in operator["coverage_areas"]:
            if area["state_code"].upper() != target_state or _county_lookup_key(area["county_name"]) != target_county:
                continue
            raw_date = area.get("last_verified_at")
            freshness = "unknown"
            if isinstance(raw_date, str):
                try:
                    verified = date.fromisoformat(raw_date[:10])
                    age = (today - verified).days
                    freshness = "fresh" if 0 <= age <= max_age_days else ("future_or_invalid" if age < 0 else "stale")
                except ValueError:
                    freshness = "unknown"
            matched.append({
                "operator_id": operator["operator_id"],
                "name": operator["name"],
                "official_url": operator["official_url"],
                "verification_source_url": area["verification_source_url"],
                "coverage_status": area["coverage_status"],
                "freshness": freshness,
                "service_categories": sorted({
                    str(x).strip().casefold()
                    for x in area.get("service_categories", [])
                    if str(x).strip()
                }),
                "access_channels": sorted({
                    str(x).strip().casefold()
                    for x in operator.get("access_channels", [])
                    if str(x).strip()
                }),
                "public_contact": dict(operator.get("public_contact") or {}),
            })

    verified_fresh = [
        row for row in matched
        if row["coverage_status"] == "verified" and row["freshness"] == "fresh"
    ]
    covered = {category for row in verified_fresh for category in row["service_categories"]}
    missing = sorted(required - covered)
    if not matched:
        status = "not_catalogued_for_requested_county"
    elif not verified_fresh:
        status = "coverage_found_but_not_verified_and_fresh"
    elif not required:
        status = "verified_for_requested_county"
    elif missing:
        status = "verified_partial_for_requested_categories"
    else:
        status = "verified_for_requested_county_and_categories"

    return {
        "state_code": target_state,
        "county_name": county_name.strip(),
        "status": status,
        "operators": matched,
        "verified_fresh_operator_count": len(verified_fresh),
        "covered_service_categories": sorted(covered),
        "missing_requested_categories": missing,
        "requested_categories": sorted(required),
        "coverage_scope": "requested county and categories only",
        "nationwide_completeness_claim": False,
        "all_211_services_claim": False,
        "last_checked_on": today.isoformat(),
        "next_action": (
            "verify provider details and availability directly"
            if verified_fresh else
            "locate the responsible local 211 operator and verify its service area"
        ),
    }
