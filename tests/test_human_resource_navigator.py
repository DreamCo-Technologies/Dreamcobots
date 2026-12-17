from pathlib import Path

import pytest

from buddy.resources.human_resource_navigator import (
    discover_resources,
    load_source_catalog,
)


ROOT = Path(__file__).resolve().parents[1]


def test_canonical_registry_loads_unique_https_sources():
    rows = load_source_catalog(
        ROOT / "config/watchtower/civic-opportunity-sources.json"
    )
    assert len(rows) >= 15
    assert len({row["source_id"] for row in rows}) == len(rows)
    assert all(row["url"].startswith("https://") for row in rows)


def test_wisconsin_workforce_search_is_scoped_and_not_live_claim():
    result = discover_resources(
        need="employment",
        state_code="WI",
    )
    assert result["matched_sources"]
    assert all(
        row.get("state_code") in (None, "WI")
        for row in result["matched_sources"]
    )
    assert result["no_application_submitted"] is True
    assert result["coverage_claim"].startswith("curated leads only")


def test_bad_inputs_rejected():
    with pytest.raises(ValueError):
        discover_resources(need="x")
    with pytest.raises(ValueError):
        discover_resources(need="housing", state_code="Wisconsin")
    with pytest.raises(ValueError):
        discover_resources(need="housing", limit=101)


def test_natural_language_rent_request_routes_to_housing_sources():
    result = discover_resources(
        need="I need help paying rent",
        state_code="WI",
    )
    assert result["matched_sources"]
    assert all(
        row["lane"] in {
            "public_benefits",
            "community_support",
            "housing_finance",
        }
        for row in result["matched_sources"]
    )
