from buddy.world.data_quality import assess_observation, summarize_observation_quality


def test_observation_quality_preserves_source_and_classifies_freshness():
    result = assess_observation(
        123.5, "2025", source="World Bank Open Data",
        source_url="https://api.worldbank.org/v2/country/US/indicator/NY.GDP.PCAP.CD",
        as_of_year=2026,
    )
    assert result["status"] == "valid"
    assert result["freshness"] == "fresh"
    assert result["age_years"] == 1
    assert result["source"] == "World Bank Open Data"
    assert result["imputed"] is False


def test_missing_and_invalid_values_are_not_imputed():
    missing = assess_observation(
        None, None, source="World Bank Open Data",
        source_url="https://api.worldbank.org/v2/country/US/indicator/NY.GDP.PCAP.CD",
        as_of_year=2026,
    )
    invalid = assess_observation(
        float("nan"), "2024", source="World Bank Open Data",
        source_url="https://api.worldbank.org/v2/country/US/indicator/NY.GDP.PCAP.CD",
        as_of_year=2026,
    )
    assert missing["status"] == "incomplete"
    assert missing["freshness"] == "unknown"
    assert missing["imputed"] is False
    assert invalid["status"] == "invalid"
    assert invalid["value_status"] == "invalid"


def test_old_observation_is_explicitly_stale():
    result = assess_observation(
        10, "2018", source="World Bank Open Data",
        source_url="https://api.worldbank.org/v2/country/US/indicator/NY.GDP.PCAP.CD",
        as_of_year=2026,
    )
    assert result["freshness"] == "stale"
    assert result["age_years"] == 8


def test_quality_summary_reports_missingness_without_dropping_rows():
    rows = {
        "a": {"quality": {"status": "valid", "freshness": "fresh"}},
        "b": {"quality": {"status": "incomplete", "freshness": "unknown"}},
        "c": {"quality": {"status": "valid", "freshness": "stale"}},
    }
    summary = summarize_observation_quality(rows)
    assert summary == {
        "total": 3, "valid": 2, "incomplete": 1, "invalid": 0,
        "completeness_pct": 66.67, "contains_stale_observations": True,
        "imputation_count": 0,
    }



def test_empty_quality_summary_is_not_misreported_as_complete():
    summary = summarize_observation_quality({})
    assert summary["total"] == 0
    assert summary["completeness_pct"] == 0.0


def test_quality_validator_rejects_oversized_integer_and_credential_url():
    huge = assess_observation(
        1 << 20000, "2025", source="World Bank Open Data",
        source_url="https://api.worldbank.org/v2/country/US/indicator/NY.GDP.PCAP.CD",
        as_of_year=2026,
    )
    assert huge["status"] == "invalid"
    assert huge["value_status"] == "invalid"

    import pytest
    with pytest.raises(ValueError, match="valid HTTPS URL"):
        assess_observation(
            1, "2025", source="World Bank Open Data",
            source_url="https://user:password@example.test/data",
            as_of_year=2026,
        )
