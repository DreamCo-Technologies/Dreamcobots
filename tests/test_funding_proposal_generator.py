import pytest

from buddy.finance.proposal_generator import BuddyProposalGenerator


def test_grant_proposal_blocks_missing_facts_without_inventing_content():
    result = BuddyProposalGenerator().generate(
        "grant",
        {"organization_name": "DreamCo"},
    )
    assert result["status"] == "blocked_missing_required_facts"
    assert "program_name" in result["missing_fields"]
    assert result["markdown"] is None
    assert result["submission_performed"] is False


def test_grant_proposal_requires_budget_to_reconcile():
    facts = {
        "organization_name": "Example Org",
        "applicant_type": "nonprofit",
        "jurisdiction": "Wisconsin",
        "program_name": "Community Innovation Grant",
        "project_title": "Digital Skills Access",
        "problem_statement": "Applicant-supplied need statement.",
        "target_population": "Adult learners in Rock County",
        "activities": ["Deliver workshops", "Provide mentoring"],
        "outcomes": ["Train 50 learners"],
        "evaluation_method": "Pre/post skills assessment",
        "timeline": "12 months",
        "requested_amount_usd": 10000,
        "budget_items": [
            {
                "line_item": "Training",
                "amount_usd": 9000,
                "justification": "Applicant budget evidence",
            }
        ],
        "sustainability": "Applicant-supplied continuation plan",
        "evidence_refs": ["file:approved-project-budget"],
    }
    with pytest.raises(ValueError, match="budget item total"):
        BuddyProposalGenerator().generate("grant", facts)


def test_grant_proposal_generates_a_reviewable_evidence_bound_draft():
    facts = {
        "organization_name": "Example Org",
        "applicant_type": "nonprofit",
        "jurisdiction": "Wisconsin",
        "program_name": "Community Innovation Grant",
        "project_title": "Digital Skills Access",
        "problem_statement": "Applicant-supplied need statement.",
        "target_population": "Adult learners in Rock County",
        "activities": ["Deliver workshops", "Provide mentoring"],
        "outcomes": ["Train 50 learners"],
        "evaluation_method": "Pre/post skills assessment",
        "timeline": "12 months",
        "requested_amount_usd": 10000,
        "budget_items": [
            {
                "line_item": "Training",
                "amount_usd": 9000,
                "justification": "Applicant budget evidence",
            },
            {
                "line_item": "Materials",
                "amount_usd": 1000,
                "justification": "Applicant budget evidence",
            },
        ],
        "sustainability": "Applicant-supplied continuation plan",
        "evidence_refs": ["file:approved-project-budget"],
    }
    result = BuddyProposalGenerator().generate("grant", facts)
    assert result["status"] == "draft_ready_for_human_review"
    assert "USD 10,000.00" in result["markdown"]
    assert result["evidence_status"] == "caller_supplied_not_independently_verified"
    assert result["human_review_required"] is True
    assert result["submission_performed"] is False


def test_sba_summary_preserves_negative_cash_flow_and_flags_it():
    facts = {
        "organization_name": "Example LLC",
        "applicant_type": "small_business",
        "jurisdiction": "Wisconsin",
        "project_title": "Equipment Purchase",
        "requested_amount_usd": 50000,
        "use_of_funds": ["Equipment"],
        "repayment_source": "Operating cash flow",
        "monthly_revenue_usd": 12000,
        "monthly_net_cash_flow_usd": -500,
        "monthly_debt_service_usd": 1000,
        "collateral_description": "Applicant-described equipment",
        "owner_injection_usd": 5000,
        "business_history": "Three years, applicant supplied",
        "evidence_refs": ["file:monthly-financials"],
    }
    result = BuddyProposalGenerator().generate("sba_loan", facts)
    assert result["normalized_calculations"]["monthly_net_cash_flow_usd"] == -500
    assert any("negative" in flag for flag in result["review_flags"])
    assert "not an SBA eligibility determination" in result["review_flags"][-1]


def test_sow_payment_milestones_must_equal_total_price():
    facts = {
        "buyer_name": "Buyer LLC",
        "provider_name": "Provider LLC",
        "jurisdiction": "Wisconsin",
        "project_title": "Automation Services",
        "scope": "Applicant-supplied scope",
        "deliverables": ["Workflow A"],
        "acceptance_criteria": ["Buyer signs acceptance"],
        "timeline": "90 days",
        "price_usd": 10000,
        "payment_milestones": [
            {
                "name": "Start",
                "due_condition": "Contract signature",
                "amount_usd": 2000,
            }
        ],
        "assumptions": ["Access provided by buyer"],
        "exclusions": ["Hardware"],
        "change_control": "Written change orders",
        "evidence_refs": ["file:buyer-requirements"],
    }
    with pytest.raises(ValueError, match="milestone total"):
        BuddyProposalGenerator().generate("b2b_sow", facts)


def test_govcon_sow_includes_solicitation_and_contract_vehicle():
    facts = {
        "buyer_name": "Federal Agency",
        "provider_name": "DreamCo Technologies",
        "jurisdiction": "United States",
        "project_title": "Workflow Automation",
        "solicitation_or_award_id": "SOL-123",
        "contract_vehicle": "Contract vehicle supplied by buyer",
        "scope": "Applicant-supplied scope",
        "deliverables": ["Workflow deployment"],
        "acceptance_criteria": ["Agency acceptance test passed"],
        "timeline": "120 days",
        "price_usd": 20000,
        "payment_milestones": [
            {
                "name": "Final acceptance",
                "due_condition": "Agency acceptance",
                "amount_usd": 20000,
            }
        ],
        "assumptions": ["Access provided by agency"],
        "exclusions": ["Hardware"],
        "change_control": "Written change order",
        "evidence_refs": ["file:solicitation-package"],
    }
    result = BuddyProposalGenerator().generate("govcon_sow", facts)
    assert result["status"] == "draft_ready_for_human_review"
    assert "SOL-123" in result["markdown"]
    assert "Contract vehicle supplied by buyer" in result["markdown"]


def test_proposal_amounts_are_bounded_and_decimal_overflow_is_rejected():
    facts = {
        "organization_name": "Example Org",
        "applicant_type": "nonprofit",
        "jurisdiction": "Wisconsin",
        "program_name": "Community Innovation Grant",
        "project_title": "Digital Skills Access",
        "problem_statement": "Applicant-supplied need statement.",
        "target_population": "Adult learners",
        "activities": ["Deliver workshops"],
        "outcomes": ["Train learners"],
        "evaluation_method": "Pre/post assessment",
        "timeline": "12 months",
        "requested_amount_usd": "1e10000",
        "budget_items": [
            {
                "line_item": "Training",
                "amount_usd": 1,
                "justification": "Applicant budget evidence",
            }
        ],
        "sustainability": "Applicant-supplied continuation plan",
        "evidence_refs": ["file:approved-project-budget"],
    }
    with pytest.raises(ValueError, match="at most 1 trillion USD"):
        BuddyProposalGenerator().generate("grant", facts)


def test_grant_budget_table_lists_every_line_and_the_total():
    items = [("Training", 9000), ("Materials", 1000)]
    facts = {
        field: f"Applicant-supplied {field}"
        for field in (
            "organization_name",
            "applicant_type",
            "jurisdiction",
            "program_name",
            "project_title",
            "problem_statement",
            "target_population",
            "evaluation_method",
            "timeline",
            "sustainability",
        )
    }
    facts.update(
        activities=["Deliver workshops"],
        outcomes=["Train learners"],
        evidence_refs=["file:approved-project-budget"],
        requested_amount_usd=10000,
        budget_items=[
            {"line_item": name, "amount_usd": amount, "justification": f"{name} quote"}
            for name, amount in items
        ],
    )
    markdown = BuddyProposalGenerator().generate("grant", facts)["markdown"]
    assert "| Training | USD 9,000.00 | Training quote |" in markdown
    assert "| Materials | USD 1,000.00 | Materials quote |" in markdown
    assert "| **Total requested** | **USD 10,000.00** |" in markdown
