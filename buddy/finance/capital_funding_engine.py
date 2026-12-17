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
    FundingInstrument(
        "public_benefits",
        "benefits",
        "Public benefits and emergency assistance",
        "non_repayable_or_service",
        False,
        False,
        False,
        "Eligible household needs and essential services",
        ("Program and jurisdiction rules", "Agency verification"),
        (
            "Not necessarily unrestricted cash",
            "Eligibility and availability are agency decisions",
        ),
    ),
    FundingInstrument(
        "government_grants",
        "grants",
        "Government grants and cooperative agreements",
        "restricted_non_repayable",
        False,
        False,
        False,
        "Eligible research, public-purpose and organizational projects",
        (
            "Applicant-class eligibility",
            "Notice of Funding Opportunity",
            "Allowable-use budget and reporting",
        ),
        (
            "Most federal grants are not personal cash grants",
            "Funds are restricted and competitive",
        ),
    ),
    FundingInstrument(
        "foundation_grants",
        "grants",
        "Foundation, corporate and community grants",
        "restricted_non_repayable",
        False,
        False,
        False,
        "Eligible nonprofit, community, research and business initiatives",
        ("Funder-specific eligibility", "Application and reporting requirements"),
        ("Beware award and application-fee scams", "Competition and restricted use"),
    ),
    FundingInstrument(
        "workforce_support",
        "workforce",
        "Workforce training, apprenticeship and employment support",
        "non_repayable_or_wage_support",
        False,
        False,
        False,
        "Career transitions, training and eligible employers/workers",
        ("Local workforce rules", "Approved training provider"),
        ("Pre-approval may be required", "Not all providers or costs qualify"),
    ),
    FundingInstrument(
        "cdfi_microfinance",
        "loans",
        "CDFI and mission-lender financing",
        "debt",
        True,
        False,
        False,
        "Small businesses and community development",
        ("Lender underwriting", "Cash-flow and use-of-funds evidence"),
        ("Rates, fees, guarantees and collateral vary",),
    ),
    FundingInstrument(
        "sba_loan_programs",
        "loans",
        "SBA 7(a), 504 and Microloan programs",
        "debt_guaranteed",
        True,
        True,
        False,
        (
            "7(a) working capital, eligible ownership changes and mixed uses; "
            "504 fixed assets and qualifying real estate/equipment; "
            "Microloans for smaller startup and growth needs"
        ),
        (
            "Participating lender or intermediary underwriting",
            "Program-specific eligible use and size standards",
            "504 generally excludes working capital and inventory",
            "Microloan proceeds cannot purchase real estate or refinance existing debt",
        ),
        (
            "SBA guarantee is not approval",
            "Rates, fees, collateral and guarantees vary by program and lender",
        ),
    ),
    FundingInstrument(
        "bank_credit",
        "credit",
        "Bank credit lines and term loans",
        "debt",
        True,
        True,
        False,
        "Working capital and cash-flow timing",
        ("Lender underwriting", "Repayment capacity and business records"),
        ("Variable rates, covenants, fees and guarantees may apply",),
    ),
    FundingInstrument(
        "business_cards",
        "credit",
        "Business credit cards and promotional APR offers",
        "revolving_debt",
        True,
        False,
        False,
        "Short-term purchases with a credible payoff plan",
        ("Issuer underwriting", "Current terms and repayment plan"),
        (
            "Promotional APR expires",
            "Personal guarantee and high post-promo APR may apply",
        ),
    ),
    FundingInstrument(
        "vendor_terms",
        "trade_credit",
        "Vendor trade credit and net terms",
        "trade_debt",
        True,
        False,
        False,
        "Business purchasing with reliable invoice repayment",
        ("Vendor approval", "Written payment terms"),
        ("Late fees and credit reporting risk", "Not universally interest-free"),
    ),
    FundingInstrument(
        "invoice_factoring",
        "receivables",
        "Invoice factoring and receivables finance",
        "receivables_sale_or_debt",
        True,
        True,
        False,
        "Eligible B2B receivables with verified obligors",
        ("Valid invoices", "Recourse, reserve and notice terms"),
        ("Discounts and effective annual cost can be high",),
    ),
    FundingInstrument(
        "revenue_based_finance",
        "revenue_share",
        "Revenue-based financing",
        "revenue_share",
        True,
        False,
        False,
        "Businesses with recurring verifiable revenue",
        ("Revenue verification", "Repayment cap and remittance schedule"),
        (
            "Factor rates can conceal high effective costs",
            "Daily debits can strain cash flow",
        ),
    ),
    FundingInstrument(
        "customer_prefunding",
        "contracts",
        "Customer deposits, retainers, preorders and milestones",
        "earned_contract_revenue",
        False,
        False,
        False,
        "Deliverable-backed services and products",
        ("Written scope and milestones", "Refund and delivery plan"),
        ("Delivery, refund and chargeback obligations",),
    ),
    FundingInstrument(
        "procurement",
        "contracts",
        "Government and commercial contracts and subcontracts",
        "earned_contract_revenue",
        False,
        False,
        False,
        "Qualified suppliers and service providers",
        ("Solicitation requirements", "Registrations and capability evidence"),
        ("A bid is not an award", "Performance and compliance costs apply"),
    ),
    FundingInstrument(
        "purchase_order_finance",
        "contracts",
        "Purchase-order financing",
        "debt_or_transaction_fee",
        True,
        True,
        False,
        "Fulfillment of qualifying purchase orders",
        ("Verifiable PO and buyer", "Supplier and margin verification"),
        ("Fees and thin margins can make deals uneconomic",),
    ),
    FundingInstrument(
        "angel_venture",
        "equity",
        "Angel, venture and strategic equity investment",
        "equity",
        False,
        False,
        True,
        "High-growth ventures with scalable opportunity",
        ("Investor diligence", "Cap table and securities compliance"),
        ("Dilution, control rights and preferences",),
    ),
    FundingInstrument(
        "crowdfunding",
        "crowdfunding",
        "Rewards, donation and regulated securities crowdfunding",
        "reward_or_equity_or_donation",
        False,
        False,
        True,
        "Audience-backed products and causes",
        ("Platform rules", "Disclosures and fulfillment plan"),
        ("Fees, marketing and securities compliance costs",),
    ),
    FundingInstrument(
        "tax_incentives",
        "tax_incentives",
        "Tax credits, rebates and incentive programs",
        "tax_offset_or_reimbursement",
        False,
        False,
        False,
        "Eligible activities, investments and expenses",
        ("Current program rules", "Tax records and substantiation"),
        ("Not necessarily upfront cash", "Tax professional review may be needed"),
    ),
    FundingInstrument(
        "in_kind_support",
        "in_kind",
        "In-kind support, donated services and shared facilities",
        "non_cash_support",
        False,
        False,
        False,
        "Reducing startup, education and operating costs",
        ("Provider terms and availability", "Use restrictions"),
        ("Not cash; availability and tax treatment vary",),
    ),

    FundingInstrument(
        "scholarships_fellowships",
        "education_funding",
        "Scholarships, fellowships and education stipends",
        "non_repayable",
        False,
        False,
        False,
        "Eligible students, researchers and trainees",
        (
            "Award-specific applicant and program rules",
            "Academic or project requirements",
        ),
        ("Competitive awards and restricted purposes",),
    ),
    FundingInstrument(
        "student_loans",
        "education_funding",
        "Federal and private student loans",
        "student_debt",
        True,
        False,
        False,
        "Eligible education costs after grants and scholarships are considered",
        (
            "Federal or private lender eligibility",
            "Enrollment and cost-of-attendance rules",
        ),
        (
            "Repayment, interest capitalization and borrower protections differ by loan type",
        ),
    ),
    FundingInstrument(
        "housing_assistance",
        "benefits",
        "Rental, housing, mortgage and home-repair assistance",
        "non_repayable_or_service",
        False,
        False,
        False,
        "Eligible households facing housing costs or unsafe housing",
        (
            "Local program and household eligibility",
            "Current funding and waitlist status",
        ),
        ("Availability is local and may be waitlisted",),
    ),
    FundingInstrument(
        "housing_finance",
        "housing_finance",
        "FHA, VA, USDA, state and local housing finance programs",
        "debt",
        True,
        True,
        False,
        "Eligible homebuyers, homeowners and rehabilitation projects",
        (
            "Program-specific property, borrower and occupancy rules",
            "Lender underwriting",
        ),
        ("Mortgage insurance, fees, liens and repayment obligations vary",),
    ),
    FundingInstrument(
        "disaster_assistance",
        "benefits",
        "Disaster grants, relief funds and recovery assistance",
        "non_repayable_or_service",
        False,
        False,
        False,
        "Eligible people, households and organizations after declared or qualifying events",
        ("Event and geographic eligibility", "Damage and loss documentation"),
        ("Deadlines and covered losses are program-specific",),
    ),
    FundingInstrument(
        "sba_disaster_loans",
        "loans",
        "SBA and other public disaster-recovery loans",
        "debt",
        True,
        False,
        False,
        "Eligible disaster-affected businesses, nonprofits and households",
        (
            "Declared event and applicant eligibility",
            "Loss and repayment documentation",
        ),
        ("Loans must be repaid; do not confuse them with disaster grants",),
    ),
    FundingInstrument(
        "agriculture_rural_loans",
        "agriculture",
        "USDA, Farm Service Agency and rural development financing",
        "agriculture_debt",
        True,
        True,
        False,
        "Eligible farms, ranches, rural businesses and community facilities",
        (
            "Farm or rural eligibility",
            "Program-specific operating and collateral rules",
        ),
        ("Use restrictions, liens and repayment terms vary",),
    ),
    FundingInstrument(
        "equipment_finance",
        "loans",
        "Equipment loans, leases and vendor financing",
        "equipment_debt",
        True,
        True,
        False,
        "Eligible equipment and productive assets",
        ("Equipment valuation and vendor terms", "Repayment capacity"),
        ("Total lease cost, residuals, liens and personal guarantees vary",),
    ),
    FundingInstrument(
        "asset_based_lending",
        "loans",
        "Asset-based and secured working-capital lending",
        "asset_based_debt",
        True,
        True,
        False,
        "Businesses with eligible receivables, inventory or other assets",
        ("Collateral audit and borrowing-base rules", "Lender diligence"),
        ("Monitoring fees, covenants and collateral seizure risk",),
    ),
    FundingInstrument(
        "peer_lending",
        "personal_loans",
        "Regulated peer-to-peer and marketplace lending",
        "peer_lending_debt",
        True,
        False,
        False,
        "Borrowers who qualify for a transparent fixed-term offer",
        ("Platform and lender eligibility", "APR and fee disclosure"),
        ("Compare APR and total repayment; platform and state rules vary",),
    ),
    FundingInstrument(
        "credit_union_loans",
        "personal_loans",
        "Credit-union personal and small-business loans",
        "debt",
        True,
        True,
        False,
        "Eligible members seeking regulated lending alternatives",
        ("Membership and lender underwriting", "Repayment capacity"),
        ("Rates, collateral and membership requirements vary",),
    ),
    FundingInstrument(
        "friends_family_loans",
        "private_capital",
        "Documented friends-and-family loans",
        "private_debt",
        False,
        False,
        False,
        "Small, transparent funding needs with informed participants",
        (
            "Written amount, rate, maturity and repayment terms",
            "Applicable tax and securities review",
        ),
        ("Relationship, tax and legal risks; document terms clearly",),
    ),
    FundingInstrument(
        "friends_family_gifts",
        "private_capital",
        "Family gifts and documented private contributions",
        "gift_or_contribution",
        False,
        False,
        False,
        "Personal or early-stage support without commercial repayment",
        (
            "Donor intent and applicable tax rules",
            "Clear gift-versus-loan documentation",
        ),
        ("Gift tax and ownership expectations may apply",),
    ),
    FundingInstrument(
        "owner_bootstrapping",
        "self_funding",
        "Owner savings, retained earnings and bootstrapping",
        "owner_capital",
        False,
        False,
        False,
        "Founder-funded projects and businesses with available reserves",
        (
            "Personal liquidity and reserve assessment",
            "Clear separation of personal and business funds",
        ),
        ("Concentration of personal financial risk",),
    ),
    FundingInstrument(
        "seller_financing",
        "acquisition_finance",
        "Seller notes, earnouts and business acquisition financing",
        "seller_financing_debt_or_contingent",
        True,
        True,
        False,
        "Business acquisitions with negotiated deferred consideration",
        ("Purchase agreement and due diligence", "Qualified legal and tax review"),
        ("Default, subordination, earnout disputes and security interests",),
    ),
    FundingInstrument(
        "licensing_royalties",
        "contracts",
        "IP licensing, royalties and revenue-share agreements",
        "license_royalty_revenue",
        False,
        False,
        False,
        "Creators, inventors and businesses with licensable rights",
        (
            "Ownership and chain-of-title verification",
            "Written scope, territory and royalty terms",
        ),
        ("Rights disputes, exclusivity, audit and royalty accounting risks",),
    ),
    FundingInstrument(
        "sponsorships_donations",
        "donations",
        "Sponsorships, charitable donations and community contributions",
        "non_repayable_or_restricted",
        False,
        False,
        False,
        "Eligible causes, community programs, creators and public-benefit projects",
        ("Sponsor or donor criteria", "Disclosure and use restrictions"),
        ("Do not promise tax deductibility without recipient and tax verification",),
    ),
    FundingInstrument(
        "prizes_competitions",
        "grants",
        "Prizes, pitch competitions and challenge awards",
        "non_repayable_or_restricted",
        False,
        False,
        False,
        "Eligible innovators, founders, researchers and creators",
        (
            "Competition rules and eligible applicant class",
            "Milestones and award terms",
        ),
        ("Highly competitive; awards may be taxable or restricted",),
    ),
    FundingInstrument(
        "cooperative_agreements",
        "grants",
        "Government cooperative agreements and sponsored research",
        "restricted_non_repayable",
        False,
        False,
        False,
        "Eligible public-purpose, research and community organizations",
        (
            "Notice and applicant eligibility",
            "Shared programmatic responsibilities and reporting",
        ),
        ("Restricted use and substantial compliance obligations",),
    ),
    FundingInstrument(
        "fiscal_sponsorship",
        "nonprofit",
        "Fiscal sponsorship and hosted charitable projects",
        "restricted_non_repayable_or_service",
        False,
        False,
        False,
        "Projects not yet operating as independent eligible nonprofits",
        (
            "Sponsor due diligence and written agreement",
            "Charitable-purpose and expenditure controls",
        ),
        ("Sponsor retains legal control of charitable funds and charges fees",),
    ),
    FundingInstrument(
        "venture_debt",
        "loans",
        "Venture debt and growth-stage credit facilities",
        "debt_or_warrants",
        True,
        False,
        False,
        "Venture-backed companies with financing history and repayment runway",
        ("Lender underwriting and investor backing", "Warrants and covenant review"),
        ("High fixed obligations, fees and possible warrant dilution",),
    ),
    FundingInstrument(
        "joint_venture_capital",
        "strategic_capital",
        "Joint ventures and strategic co-investment",
        "shared_equity_or_profit",
        False,
        False,
        True,
        "Projects with complementary partners, assets or distribution",
        (
            "Written governance and contribution terms",
            "Ownership, IP and exit provisions",
        ),
        ("Shared control, profit allocation and partner dependency",),
    ),


    FundingInstrument(
        "microloans",
        "loans",
        "Government, nonprofit and community microloan programs",
        "debt",
        True,
        False,
        False,
        "Very small business and community enterprise financing",
        ("Program and lender eligibility", "Business plan and repayment evidence"),
        ("Loan terms and technical-assistance requirements vary",),
    ),
    FundingInstrument(
        "community_development_finance",
        "loans",
        "Community development finance and mission lending",
        "debt",
        True,
        False,
        False,
        "Community-serving businesses, nonprofits and eligible projects",
        ("Mission and geography eligibility", "Lender underwriting"),
        ("Restricted use, fees and repayment obligations vary",),
    ),
    FundingInstrument(
        "loan_guarantees",
        "credit_enhancement",
        "Public and mission-lender loan guarantees",
        "debt_guarantee",
        True,
        True,
        False,
        "Eligible borrowers who need a lender risk-sharing program",
        ("Guarantee-program eligibility", "Participating lender approval"),
        ("A guarantee protects the lender, not the borrower from repayment",),
    ),
    FundingInstrument(
        "subcontract_supplier_opportunities",
        "contracts",
        "Subcontracts, supplier agreements and purchase-order awards",
        "earned_contract_revenue",
        False,
        False,
        False,
        "Qualified vendors and service providers in supply chains",
        ("Prime contractor qualification", "Written scope and payment terms"),
        ("Prime payment risk, flow-down clauses and performance obligations",),
    ),
    FundingInstrument(
        "economic_development_incentives",
        "grants",
        "Economic-development incentives, rebates and tax abatements",
        "non_repayable_or_restricted",
        False,
        False,
        False,
        "Eligible business investment, job creation and community projects",
        ("Location and investment eligibility", "Public approval and compliance conditions"),
        ("May require performance milestones, clawbacks or taxable treatment",),
    ),
)

HIGH_RISK_RED_FLAGS = (
    {
        "id": "payday_loans",
        "name": "Payday and deferred-deposit loans",
        "risk": "Very high fees and short repayment windows can create repeat borrowing.",
        "buddy_handling": "Flag as high risk; compare nonprofit, benefit and regulated lower-cost alternatives first.",
    },
    {
        "id": "vehicle_title_loans",
        "name": "Vehicle title loans",
        "risk": "Default can result in loss of the vehicle used as collateral.",
        "buddy_handling": "Flag collateral-loss risk and total repayment before any comparison.",
    },
    {
        "id": "daily_debit_mca",
        "name": "Daily-debit merchant cash advances",
        "risk": "Factor rates, frequent withdrawals and reconciliation terms can produce severe cash-flow stress.",
        "buddy_handling": "Calculate the implied annualized cost where cash-flow timing is known; do not recommend by default.",
    },
    {
        "id": "advance_fee_scams",
        "name": "Advance-fee grant and loan scams",
        "risk": "Fraudsters demand upfront payment, gift cards, crypto or sensitive credentials for a promised award.",
        "buddy_handling": "Reject the offer and direct the user to the real agency or lender domain.",
    },
    {
        "id": "credit_repair_scams",
        "name": "Guaranteed credit repair and identity-file schemes",
        "risk": "False disputes, CPNs, synthetic identities and tradelines-for-sale can be fraudulent or harmful.",
        "buddy_handling": "Support only lawful education and disputes of genuine report inaccuracies.",
    },
    {
        "id": "unregistered_investment_solicitation",
        "name": "Unverified investment solicitations",
        "risk": "Unregistered offerings, guaranteed returns and pressure tactics can signal securities fraud.",
        "buddy_handling": "Require independent verification and qualified securities counsel before any investment commitment.",
    },
)


def _number(
    name: str,
    value: Any,
    low: float = 0.0,
    high: float = 1e12,
) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or not low <= float(value) <= high
    ):
        raise ValueError(
            f"{name} must be a finite number between {low} and {high}"
        )
    return float(value)


def _money(value: float) -> float:
    return float(
        Decimal(str(value)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


class BuddyCapitalFundingEngine:
    """Rank consented funding paths without predicting lender or agency decisions."""

    INSTRUMENTS = INSTRUMENTS

    def list_risk_guardrails(self) -> list[dict[str, str]]:
        return [dict(item) for item in HIGH_RISK_RED_FLAGS]

    def list_all_instruments(
        self,
        category: str | None = None,
    ) -> list[dict[str, Any]]:
        rows = self.INSTRUMENTS
        if category and category.strip().lower() not in {"all", "*"}:
            category_key = category.strip().lower()
            rows = tuple(
                instrument
                for instrument in rows
                if instrument.category == category_key
            )
        return [asdict(instrument) for instrument in rows]

    def match_funding_options(
        self,
        *,
        target_amount_usd: float,
        credit_score: int | None = None,
        monthly_revenue_usd: float | None = None,
        has_collateral: bool | None = None,
        willing_to_give_equity: bool | None = None,
        urgency_days: int = 30,
        repayment_capacity: bool | None = None,
        applicant_type: str | None = None,
        uses_of_funds: list[str] | None = None,
        consented_fields: set[str] | None = None,
    ) -> dict[str, Any]:
        amount = _number("target_amount_usd", target_amount_usd, 0.01, 1e9)
        if (
            isinstance(urgency_days, bool)
            or not isinstance(urgency_days, int)
            or not 1 <= urgency_days <= 3650
        ):
            raise ValueError("urgency_days must be an integer from 1 to 3650")

        if consented_fields is not None and not isinstance(
            consented_fields,
            (set, frozenset, list, tuple),
        ):
            raise ValueError("consented_fields must be a collection of field names")
        if consented_fields and any(
            not isinstance(field, str) or not field.strip()
            for field in consented_fields
        ):
            raise ValueError("consented_fields entries must be non-empty strings")
        consent = set(consented_fields or ())
        raw_profile = {
            "credit_score": credit_score,
            "monthly_revenue_usd": monthly_revenue_usd,
            "has_collateral": has_collateral,
            "willing_to_give_equity": willing_to_give_equity,
            "repayment_capacity": repayment_capacity,
            "applicant_type": applicant_type,
            "uses_of_funds": uses_of_funds,
        }
        profile = {
            key: value
            for key, value in raw_profile.items()
            if key in consent and value is not None
        }
        if "credit_score" in profile and (
            isinstance(profile["credit_score"], bool)
            or not isinstance(profile["credit_score"], int)
            or not 300 <= profile["credit_score"] <= 850
        ):
            raise ValueError("credit_score must be an integer from 300 to 850")
        if "monthly_revenue_usd" in profile:
            _number(
                "monthly_revenue_usd",
                profile["monthly_revenue_usd"],
                0,
                1e9,
            )
        for boolean_field in (
            "has_collateral",
            "willing_to_give_equity",
            "repayment_capacity",
        ):
            if boolean_field in profile and not isinstance(
                profile[boolean_field], bool
            ):
                raise ValueError(f"{boolean_field} must be a boolean")
        if "applicant_type" in profile and (
            not isinstance(profile["applicant_type"], str)
            or not profile["applicant_type"].strip()
        ):
            raise ValueError("applicant_type must be a non-empty string")
        if "uses_of_funds" in profile and (
            not isinstance(profile["uses_of_funds"], (list, tuple))
            or any(
                not isinstance(value, str) or not value.strip()
                for value in profile["uses_of_funds"]
            )
        ):
            raise ValueError("uses_of_funds must contain non-empty strings")

        debt_types = {
            "debt",
            "debt_guaranteed",
            "revolving_debt",
            "trade_debt",
            "receivables_sale_or_debt",
            "revenue_share",
            "debt_or_transaction_fee",
            "student_debt",
            "housing_debt_or_assistance",
            "agriculture_debt",
            "equipment_debt",
            "asset_based_debt",
            "peer_lending_debt",
            "private_debt",
            "seller_financing_debt_or_contingent",
            "debt_or_warrants",
            "debt_guarantee",
        }
        non_debt_types = {
            "non_repayable_or_service",
            "restricted_non_repayable",
            "non_repayable_or_wage_support",
            "earned_contract_revenue",
            "non_cash_support",
            "tax_offset_or_reimbursement",
            "non_repayable",
            "gift_or_contribution",
            "owner_capital",
            "license_royalty_revenue",
            "non_repayable_or_restricted",
            "restricted_non_repayable_or_service",
        }
        use_groups = {
            "government_grants": (
                "research",
                "r&d",
                "innovation",
                "workforce",
                "community",
            ),
            "sba_loan_programs": (
                "equipment",
                "real estate",
                "acquisition",
                "working capital",
                "expansion",
            ),
            "customer_prefunding": (
                "inventory",
                "production",
                "delivery",
                "project",
            ),
            "procurement": (
                "contract",
                "supplier",
                "government",
                "purchase order",
            ),
            "workforce_support": (
                "training",
                "credential",
                "apprenticeship",
                "tuition",
            ),
            "tax_incentives": (
                "energy",
                "research",
                "hiring",
                "investment",
            ),
        }

        ranked = []
        for instrument in self.INSTRUMENTS:
            if (
                instrument.dilution_possible
                and profile.get("willing_to_give_equity") is False
            ):
                continue
            if (
                instrument.collateral_may_be_required
                and profile.get("has_collateral") is False
            ):
                continue

            score = 50
            reasons = []
            unknowns = []

            if instrument.credit_sensitive:
                if "credit_score" in profile:
                    score += 5
                    reasons.append(
                        "Consented credit information supplied; lender-specific "
                        "underwriting still applies"
                    )
                else:
                    unknowns.append("credit_profile_unknown_or_not_consented")

            if instrument.repayment_type in non_debt_types:
                score += 12
                reasons.append(
                    "May avoid conventional debt; restrictions or delivery "
                    "obligations remain"
                )

            if instrument.repayment_type in debt_types:
                if profile.get("repayment_capacity") is True:
                    score += 8
                    reasons.append(
                        "User reports repayment capacity; verify cash-flow "
                        "stress and total cost"
                    )
                elif profile.get("repayment_capacity") is False:
                    score -= 20
                    reasons.append(
                        "User reports no repayment capacity; debt-like path "
                        "is a poor fit"
                    )
                else:
                    unknowns.append("repayment_capacity_unknown")

            if (
                "monthly_revenue_usd" in profile
                and profile["monthly_revenue_usd"] > 0
                and instrument.id
                in {
                    "bank_credit",
                    "business_cards",
                    "invoice_factoring",
                    "revenue_based_finance",
                    "sba_loan_programs",
                }
            ):
                score += 5
                reasons.append(
                    "Consented revenue information may support provider "
                    "underwriting; verify bank and accounting records"
                )

            if "applicant_type" in profile:
                applicant = str(profile["applicant_type"]).strip().lower()
                if applicant in {
                    "individual",
                    "person",
                    "household",
                    "student",
                    "worker",
                } and instrument.id in {"public_benefits", "workforce_support"}:
                    score += 6
                    reasons.append(
                        "Instrument is designed for individual or household "
                        "applicants; program rules still control"
                    )
                elif applicant in {
                    "small_business",
                    "business",
                    "startup",
                    "nonprofit",
                    "government",
                    "research_institution",
                } and instrument.id != "public_benefits":
                    score += 3
                    reasons.append(
                        "Instrument may serve organizational applicants; "
                        "specific applicant classes must be verified"
                    )

            if "uses_of_funds" in profile:
                uses = " ".join(
                    str(value).lower() for value in profile["uses_of_funds"]
                )
                if any(
                    term in uses for term in use_groups.get(instrument.id, ())
                ):
                    score += 4
                    reasons.append(
                        "Stated use of funds may align with this instrument; "
                        "confirm program allowability"
                    )

            if (
                urgency_days <= 14
                and instrument.id
                in {"business_cards", "vendor_terms", "customer_prefunding"}
            ):
                score += 4
                reasons.append(
                    "Potentially shorter path, subject to provider approval "
                    "and terms"
                )

            ranked.append(
                {
                    "fit_score": max(0, min(100, score)),
                    "score_type": (
                        "heuristic_fit_not_probability_or_eligibility"
                    ),
                    "requested_amount_usd": amount,
                    "amount_fit_status": (
                        "not_assessed_no_verified_instrument_amount_range"
                    ),
                    "instrument": asdict(instrument),
                    "match_rationale": reasons,
                    "unknowns": unknowns,
                    "eligibility_determined": False,
                    "offer_terms_verified": False,
                }
            )

        ranked.sort(
            key=lambda row: (
                -row["fit_score"],
                row["instrument"]["id"],
            )
        )
        return {
            "profile_evaluated": {
                "target_amount_usd": amount,
                "consented_fields_used": sorted(profile),
                "urgency_days": urgency_days,
            },
            "recommended_stack": ranked[:8],
            "all_candidate_scores": ranked,
            "all_candidate_count": len(ranked),
            "decision_authority": "lenders_and_responsible_agencies_only",
            "disclaimer": (
                "Educational fit screening only; not eligibility, underwriting, "
                "award, legal or investment advice. Verify current official terms."
            ),
        }

    @staticmethod
    def calculate_loan_and_credit_cost(
        principal_usd: float,
        annual_apr_pct: float,
        term_months: int,
        origination_fee_pct: float = 0.0,
    ) -> dict[str, Any]:
        principal = _number(
            "principal_usd",
            principal_usd,
            0.01,
            1e9,
        )
        apr = _number("annual_apr_pct", annual_apr_pct, 0, 200)
        fee_pct = _number(
            "origination_fee_pct",
            origination_fee_pct,
            0,
            25,
        )
        if (
            isinstance(term_months, bool)
            or not isinstance(term_months, int)
            or not 1 <= term_months <= 600
        ):
            raise ValueError("term_months must be an integer from 1 to 600")

        fee = principal * fee_pct / 100
        net_proceeds = principal - fee
        monthly_rate = apr / 1200
        if monthly_rate == 0:
            payment = principal / term_months
        else:
            payment = principal * monthly_rate / (
                1 - (1 + monthly_rate) ** (-term_months)
            )
        total_repaid = payment * term_months
        total_interest = total_repaid - principal

        # Solve the monthly borrower IRR using net proceeds after upfront fee.
        low_rate = 0.0
        high_rate = 10.0
        for _ in range(120):
            middle_rate = (low_rate + high_rate) / 2
            present_value = sum(
                payment / ((1 + middle_rate) ** month)
                for month in range(1, term_months + 1)
            )
            if present_value > net_proceeds:
                low_rate = middle_rate
            else:
                high_rate = middle_rate
        monthly_irr = (low_rate + high_rate) / 2
        effective_annual_cost = ((1 + monthly_irr) ** 12 - 1) * 100

        return {
            "principal_usd": _money(principal),
            "annual_apr_pct": _money(apr),
            "term_months": term_months,
            "origination_fee_usd": _money(fee),
            "net_cash_received_usd": _money(net_proceeds),
            "monthly_payment_usd": _money(payment),
            "total_interest_usd": _money(total_interest),
            "total_cost_of_capital_usd": _money(total_interest + fee),
            "total_repaid_usd": _money(total_repaid),
            "effective_annualized_cost_pct_including_upfront_fee": _money(
                effective_annual_cost
            ),
            "assumptions": [
                "Fixed-rate fully amortizing monthly payments",
                "Origination fee deducted from proceeds",
                "Excludes late fees, insurance, taxes, prepayment penalties "
                "and other charges",
            ],
        }

    @staticmethod
    def calculate_factor_cost(
        advance_usd: float,
        factor_rate: float,
        expected_term_days: int,
        upfront_fee_pct: float = 0.0,
    ) -> dict[str, Any]:
        """Estimate factor-cost economics without mislabeling them as APR."""
        advance = _number("advance_usd", advance_usd, 0.01, 1e9)
        factor = _number("factor_rate", factor_rate, 1.0, 10.0)
        fee_pct = _number("upfront_fee_pct", upfront_fee_pct, 0, 25)
        if (
            isinstance(expected_term_days, bool)
            or not isinstance(expected_term_days, int)
            or not 1 <= expected_term_days <= 1825
        ):
            raise ValueError(
                "expected_term_days must be an integer from 1 to 1825"
            )

        fee = advance * fee_pct / 100
        net_proceeds = advance - fee
        total_repayment = advance * factor
        finance_charge = total_repayment - advance
        total_cost = total_repayment - net_proceeds
        annualized_equivalent = (
            (total_repayment / net_proceeds) ** (365 / expected_term_days) - 1
        ) * 100
        return {
            "advance_usd": _money(advance),
            "factor_rate": factor,
            "expected_term_days": expected_term_days,
            "upfront_fee_usd": _money(fee),
            "net_cash_received_usd": _money(net_proceeds),
            "total_repayment_usd": _money(total_repayment),
            "factor_finance_charge_usd": _money(finance_charge),
            "total_cost_including_upfront_fee_usd": _money(total_cost),
            "lump_sum_equivalent_annualized_cost_pct_not_apr": _money(
                annualized_equivalent
            ),
            "warning": (
                "This is a simplified lump-sum equivalent, not an APR or lender "
                "disclosure. Actual daily/weekly remittances, holdbacks, fees, "
                "reconciliation rights and timing can materially change cost."
            ),
        }

    @staticmethod
    def calculate_equity_dilution(
        pre_money_valuation_usd: float,
        investment_usd: float,
        founder_ownership_pct: float = 100.0,
    ) -> dict[str, float]:
        pre_money = _number(
            "pre_money_valuation_usd",
            pre_money_valuation_usd,
            0.01,
        )
        investment = _number(
            "investment_usd",
            investment_usd,
            0.01,
        )
        founder_ownership = _number(
            "founder_ownership_pct",
            founder_ownership_pct,
            0.01,
            100,
        )
        dilution = investment / (pre_money + investment)
        return {
            "post_money_valuation_usd": _money(pre_money + investment),
            "new_investor_ownership_pct": _money(dilution * 100),
            "founder_ownership_before_pct": _money(founder_ownership),
            "founder_ownership_after_pct": _money(
                founder_ownership * (1 - dilution)
            ),
            "dilution_pct_of_existing_ownership": _money(dilution * 100),
        }
