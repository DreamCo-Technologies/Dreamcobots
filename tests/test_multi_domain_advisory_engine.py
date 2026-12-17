import pytest
from buddy.advisory.multi_domain_advisory_engine import BuddyMultiDomainAdvisoryEngine

def test_all_domains_have_disclosures_resources_and_human_review():
    rows=BuddyMultiDomainAdvisoryEngine().list_all_domains()
    assert {x["domain"] for x in rows}=={"legal","consulting","broker","mentor","teacher"}
    for row in rows:
        assert row["disclosure"] and row["prohibited"] and row["review"]
        assert len(row["resources"])>=3 and all(x["url"].startswith("https://") for x in row["resources"])
def test_legal_session_is_disclosed_and_performs_no_external_action():
    row=BuddyMultiDomainAdvisoryEngine().execute_advisory_session(domain="legal",objective="Prepare a mutual NDA draft",jurisdiction="Janesville, Wisconsin")
    assert "not a lawyer" in row["mandatory_disclosure"]
    assert row["approval_required_before_external_action"] is True and row["external_action_performed"] is False
    assert row["structured_workflow"]
def test_broker_discloses_transaction_based_compensation_boundary():
    row=BuddyMultiDomainAdvisoryEngine().execute_advisory_session(domain="broker",objective="Prepare commercial property due diligence")
    assert "not a licensed" in row["mandatory_disclosure"]
    assert any("transaction-based compensation" in x for x in row["prohibited_acts"])
def test_invalid_domain_objective_and_level_fail_closed():
    engine=BuddyMultiDomainAdvisoryEngine()
    with pytest.raises(ValueError): engine.execute_advisory_session(domain="surgeon",objective="Perform surgery")
    with pytest.raises(ValueError): engine.execute_advisory_session(domain="legal",objective="x")
    with pytest.raises(ValueError): engine.execute_advisory_session(domain="teacher",objective="Teach",skill_level="expert")
