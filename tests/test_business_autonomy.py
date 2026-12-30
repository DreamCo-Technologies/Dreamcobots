from __future__ import annotations

from buddy.enterprise.business_autonomy import (
    ActionRiskTier,
    CapabilityOption,
    ContractOpportunity,
    EvidenceItem,
    EvidenceStatus,
    FundingOffer,
    FundingProfile,
    Supplier,
    make_preparation_receipt,
    match_contract_opportunities,
    prepare_rfq,
    rank_funding_offers,
    readiness_audit,
    resolve_business_capabilities,
    vet_suppliers,
)


def test_capital_readiness_reports_missing_documents_without_inventing_them():
    profile = FundingProfile(
        business_name="Example Co",
        jurisdiction="US",
        evidence=(
            EvidenceItem("ein_confirmation", EvidenceStatus.VERIFIED, "user_upload"),
        ),
    )
    result = readiness_audit(profile)
    assert result["verified_count"] == 1
    assert "business_bank_statements" in result["missing_or_unverified"]
    assert result["credit_inquiry_performed"] is False
    assert result["bank_account_linked"] is False


def test_funding_matching_uses_published_terms_and_never_predicts_approval():
    profile = FundingProfile(
        business_name="Example Co",
        jurisdiction="US",
        annual_revenue=250_000,
        monthly_revenue=20_000,
        time_in_business_months=30,
        requested_amount=10_000,
    )
    offers = [
        FundingOffer(
            "card-1",
            "Issuer A",
            "business_credit_card",
            "https://issuer.example/offer",
            "2026-12-18",
            apr_min=18.0,
            apr_max=25.0,
            annual_fee=0,
            credit_pull_type="unknown",
            source_verified=True,
        ),
        FundingOffer(
            "loan-1",
            "Lender B",
            "term_loan",
            "https://lender.example/offer",
            "2026-12-18",
            apr_min=12.0,
            apr_max=16.0,
            annual_fee=100,
            stated_minimum_revenue=100_000,
            maximum_amount=50_000,
            source_verified=True,
        ),
        FundingOffer(
            "unverified",
            "Unknown",
            "loan",
            "https://unknown.example",
            "2026-12-18",
            apr_max=4.0,
            source_verified=False,
        ),
    ]
    result = rank_funding_offers(profile, offers)
    assert [row["offer_id"] for row in result] == ["loan-1", "card-1"]
    assert all(row["approval_probability"] is None for row in result)
    assert all(row["hard_inquiry_performed"] is False for row in result)
    assert all(row["application_submitted"] is False for row in result)


def test_supplier_vetting_does_not_call_unverified_supplier_verified():
    supplier = Supplier(
        "s-1",
        "Parts Vendor",
        "https://vendor.example",
        "2026-12-18",
        product_categories=("auto parts",),
        unit_price=12.5,
        currency="USD",
    )
    result = vet_suppliers([supplier])[0]
    assert result["vetting_status"] == "UNVERIFIED_REQUIRES_DUE_DILIGENCE"
    assert "sanctions_screening" in result["verification_gaps"]
    assert result["purchase_order_created"] is False


def test_rfq_is_draft_and_requires_approval_before_external_send():
    supplier = Supplier("s-1", "Parts Vendor", "https://vendor.example", "2026-12-18")
    result = prepare_rfq(
        supplier,
        product_specification="brake pads",
        quantity=100,
        delivery_country="United States",
    )
    assert result["risk_tier"] == ActionRiskTier.EXTERNAL_SEND.value
    assert result["status"] == "DRAFT_PENDING_APPROVAL"
    assert result["sent"] is False


def test_contract_match_requires_verified_source_and_flags_certifications():
    opportunities = [
        ContractOpportunity(
            "opp-1",
            "Fleet maintenance",
            "City",
            "https://sam.example/1",
            "2026-12-18",
            jurisdiction="US",
            industry_tags=("automotive_repair",),
            required_certifications=("small_business",),
            source_verified=True,
        ),
        ContractOpportunity(
            "opp-2",
            "Unverified",
            "Buyer",
            "https://bad.example",
            "2026-12-18",
            industry_tags=("automotive_repair",),
            source_verified=False,
        ),
    ]
    result = match_contract_opportunities(
        opportunities,
        industry="automotive_repair",
        jurisdiction="US",
        capabilities=("repair",),
    )
    assert len(result) == 1
    assert result[0]["missing_certifications"] == ["small_business"]
    assert result[0]["bid_submission"] == "NOT_SUBMITTED"
    assert result[0]["legal_review_required"] is True


def test_capability_resolver_prefers_self_hosted_zero_cost_and_does_not_enable_production():
    class Catalog:
        def options_for(self, capability):
            return [
                CapabilityOption(capability, "Paid SaaS", "cloud", 29.0),
                CapabilityOption(
                    capability, "Open Stack", "self_hosted", 0.0, self_hostable=True
                ),
            ]

    result = resolve_business_capabilities("automotive repair", Catalog())
    assert result["selected_options"]
    assert all(row["provider"] == "Open Stack" for row in result["selected_options"])
    assert all(row["production_enabled"] is False for row in result["selected_options"])
    assert result["paid_purchase_performed"] is False


def test_preparation_receipt_never_claims_external_execution():
    receipt = make_preparation_receipt(
        "task-1",
        "dreamsupply",
        "prepare_rfq",
        ActionRiskTier.EXTERNAL_SEND,
        {"supplier": "vendor-1", "sent": False},
    )
    assert receipt.status == "PENDING_APPROVAL"
    assert len(receipt.evidence_hash) == 64
