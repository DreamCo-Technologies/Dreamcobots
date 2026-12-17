import pytest

from buddy.finance.capital_funding_engine import BuddyCapitalFundingEngine


def test_catalog_covers_legal_funding_and_support_types():
    rows = BuddyCapitalFundingEngine().list_all_instruments()
    categories = {row["category"] for row in rows}
    assert {
        "benefits",
        "grants",
        "workforce",
        "loans",
        "credit",
        "contracts",
        "equity",
        "crowdfunding",
        "tax_incentives",
        "in_kind",
        "education_funding",
        "housing_finance",
        "agriculture",
        "personal_loans",
        "acquisition_finance",
        "self_funding",
        "strategic_capital",
        "credit_enhancement",
    } <= categories
    assert len(rows) >= 45
    assert len({row["id"] for row in rows}) == len(rows)
    sba = next(row for row in rows if row["id"] == "sba_loan_programs")
    assert "7(a)" in sba["name"]
    assert "504" in sba["name"]
    assert "Microloan" in sba["name"]
    assert any("504 generally excludes working capital" in item for item in sba["requirements"])
    assert any("Microloan proceeds cannot purchase real estate" in item for item in sba["requirements"])
    for row in rows:
        assert row["name"].strip()
        assert row["repayment_type"].strip()
        assert row["best_for"].strip()
        assert row["requirements"]
        assert row["risks"]
        searchable = " ".join(
            [
                row["name"],
                row["best_for"],
                *row["requirements"],
                *row["risks"],
            ]
        ).casefold()
        assert "todo" not in searchable
        assert "placeholder" not in searchable


def test_fit_is_not_eligibility_and_uses_only_consented_fields():
    engine = BuddyCapitalFundingEngine()
    result = engine.match_funding_options(
        target_amount_usd=25000,
        credit_score=710,
        has_collateral=True,
        willing_to_give_equity=False,
        repayment_capacity=False,
        consented_fields={
            "credit_score",
            "has_collateral",
            "willing_to_give_equity",
            "repayment_capacity",
        },
    )
    assert result["profile_evaluated"]["consented_fields_used"] == [
        "credit_score",
        "has_collateral",
        "repayment_capacity",
        "willing_to_give_equity",
    ]
    assert all(
        row["amount_fit_status"]
        == "not_assessed_no_verified_instrument_amount_range"
        and row["requested_amount_usd"] == 25000
        for row in result["recommended_stack"]
    )
    assert all(
        row["score_type"] == "heuristic_fit_not_probability_or_eligibility"
        and row["eligibility_determined"] is False
        for row in result["recommended_stack"]
    )
    assert all(
        row["instrument"]["id"] != "angel_venture"
        for row in result["recommended_stack"]
    )
    debt_types = {
        "debt",
        "debt_guaranteed",
        "revolving_debt",
        "trade_debt",
        "receivables_sale_or_debt",
        "revenue_share",
        "debt_or_transaction_fee",
        "debt_guarantee",
    }
    assert all(
        row["fit_score"] < 50
        for row in result["recommended_stack"]
        if row["instrument"]["repayment_type"] in debt_types
    )


def test_unconsented_credit_and_collateral_are_ignored():
    result = BuddyCapitalFundingEngine().match_funding_options(
        target_amount_usd=1000,
        credit_score=850,
        has_collateral=True,
        consented_fields=set(),
    )
    assert result["profile_evaluated"]["consented_fields_used"] == []


def test_amortization_fee_and_effective_cost():
    engine = BuddyCapitalFundingEngine()
    zero = engine.calculate_loan_and_credit_cost(12000, 0, 12)
    assert zero["monthly_payment_usd"] == 1000
    assert zero["total_interest_usd"] == 0
    fee = engine.calculate_loan_and_credit_cost(50000, 10, 36, 2)
    assert fee["origination_fee_usd"] == 1000
    assert fee["net_cash_received_usd"] == 49000
    assert fee["effective_annualized_cost_pct_including_upfront_fee"] > 10


@pytest.mark.parametrize(
    "args",
    [
        (0, 5, 12, 0),
        (100, -1, 12, 0),
        (100, 5, 0, 0),
        (100, 5, 12, 26),
        (float("nan"), 5, 12, 0),
    ],
)
def test_invalid_loan_inputs_rejected(args):
    with pytest.raises(ValueError):
        BuddyCapitalFundingEngine.calculate_loan_and_credit_cost(*args)


def test_equity_dilution():
    result = BuddyCapitalFundingEngine.calculate_equity_dilution(
        4_000_000,
        1_000_000,
    )
    assert result["new_investor_ownership_pct"] == 20
    assert result["founder_ownership_after_pct"] == 80


def test_revenue_and_use_of_funds_improve_relevant_fit_only_with_consent():
    engine = BuddyCapitalFundingEngine()
    baseline = engine.match_funding_options(target_amount_usd=50000)
    enriched = engine.match_funding_options(
        target_amount_usd=50000,
        monthly_revenue_usd=8000,
        uses_of_funds=["equipment"],
        applicant_type="small_business",
        consented_fields={
            "monthly_revenue_usd",
            "uses_of_funds",
            "applicant_type",
        },
    )

    def score(result, instrument_id):
        return next(
            row["fit_score"]
            for row in result["all_candidate_scores"]
            if row["instrument"]["id"] == instrument_id
        )

    assert score(enriched, "sba_loan_programs") > score(
        baseline,
        "sba_loan_programs",
    )
    assert score(enriched, "bank_credit") > score(
        baseline,
        "bank_credit",
    )


def test_predatory_finance_and_scam_patterns_are_flagged():
    guardrails = BuddyCapitalFundingEngine().list_risk_guardrails()
    ids = {item["id"] for item in guardrails}
    assert {
        "payday_loans",
        "vehicle_title_loans",
        "daily_debit_mca",
        "advance_fee_scams",
        "credit_repair_scams",
        "unregistered_investment_solicitation",
    } <= ids


def test_factor_rate_cost_is_not_misrepresented_as_apr():
    result = BuddyCapitalFundingEngine.calculate_factor_cost(
        advance_usd=10000,
        factor_rate=1.2,
        expected_term_days=180,
        upfront_fee_pct=2,
    )
    assert result["net_cash_received_usd"] == 9800
    assert result["total_repayment_usd"] == 12000
    assert result["total_cost_including_upfront_fee_usd"] == 2200
    assert result["lump_sum_equivalent_annualized_cost_pct_not_apr"] > 0
    assert "not an APR" in result["warning"]


def test_factor_rate_cost_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        BuddyCapitalFundingEngine.calculate_factor_cost(10000, 0.9, 180)
    with pytest.raises(ValueError):
        BuddyCapitalFundingEngine.calculate_factor_cost(10000, 1.2, 0)
