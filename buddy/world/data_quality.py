"""Reusable, deterministic quality checks for public economic observations.

The functions never impute values. They preserve missingness, record source
lineage, and classify observation age relative to an explicit reference year.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

FRESHNESS_THRESHOLDS_YEARS = {"fresh": 2, "aging": 5}


def assess_observation(
    value: Any,
    year: Any,
    *,
    source: str,
    source_url: str,
    as_of_year: int | None = None,
) -> dict[str, Any]:
    """Validate one numeric observation and report missingness and freshness."""
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source is required")
    if not isinstance(source_url, str):
        raise ValueError("source_url must be an HTTPS URL")
    parsed_url = urlsplit(source_url)
    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
        or parsed_url.username is not None
        or parsed_url.password is not None
    ):
        raise ValueError("source_url must be a valid HTTPS URL without embedded credentials")

    reference_year = as_of_year if as_of_year is not None else datetime.now(timezone.utc).year
    if (
        isinstance(reference_year, bool)
        or not isinstance(reference_year, int)
        or not 1900 <= reference_year <= 9999
    ):
        raise ValueError("as_of_year must be a valid four-digit year")

    normalized_year = None
    if year is not None:
        try:
            if isinstance(year, bool):
                raise ValueError
            normalized_year = int(str(year))
        except (TypeError, ValueError):
            normalized_year = None

    if value is None:
        value_status = "missing"
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        value_status = "invalid"
    else:
        try:
            value_status = "valid" if math.isfinite(float(value)) else "invalid"
        except (OverflowError, TypeError, ValueError):
            value_status = "invalid"

    year_status, age_years, freshness = "valid", None, "unknown"
    if normalized_year is None or not 1900 <= normalized_year <= reference_year:
        year_status = "missing" if year is None else "invalid"
    else:
        age_years = reference_year - normalized_year
        fresh_limit = FRESHNESS_THRESHOLDS_YEARS["fresh"]
        aging_limit = FRESHNESS_THRESHOLDS_YEARS["aging"]
        if age_years <= fresh_limit:
            freshness = "fresh"
        elif age_years <= aging_limit:
            freshness = "aging"
        else:
            freshness = "stale"

    if value_status == "invalid" or year_status == "invalid":
        status = "invalid"
    elif value_status == "missing" or year_status == "missing":
        status = "incomplete"
    else:
        status = "valid"

    return {
        "status": status,
        "value_status": value_status,
        "year_status": year_status,
        "freshness": freshness,
        "age_years": age_years,
        "source": source,
        "source_url": source_url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "imputed": False,
    }


def summarize_observation_quality(
    observations: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Summarize per-indicator quality without hiding missing or invalid rows."""
    statuses = [
        item.get("quality", {}).get("status", "invalid")
        for item in observations.values()
    ]
    total = len(statuses)
    valid = statuses.count("valid")
    incomplete = statuses.count("incomplete")
    invalid = statuses.count("invalid")
    contains_stale = any(
        item.get("quality", {}).get("freshness") == "stale"
        for item in observations.values()
    )
    return {
        "total": total,
        "valid": valid,
        "incomplete": incomplete,
        "invalid": invalid,
        "completeness_pct": round(valid / total * 100, 2) if total else 0.0,
        "contains_stale_observations": contains_stale,
        "imputation_count": 0,
    }
