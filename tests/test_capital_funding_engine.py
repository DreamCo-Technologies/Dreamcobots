import pytest
from buddy.finance.capital_funding_engine import BuddyCapitalFundingEngine

def test_catalog_covers_legal_funding_and_support_types():
    rows=BuddyCapitalFundingEngine().list_all_instruments(); cats={x["category"] for x in rows}
    assert {"benefits","grants","workforce","loans","credit","contracts","equity","crowdfunding","tax_incentives","in_kind"}<=cats
    assert len({x["id"] for x in rows})==len(rows)
def test_fit_is_not_eligibility_and_uses_only_consented_fields():
    engine=BuddyCapitalFundingEngine()
    result=engine.match_funding_options(target_amount_usd=25000,credit_score=710,has_collateral=True,willing_to_give_equity=False,repayment_capacity=False,consented_fields={"credit_score","has_collateral","willing_to_give_equity","repayment_capacity"})
    assert result["profile_evaluated"]["consented_fields_used"]==["credit_score","has_collateral","repayment_capacity","willing_to_give_equity"]
    assert all(x["score_type"]=="heuristic_fit_not_probability_or_eligibility" and x["eligibility_determined"] is False for x in result["recommended_stack"])
    assert all(x["instrument"]["id"]!="angel_venture" for x in result["recommended_stack"])
    debt={"debt","debt_guaranteed","revolving_debt","trade_debt","receivables_sale_or_debt","revenue_share","debt_or_transaction_fee"}
    assert all(x["fit_score"]<50 for x in result["recommended_stack"] if x["instrument"]["repayment_type"] in debt)
def test_unconsented_credit_and_collateral_are_ignored():
    result=BuddyCapitalFundingEngine().match_funding_options(target_amount_usd=1000,credit_score=850,has_collateral=True,consented_fields=set())
    assert result["profile_evaluated"]["consented_fields_used"]==[]
def test_amortization_fee_and_effective_cost():
    engine=BuddyCapitalFundingEngine(); zero=engine.calculate_loan_and_credit_cost(12000,0,12)
    assert zero["monthly_payment_usd"]==1000 and zero["total_interest_usd"]==0
    fee=engine.calculate_loan_and_credit_cost(50000,10,36,2)
    assert fee["origination_fee_usd"]==1000 and fee["net_cash_received_usd"]==49000
    assert fee["effective_annualized_cost_pct_including_upfront_fee"]>10
@pytest.mark.parametrize("args",[(0,5,12,0),(100,-1,12,0),(100,5,0,0),(100,5,12,26),(float("nan"),5,12,0)])
def test_invalid_loan_inputs_rejected(args):
    with pytest.raises(ValueError): BuddyCapitalFundingEngine.calculate_loan_and_credit_cost(*args)
def test_equity_dilution():
    result=BuddyCapitalFundingEngine.calculate_equity_dilution(4_000_000,1_000_000)
    assert result["new_investor_ownership_pct"]==20 and result["founder_ownership_after_pct"]==80


def test_revenue_and_use_of_funds_improve_relevant_fit_only_with_consent():
    engine=BuddyCapitalFundingEngine()
    baseline=engine.match_funding_options(target_amount_usd=50000)
    enriched=engine.match_funding_options(target_amount_usd=50000,monthly_revenue_usd=8000,uses_of_funds=["equipment"],applicant_type="small_business",consented_fields={"monthly_revenue_usd","uses_of_funds","applicant_type"})
    def score(result, instrument_id):
        return next(x["fit_score"] for x in result["all_candidate_scores"] if x["instrument"]["id"]==instrument_id)
    assert score(enriched,"sba_loan_programs") > score(baseline,"sba_loan_programs")
    assert score(enriched,"bank_credit") > score(baseline,"bank_credit")
