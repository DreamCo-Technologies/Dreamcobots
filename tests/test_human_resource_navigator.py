from pathlib import Path

import pytest

from buddy.resources.human_resource_navigator import (
    COMMON_ADAPTERS,
    DOMAIN_ADAPTERS,
    DOMAIN_LANES,
    discover_resources,
    load_211_adapters,
    load_source_catalog,
)

ROOT = Path(__file__).resolve().parents[1]


def test_canonical_registry_loads_unique_https_sources():
    rows = load_source_catalog(
        ROOT / "config/watchtower/civic-opportunity-sources.json"
    )
    assert len(rows) >= 83
    source_ids = {row["source_id"] for row in rows}
    assert len(source_ids) == len(rows)
    assert {
        "wedc-programs-directory",
        "wi-dehcr-assistance",
        "wi-rock-2026-community-resource-directory",
        "lsc-legal-aid-directory",
        "wi-courts-self-help-center",
        "wi-law-library-legal-assistance",
        "sec-regulation-crowdfunding",
        "investor-gov-professional-check",
        "finra-brokercheck",
        "sec-adviser-iapd",
        "samhsa-mental-health-helplines",
        "healthcare-gov-marketplace",
        "wi-badgercare-plus",
    } <= source_ids
    assert all(row["url"].startswith("https://") for row in rows)


def test_wisconsin_workforce_search_is_scoped_and_not_live_claim():
    result = discover_resources(
        need="employment",
        state_code="WI",
    )
    assert result["matched_sources"]
    assert all(
        row.get("state_code") in (None, "WI") for row in result["matched_sources"]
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
        row["lane"]
        in {
            "public_benefits",
            "community_support",
            "grants_and_funding",
        }
        for row in result["matched_sources"]
    )


def test_211_adapter_registry_exposes_handoffs_without_claiming_live_coverage():
    adapters = load_211_adapters()
    by_id = {adapter["id"]: adapter for adapter in adapters}
    assert "united_way_211" in by_id
    assert "211_local_operator_catalogs" in by_id
    assert by_id["211_local_operator_catalogs"]["runtime_state"] == (
        "coverage_and_adapter_verification_required"
    )


def test_resource_search_returns_211_handoff_and_jurisdiction_context():
    result = discover_resources(
        need="I need help paying rent",
        state_code="WI",
        jurisdiction_label="Janesville, Rock County, Wisconsin",
    )
    adapter_ids = {adapter["id"] for adapter in result["discovery_adapters"]}
    assert "united_way_211" in adapter_ids
    assert "211_local_operator_catalogs" in adapter_ids
    assert result["jurisdiction_label"] == "Janesville, Rock County, Wisconsin"
    assert result["local_211_handoff_required"] is True
    assert result["international_coverage_status"] == "not_established"
    assert result["coverage_scope"].startswith("US-first")


def test_janesville_jurisdiction_includes_city_and_parent_county_sources():
    result = discover_resources(
        need="housing",
        state_code="WI",
        jurisdiction_id="US-WI-ROCK-JANESVILLE",
        jurisdiction_label="Janesville, Rock County, Wisconsin",
    )
    source_ids = {row["source_id"] for row in result["matched_sources"]}
    assert "wi-janesville-service-directory" in source_ids
    assert "wi-211-rock" in source_ids
    assert "wi-rock-dhs-resources" in source_ids


def test_limit_returns_ranked_relevant_leads_without_cross_state_leakage():
    params = {
        "need": "small business funding",
        "state_code": "WI",
        "jurisdiction_id": "US-WI-ROCK-JANESVILLE",
    }
    full = discover_resources(**params, limit=100)
    bounded = discover_resources(**params, limit=30)
    assert bounded["candidate_count"] == full["candidate_count"]
    assert bounded["matched_sources"] == full["matched_sources"][:30]
    assert bounded["matched_sources"] == discover_resources(**params)["matched_sources"]
    assert {
        "wedc-small-business",
        "wi-rock-community-funding",
        "sec-regulation-crowdfunding",
    } <= {row["source_id"] for row in bounded["matched_sources"]}
    assert all(
        row["availability"] == "not_live_verified"
        and row["eligibility_determined"] is False
        and row["verification_required"] is True
        for row in bounded["matched_sources"]
    )
    illinois = discover_resources(need="education", state_code="IL", limit=100)
    assert "wi-wioa" not in {row["source_id"] for row in illinois["matched_sources"]}
    assert all(
        row.get("state_code") in (None, "IL") for row in illinois["matched_sources"]
    )


def test_every_need_route_uses_real_unique_catalog_lanes():
    actual_lanes = {
        row["lane"]
        for row in load_source_catalog(
            ROOT / "config/watchtower/civic-opportunity-sources.json"
        )
    }
    for need, lanes in DOMAIN_LANES.items():
        assert lanes
        assert len(lanes) == len(set(lanes)), need
        assert set(lanes) <= actual_lanes, need


def test_education_and_housing_finance_find_real_official_sources():
    education = discover_resources(
        need="education",
        state_code="WI",
    )
    housing = discover_resources(
        need="housing finance",
        state_code="WI",
    )

    education_ids = {row["source_id"] for row in education["matched_sources"]}
    housing_ids = {row["source_id"] for row in housing["matched_sources"]}

    assert "studentaid" in education_ids
    assert "wi-wioa" in education_ids
    assert "hud-housing-counseling" in housing_ids
    assert "usda-rural-housing" in housing_ids


def test_current_wisconsin_funding_and_human_assistance_directories_are_indexed():
    business = discover_resources(
        need="small business funding",
        state_code="WI",
    )
    housing = discover_resources(
        need="housing",
        state_code="WI",
        jurisdiction_id="US-WI-ROCK-JANESVILLE",
    )

    business_ids = {row["source_id"] for row in business["matched_sources"]}
    housing_ids = {row["source_id"] for row in housing["matched_sources"]}

    assert "wedc-programs-directory" in business_ids
    assert "wedc-small-business" in business_ids
    assert "wi-dehcr-assistance" in housing_ids
    assert "wi-rock-2026-community-resource-directory" in housing_ids


def test_legal_aid_routes_to_national_and_wisconsin_official_directories():
    result = discover_resources(
        need="legal aid",
        state_code="WI",
        jurisdiction_id="US-WI-ROCK-JANESVILLE",
    )
    source_ids = {row["source_id"] for row in result["matched_sources"]}

    assert "lsc-legal-aid-directory" in source_ids
    assert "wi-courts-self-help-center" in source_ids
    assert "wi-law-library-legal-assistance" in source_ids


def test_non_us_discovery_only_returns_multicountry_sources():
    result = discover_resources(
        need="small business funding",
        country_code="CA",
    )
    assert result["country_code"] == "CA"
    assert result["local_211_handoff_required"] is False
    assert result["discovery_adapters"] == []
    assert (
        result["international_coverage_status"]
        == "multi_country_sources_only_country_specific_coverage_not_established"
    )
    assert result["matched_sources"]
    assert all(
        row.get("country_code") == "CA"
        or row.get("jurisdiction_id") == "MULTI"
        or "MULTI" in row.get("jurisdiction_ids", [])
        for row in result["matched_sources"]
    )
    source_ids = {row["source_id"] for row in result["matched_sources"]}
    assert "sba-funding" not in source_ids
    assert "wedc-small-business" not in source_ids


def test_every_supported_need_returns_at_least_one_curated_source():
    for need in DOMAIN_LANES:
        result = discover_resources(need=need)
        assert result["matched_sources"], need


def test_every_domain_adapter_is_present_in_the_211_adapter_registry():
    registered = {row["id"] for row in load_211_adapters()}
    referenced = set(COMMON_ADAPTERS)
    for adapter_ids in DOMAIN_ADAPTERS.values():
        referenced.update(adapter_ids)
    assert referenced <= registered


def test_investor_and_crowdfunding_paths_include_official_safety_sources():
    business = discover_resources(
        need="small business funding",
        state_code="WI",
    )
    credit = discover_resources(need="credit")

    business_ids = {row["source_id"] for row in business["matched_sources"]}
    credit_ids = {row["source_id"] for row in credit["matched_sources"]}

    assert "sec-regulation-crowdfunding" in business_ids
    assert "investor-gov-professional-check" in credit_ids
    assert "finra-brokercheck" in credit_ids
    assert "sec-adviser-iapd" in credit_ids


def test_healthcare_and_crisis_needs_surface_official_support():
    healthcare = discover_resources(
        need="healthcare",
        state_code="WI",
    )
    emergency = discover_resources(need="emergency")

    healthcare_ids = {row["source_id"] for row in healthcare["matched_sources"]}
    emergency_ids = {row["source_id"] for row in emergency["matched_sources"]}

    assert "healthcare-gov-marketplace" in healthcare_ids
    assert "wi-badgercare-plus" in healthcare_ids
    assert "samhsa-mental-health-helplines" in emergency_ids
