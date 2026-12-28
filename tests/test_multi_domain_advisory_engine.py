import pytest

from buddy.advisory.multi_domain_advisory_engine import (
    BuddyMultiDomainAdvisoryEngine,
)


def test_all_domains_have_disclosures_resources_and_human_review():
    rows = BuddyMultiDomainAdvisoryEngine().list_all_domains()
    assert {row["domain"] for row in rows} == {
        "legal",
        "consulting",
        "broker",
        "mentor",
        "teacher",
    }
    for row in rows:
        assert row["disclosure"]
        assert row["prohibited"]
        assert row["review"]
        assert len(row["resources"]) >= 3
        assert all(
            resource["url"].startswith("https://")
            for resource in row["resources"]
        )


def test_legal_session_is_disclosed_and_performs_no_external_action():
    result = BuddyMultiDomainAdvisoryEngine().execute_advisory_session(
        domain="legal",
        objective="Prepare a mutual NDA draft",
        jurisdiction="Janesville, Wisconsin",
    )
    assert "not a lawyer" in result["mandatory_disclosure"]
    assert "PREPEND the mandatory disclosure verbatim" in result[
        "system_prompt_enforcement"
    ]
    assert result["approval_required_before_external_action"] is True
    assert result["external_action_performed"] is False
    assert result["structured_workflow"]


def test_broker_discloses_transaction_based_compensation_boundary():
    result = BuddyMultiDomainAdvisoryEngine().execute_advisory_session(
        domain="broker",
        objective="Prepare commercial property due diligence",
    )
    assert "not a licensed" in result["mandatory_disclosure"]
    assert any(
        "transaction-based compensation" in item
        for item in result["prohibited_acts"]
    )


def test_invalid_domain_objective_and_level_fail_closed():
    engine = BuddyMultiDomainAdvisoryEngine()
    with pytest.raises(ValueError):
        engine.execute_advisory_session(
            domain="surgeon",
            objective="Perform surgery",
        )
    with pytest.raises(ValueError):
        engine.execute_advisory_session(
            domain="legal",
            objective="x",
        )
    with pytest.raises(ValueError):
        engine.execute_advisory_session(
            domain="teacher",
            objective="Teach",
            skill_level="expert",
        )
