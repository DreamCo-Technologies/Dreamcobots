"""Consent-aware capital-fit screening and transparent cost calculations.

This is an educational screening tool, not an eligibility or underwriting engine.
Live opportunity discovery remains in the canonical Watchtower civic registry.
"""
from __future__ import annotations
import math
from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

@dataclass(frozen=True)
class FundingInstrument:
    id: str
    category: str
    name: str
    repayment_type: str
    credit_sensitive: bool
    collateral_may_be_required: bool
    dilution_possible: bool
    best_for: str
    requirements: tuple[str, ...]
    risks: tuple[str, ...]

INSTRUMENTS = (
 FundingInstrument("public_benefits","benefits","Public benefits and emergency assistance","non_repayable_or_service",False,False,False,"Eligible household needs and essential services",("Program and jurisdiction rules","Agency verification"),("Not necessarily unrestricted cash","Eligibility and availability are agency decisions")),
 FundingInstrument("government_grants","grants","Government grants and cooperative agreements","restricted_non_repayable",False,False,False,"Eligible research, public-purpose and organizational projects",("Applicant-class eligibility","Notice of Funding Opportunity","Allowable-use budget and reporting"),("Most federal grants are not personal cash grants","Funds are restricted and competitive")),
 FundingInstrument("foundation_grants","grants","Foundation, corporate and community grants","restricted_non_repayable",False,False,False,"Eligible nonprofit, community, research and business initiatives",("Funder-specific eligibility","Application and reporting requirements"),("Beware award and application-fee scams","Competition and restricted use")),
 FundingInstrument("workforce_support","workforce","Workforce training, apprenticeship and employment support","non_repayable_or_wage_support",False,False,False,"Career transitions, training and eligible employers/workers",("Local workforce rules","Approved training provider"),("Pre-approval may be required","Not all providers or costs qualify")),
 FundingInstrument("cdfi_microfinance","loans","CDFI and mission-lender financing","debt",True,False,False,"Small businesses and community development",("Lender underwriting","Cash-flow and use-of-funds evidence"),("Rates, fees, guarantees and collateral vary")),
 FundingInstrument("sba_loan_programs","loans","SBA-backed loan programs","debt_guaranteed",True,True,False,"Eligible business working capital, equipment and real estate",("Participating lender underwriting","Program-specific eligible use"),("SBA guarantee is not approval","Fees and guarantees vary")),
 FundingInstrument("bank_credit","credit","Bank credit lines and term loans","debt",True,True,False,"Working capital and cash-flow timing",("Lender underwriting","Repayment capacity and business records"),("Variable rates, covenants, fees and guarantees may apply")),
 FundingInstrument("business_cards","credit","Business credit cards and promotional APR offers","revolving_debt",True,False,False,"Short-term purchases with a credible payoff plan",("Issuer underwriting","Current terms and repayment plan"),("Promotional APR expires","Personal guarantee and high post-promo APR may apply")),
 FundingInstrument("vendor_terms","trade_credit","Vendor trade credit and net terms","trade_debt",True,False,False,"Business purchasing with reliable invoice repayment",("Vendor approval","Written payment terms"),("Late fees and credit reporting risk","Not universally interest-free")),
 FundingInstrument("invoice_factoring","receivables","Invoice factoring and receivables finance","receivables_sale_or_debt",True,True,False,"Eligible B2B receivables with verified obligors",("Valid invoices","Recourse, reserve and notice terms"),("Discounts and effective annual cost can be high")),
 FundingInstrument("revenue_based_finance","revenue_share","Revenue-based financing","revenue_share",True,False,False,"Businesses with recurring verifiable revenue",("Revenue verification","Repayment cap and remittance schedule"),("Factor rates can conceal high effective costs","Daily debits can strain cash flow")),
 FundingInstrument("customer_prefunding","contracts","Customer deposits, retainers, preorders and milestones","earned_contract_revenue",False,False,False,"Deliverable-backed services and products",("Written scope and milestones","Refund and delivery plan"),("Delivery, refund and chargeback obligations")),
 FundingInstrument("procurement","contracts","Government and commercial contracts and subcontracts","earned_contract_revenue",False,False,False,"Qualified suppliers and service providers",("Solicitation requirements","Registrations and capability evidence"),("A bid is not an award","Performance and compliance costs apply")),
 FundingInstrument("purchase_order_finance","contracts","Purchase-order financing","debt_or_transaction_fee",True,True,False,"Fulfillment of qualifying purchase orders",("Verifiable PO and buyer","Supplier and margin verification"),("Fees and thin margins can make deals uneconomic")),
 FundingInstrument("angel_venture","equity","Angel, venture and strategic equity investment","equity",False,False,True,"High-growth ventures with scalable opportunity",("Investor diligence","Cap table and securities compliance"),("Dilution, control rights and preferences")),
 FundingInstrument("crowdfunding","crowdfunding","Rewards, donation and regulated securities crowdfunding","reward_or_equity_or_donation",False,False,True,"Audience-backed products and causes",("Platform rules","Disclosures and fulfillment plan"),("Fees, marketing and securities compliance costs")),
 FundingInstrument("tax_incentives","tax_incentives","Tax credits, rebates and incentive programs","tax_offset_or_reimbursement",False,False,False,"Eligible activities, investments and expenses",("Current program rules","Tax records and substantiation"),("Not necessarily upfront cash","Tax professional review may be needed")),
 FundingInstrument("in_kind_support","in_kind","In-kind support, donated services and shared facilities","non_cash_support",False,False,False,"Reducing startup, education and operating costs",("Provider terms and availability","Use restrictions"),("Not cash; availability and tax treatment vary")),
)

def _number(name: str, value: Any, low: float = 0.0, high: float = 1e12) -> float:
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(float(value)) or not low <= float(value) <= high:
        raise ValueError(f"{name} must be a finite number between {low} and {high}")
    return float(value)
def _money(value: float) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP))

class BuddyCapitalFundingEngine:
    INSTRUMENTS = INSTRUMENTS
    def list_all_instruments(self, category: str | None = None) -> list[dict[str,Any]]:
        rows=self.INSTRUMENTS
        if category and category.strip().lower() not in {"all","*"}:
            rows=tuple(x for x in rows if x.category==category.strip().lower())
        return [asdict(x) for x in rows]
    def match_funding_options(self, *, target_amount_usd: float, credit_score: int|None=None, monthly_revenue_usd: float|None=None, has_collateral: bool|None=None, willing_to_give_equity: bool|None=None, urgency_days: int=30, repayment_capacity: bool|None=None, applicant_type: str|None=None, uses_of_funds: list[str]|None=None, consented_fields: set[str]|None=None) -> dict[str,Any]:
        amount=_number("target_amount_usd",target_amount_usd,0.01,1e9)
        if isinstance(urgency_days,bool) or not isinstance(urgency_days,int) or not 1<=urgency_days<=3650: raise ValueError("urgency_days must be an integer from 1 to 3650")
        consent=set(consented_fields or ())
        raw={"credit_score":credit_score,"monthly_revenue_usd":monthly_revenue_usd,"has_collateral":has_collateral,"willing_to_give_equity":willing_to_give_equity,"repayment_capacity":repayment_capacity,"applicant_type":applicant_type,"uses_of_funds":uses_of_funds}
        profile={k:v for k,v in raw.items() if k in consent and v is not None}
        if "credit_score" in profile and (isinstance(profile["credit_score"],bool) or not isinstance(profile["credit_score"],int) or not 300<=profile["credit_score"]<=850): raise ValueError("credit_score must be an integer from 300 to 850")
        if "monthly_revenue_usd" in profile: _number("monthly_revenue_usd",profile["monthly_revenue_usd"],0,1e9)
        rows=[]
        debt_types={"debt","debt_guaranteed","revolving_debt","trade_debt","receivables_sale_or_debt","revenue_share","debt_or_transaction_fee"}
        non_debt={"non_repayable_or_service","restricted_non_repayable","non_repayable_or_wage_support","earned_contract_revenue","non_cash_support","tax_offset_or_reimbursement"}
        for item in self.INSTRUMENTS:
            if item.dilution_possible and profile.get("willing_to_give_equity") is False: continue
            if item.collateral_may_be_required and profile.get("has_collateral") is False: continue
            score=50; reasons=[]; unknowns=[]
            if item.credit_sensitive:
                if "credit_score" in profile: score+=5; reasons.append("Consented credit information supplied; lender-specific underwriting still applies")
                else: unknowns.append("credit_profile_unknown_or_not_consented")
            if item.repayment_type in non_debt: score+=12; reasons.append("May avoid conventional debt; restrictions or delivery obligations remain")
            if item.repayment_type in debt_types:
                if profile.get("repayment_capacity") is True: score+=8; reasons.append("User reports repayment capacity; verify cash-flow stress and total cost")
                elif profile.get("repayment_capacity") is False: score-=20; reasons.append("User reports no repayment capacity; debt-like path is a poor fit")
                else: unknowns.append("repayment_capacity_unknown")
            if "monthly_revenue_usd" in profile and profile["monthly_revenue_usd"] > 0 and item.id in {"bank_credit","business_cards","invoice_factoring","revenue_based_finance","sba_loan_programs"}:
                score += 5
                reasons.append("Consented revenue information may support provider underwriting; verify bank and accounting records")
            if "applicant_type" in profile:
                applicant = str(profile["applicant_type"]).strip().lower()
                if applicant in {"individual", "person", "household", "student", "worker"} and item.id in {"public_benefits", "workforce_support"}:
                    score += 6
                    reasons.append("Instrument is designed for individual or household applicants; program rules still control")
                elif applicant in {"small_business", "business", "startup", "nonprofit", "government", "research_institution"} and item.id not in {"public_benefits"}:
                    score += 3
                    reasons.append("Instrument may serve organizational applicants; specific applicant classes must be verified")
            if "uses_of_funds" in profile:
                uses = " ".join(str(value).lower() for value in profile["uses_of_funds"])
                use_groups = {
                    "government_grants": ("research", "r&d", "innovation", "workforce", "community"),
                    "sba_loan_programs": ("equipment", "real estate", "acquisition", "working capital", "expansion"),
                    "customer_prefunding": ("inventory", "production", "delivery", "project"),
                    "procurement": ("contract", "supplier", "government", "purchase order"),
                    "workforce_support": ("training", "credential", "apprenticeship", "tuition"),
                    "tax_incentives": ("energy", "research", "hiring", "investment"),
                }
                if any(term in uses for term in use_groups.get(item.id, ())):
                    score += 4
                    reasons.append("Stated use of funds may align with this instrument; confirm program allowability")
            if urgency_days<=14 and item.id in {"business_cards","vendor_terms","customer_prefunding"}: score+=4; reasons.append("Potentially shorter path, subject to provider approval and terms")
            rows.append({"fit_score":max(0,min(100,score)),"score_type":"heuristic_fit_not_probability_or_eligibility","instrument":asdict(item),"match_rationale":reasons,"unknowns":unknowns,"eligibility_determined":False,"offer_terms_verified":False})
        rows.sort(key=lambda r:(-r["fit_score"],r["instrument"]["id"]))
        return {"profile_evaluated":{"target_amount_usd":amount,"consented_fields_used":sorted(profile),"urgency_days":urgency_days},"recommended_stack":rows[:8],"all_candidate_scores":rows,"all_candidate_count":len(rows),"decision_authority":"lenders_and_responsible_agencies_only","disclaimer":"Educational fit screening only; not eligibility, underwriting, award, legal or investment advice. Verify current official terms."}
    @staticmethod
    def calculate_loan_and_credit_cost(principal_usd:float,annual_apr_pct:float,term_months:int,origination_fee_pct:float=0.0)->dict[str,Any]:
        p=_number("principal_usd",principal_usd,0.01,1e9); apr=_number("annual_apr_pct",annual_apr_pct,0,200); fee_pct=_number("origination_fee_pct",origination_fee_pct,0,25)
        if isinstance(term_months,bool) or not isinstance(term_months,int) or not 1<=term_months<=600: raise ValueError("term_months must be an integer from 1 to 600")
        fee=p*fee_pct/100; net=p-fee; r=apr/1200; payment=p/term_months if r==0 else p*r/(1-(1+r)**(-term_months)); repaid=payment*term_months; interest=repaid-p
        lo,hi=0.0,10.0
        for _ in range(120):
            mid=(lo+hi)/2; pv=sum(payment/(1+mid)**m for m in range(1,term_months+1))
            if pv>net: lo=mid
            else: hi=mid
        effective=((1+(lo+hi)/2)**12-1)*100
        return {"principal_usd":_money(p),"annual_apr_pct":_money(apr),"term_months":term_months,"origination_fee_usd":_money(fee),"net_cash_received_usd":_money(net),"monthly_payment_usd":_money(payment),"total_interest_usd":_money(interest),"total_cost_of_capital_usd":_money(interest+fee),"total_repaid_usd":_money(repaid),"effective_annualized_cost_pct_including_upfront_fee":_money(effective),"assumptions":["Fixed-rate fully amortizing monthly payments","Origination fee deducted from proceeds","Excludes late fees, insurance, taxes, prepayment penalties and other charges"]}
    @staticmethod
    def calculate_equity_dilution(pre_money_valuation_usd:float,investment_usd:float,founder_ownership_pct:float=100.0)->dict[str,float]:
        pre=_number("pre_money_valuation_usd",pre_money_valuation_usd,0.01); inv=_number("investment_usd",investment_usd,0.01); own=_number("founder_ownership_pct",founder_ownership_pct,0.01,100)
        dilution=inv/(pre+inv)
        return {"post_money_valuation_usd":_money(pre+inv),"new_investor_ownership_pct":_money(dilution*100),"founder_ownership_before_pct":_money(own),"founder_ownership_after_pct":_money(own*(1-dilution)),"dilution_pct_of_existing_ownership":_money(dilution*100)}
