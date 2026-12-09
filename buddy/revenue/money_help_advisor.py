"""Buddy Money Help & Opportunity Advisor.

Deterministic, explainable first-pass ranking for income, stability and support paths.
This module does not provide individualized investment/tax/legal advice, determine
benefit eligibility, underwrite credit, or initiate financial transactions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

Goal = Literal["emergency", "stabilize", "income", "career", "business", "credit", "general"]
Budget = Literal["zero", "under_100", "100_500", "over_500"]
Urgency = Literal["today", "this_week", "this_month", "long_term"]

@dataclass(frozen=True)
class MoneyHelpProfile:
    goal: Goal = "general"
    budget: Budget = "zero"
    urgency: Urgency = "this_month"
    hours_per_week: int = 5
    skills: tuple[str, ...] = ()
    assets: tuple[str, ...] = ()
    barriers: tuple[str, ...] = ()
    location_code: str | None = None
    wants_remote: bool = False
    risk_tolerance: Literal["low", "medium", "high"] = "low"

@dataclass(frozen=True)
class MoneyHelpOption:
    option_id: str
    title: str
    category: str
    description: str
    first_actions: tuple[str, ...]
    startup_cost: str
    time_to_first_result: str
    income_type: str
    actor_split: dict[str, tuple[str, ...]]
    cautions: tuple[str, ...] = ()
    requires_human_approval: bool = True
    evidence_required_before_claim: bool = True

@dataclass(frozen=True)
class RankedMoneyHelpOption:
    option: MoneyHelpOption
    score: int
    reasons: tuple[str, ...]

@dataclass(frozen=True)
class MoneyHelpPlan:
    profile_summary: dict
    ranked_options: tuple[RankedMoneyHelpOption, ...]
    urgent_safety_note: str
    disclaimers: tuple[str, ...] = (
        "Income, benefits, funding, credit outcomes and timelines are never guaranteed.",
        "Buddy provides education and planning, not individualized legal, tax, investment or lending advice.",
        "The user retains control of accounts, applications, contracts, spending and external messages.",
    )


OPTIONS = (
    MoneyHelpOption("emergency_support", "Emergency essentials and local support", "emergency",
        "Find food, shelter, utilities, transportation, healthcare access and local 211 referrals before suggesting paid solutions.",
        ("Identify the most urgent essential need and deadline.", "Search official state, county and 211 resources.", "Prepare a document checklist and call script."),
        "$0 to inquire", "Same day to several weeks; local availability varies", "In-kind support or public assistance",
        {"ai": ("Match needs to verified public programs", "Prepare call scripts and checklists"),
         "software": ("Track applications and deadlines with consent",),
         "robot": (), "human": ("Confirm facts, contact agencies and make final applications",)},
        ("Availability and eligibility are determined by each provider.",)),
    MoneyHelpOption("benefits_screen", "Public benefits and tax-credit screening", "benefits",
        "Screen for potentially relevant food, healthcare, housing, childcare, utility, disability, family and tax-credit programs.",
        ("Identify state/county and household circumstances without collecting secrets.", "Open the responsible agency's official screener.", "Review deadlines and renewal requirements."),
        "$0 to screen/apply", "Days to months; agency processing varies", "Public benefits or tax credits",
        {"ai": ("Map stated circumstances to program rules", "Explain document lists"),
         "software": ("Remind about renewals and missing documents",),
         "robot": (), "human": ("Verify eligibility and submit through the official agency",)},
        ("Screening is not an eligibility decision or award.",)),
    MoneyHelpOption("budget_cashflow", "Budget, cash-flow and bill calendar", "budgeting",
        "Build a realistic essentials-first budget, paycheck calendar, bill calendar and shortfall plan.",
        ("List income dates and essential bills.", "Separate needs, minimum obligations and flexible spending.", "Create a weekly cash-flow plan and check it against actual balances."),
        "$0", "Same day to one week", "Expense reduction and cash-flow stability",
        {"ai": ("Categorize redacted figures and compare scenarios"),
         "software": ("Build reminders and spreadsheet/dashboard"),
         "robot": (), "human": ("Confirm figures and choose trade-offs",)}),
    MoneyHelpOption("bill_relief", "Bill negotiation and hardship arrangements", "bills",
        "Prepare scripts and compare provider hardship plans, due-date changes, payment arrangements and assistance programs.",
        ("Prioritize shutoff, eviction, repossession or lapse deadlines.", "Find the provider's official hardship channel.", "Review any fees, interest and written terms before agreeing."),
        "$0 to inquire", "Same day to several weeks", "Avoided fees or deferred expenses",
        {"ai": ("Draft a truthful hardship request and call script"),
         "software": ("Track calls, promised terms and follow-up dates"),
         "robot": (), "human": ("Call, negotiate and approve any agreement",)},
        ("A payment plan can add fees or extend debt; read the terms.",)),
    MoneyHelpOption("debt_options", "Debt inventory and payoff options", "debt",
        "Organize debts, rates, minimums and due dates; compare avalanche, snowball and hardship options without promising savings.",
        ("List balances, APRs and minimums from user-provided/redacted records.", "Protect housing, utilities, food and secured essentials first.", "Compare repayment and nonprofit counseling options."),
        "$0 to organize; counseling varies", "One day to several weeks", "Interest-cost management",
        {"ai": ("Calculate scenarios and explain trade-offs"),
         "software": ("Maintain payoff schedule and reminders"),
         "robot": (), "human": ("Verify balances and approve creditor contact",)},
        ("Do not recommend a consolidation loan without total-cost and affordability checks.",)),
    MoneyHelpOption("credit_builder", "Lawful credit education and error review", "credit",
        "Explain reports, genuine-error disputes, payment habits, utilization and identity-theft recovery.",
        ("Use the authorized free report source.", "Review redacted entries for factual errors.", "Draft disputes only for verifiable inaccuracies and track responses."),
        "$0 to review", "Weeks to months; outcomes vary", "Credit-file accuracy and credit education",
        {"ai": ("Explain report fields and draft evidence-based letters"),
         "software": ("Track disputes and response deadlines"),
         "robot": (), "human": ("Verify every claim and submit disputes",)},
        ("No guaranteed score increases; accurate negative data cannot be removed just because it is unfavorable.",)),
    MoneyHelpOption("employment", "Jobs, fast-start work and career matching", "employment",
        "Match current skills, schedule, transport and preferences to jobs, temporary work and legitimate gig work.",
        ("Create a skills and availability inventory.", "Find verified employers and official application pages.", "Tailor a resume and prepare for interviews."),
        "$0 to search/apply; transport may cost", "Days to months; hiring varies", "Wages or contract income",
        {"ai": ("Match skills and tailor application drafts"),
         "software": ("Track applications and interview dates"),
         "robot": (), "human": ("Verify employer, interview and perform paid work",)}),
    MoneyHelpOption("training", "Free training and workforce funding", "training",
        "Find public workforce services, apprenticeships, tuition support and employer-sponsored training.",
        ("Identify target occupation and current skill gaps.", "Find local workforce center and funding eligibility rules.", "Ask the case manager about approved providers and supportive services."),
        "$0 to inquire; funding is eligibility-dependent", "Weeks to months", "Higher employability and potential wages",
        {"ai": ("Compare pathways and create study plans"),
         "software": ("Track enrollment, attendance and milestones"),
         "robot": (), "human": ("Confirm eligibility and enroll",)}),
    MoneyHelpOption("freelance_services", "Sell an existing skill as a service", "freelancing",
        "Package writing, design, bookkeeping support, repair, tutoring, editing or other demonstrable skills into a clear paid offer.",
        ("Choose one skill and customer type.", "Create a small portfolio sample.", "Set a transparent scope, price and delivery terms."),
        "$0 to low; depends on tools", "Days to weeks; customer acquisition uncertain", "Service fees",
        {"ai": ("Research demand and draft sample/proposal"),
         "software": ("Build portfolio, scheduling and invoicing workflow"),
         "robot": ("Only where physical tasks and registered hardware apply"),
         "human": ("Approve outreach, close clients and deliver accountable work",)},
        ("Check licensing, insurance, tax and platform rules for the service.",)),
    MoneyHelpOption("ai_microagency", "AI-assisted business services", "ai_business",
        "Offer a narrow outcome such as a booking workflow, document automation, local SEO audit, data cleanup or internal dashboard.",
        ("Interview a real customer about a costly repetitive problem.", "Build a local demo using synthetic or authorized data.", "Price a defined pilot and obtain written approval before outreach or deployment."),
        "$0 to low using local/open tools; hosting may cost", "Weeks; sales are uncertain", "Setup fee and/or recurring service revenue",
        {"ai": ("Research, draft, code and analyze"),
         "software": ("Run tested workflows, APIs and dashboards"),
         "robot": (), "human": ("Scope, sell, review, secure and support the deliverable",)},
        ("No income guarantee; protect client data and obtain permission before accessing systems.",)),
    MoneyHelpOption("app_factory", "Custom apps and workflow automation", "software_business",
        "Turn a verified customer workflow into a small app, integration, reporting tool or automation.",
        ("Map the workflow and success metric.", "Build and test a minimal sandbox prototype.", "Agree on security, ownership, maintenance and price before deployment."),
        "$0 to variable; hosting and APIs may cost", "Weeks to months", "Project fees and maintenance revenue",
        {"ai": ("Generate architecture, code and tests"),
         "software": ("Host, integrate, monitor and back up"),
         "robot": (), "human": ("Approve scope, access, launch and client obligations",)},
        ("Never use customer data or deploy to production without explicit authorization.",)),
    MoneyHelpOption("research_products", "Paid research and data products", "research",
        "Create useful, original reports from lawfully reusable public information or licensed datasets.",
        ("Find a narrow buyer problem.", "Verify source rights, freshness and methodology.", "Produce a sample with citations and clear limitations."),
        "$0 to low; data licensing may cost", "Weeks; demand uncertain", "Report, subscription or research fees",
        {"ai": ("Synthesize and explain evidence"),
         "software": ("Collect, validate and refresh permitted data"),
         "robot": (), "human": ("Validate conclusions, rights and buyer demand",)},
        ("Do not resell personal data, restricted data or content without reuse rights.",)),
    MoneyHelpOption("resale", "Carefully screened resale and arbitrage", "resale",
        "Evaluate lawful inventory opportunities using verified sold comparables, all fees, shipping, defects and realistic sell-through.",
        ("Start with items already owned or no-cost sourcing.", "Check completed sales and total costs.", "Do not buy until a human approves the full downside case."),
        "$0 if using owned items; otherwise variable", "Days to weeks; sale uncertain", "Resale margin",
        {"ai": ("Research comparables and calculate net scenarios"),
         "software": ("Monitor public listings and price alerts"),
         "robot": ("Only registered, safety-verified inspection/handling hardware"),
         "human": ("Inspect, buy, list, ship and handle disputes",)},
        ("No guaranteed resale; avoid counterfeit, stolen, recalled or unsafe goods.",)),
    MoneyHelpOption("contracts", "Government and institutional contracting", "procurement",
        "Find solicitations, assess fit, estimate bid costs and prepare a human-reviewed bid/no-bid decision.",
        ("Check registration and business readiness.", "Read the complete solicitation and amendments.", "Estimate labor, compliance, insurance, delivery and payment timing."),
        "$0 to search; bid costs vary", "Months or longer", "Contract revenue after award and performance",
        {"ai": ("Find and summarize notices and requirements"),
         "software": ("Track deadlines and build compliance matrices"),
         "robot": (), "human": ("Approve representations, sign, bid and deliver",)},
        ("A solicitation is not an award; never misrepresent qualifications.",)),
    MoneyHelpOption("grants_funding", "Grants, loans and non-debt funding routes", "funding",
        "Compare eligible grants, microloans, CDFIs, loan guarantees, prizes, equity, crowdfunding and technical assistance.",
        ("Define applicant type and project.", "Check eligibility and total funding cost.", "Compare repayment, dilution, matching funds and reporting obligations."),
        "$0 to research; application and matching costs vary", "Weeks to months or longer", "Grant, loan, investment, prize or in-kind support",
        {"ai": ("Match notices and prepare draft budgets"),
         "software": ("Track deadlines and requirements"),
         "robot": (), "human": ("Verify eligibility and approve applications or financing",)},
        ("Funding is not guaranteed; loans must be repaid; grants are not universal personal cash.",)),
    MoneyHelpOption("entrepreneurship", "Business launch and customer validation", "business",
        "Help turn a skill or idea into a validated offer, basic operating plan and first-customer pathway.",
        ("Interview prospective customers.", "Test a small offer before spending.", "Check registration, tax, licensing and insurance requirements."),
        "$0 to variable", "Weeks to months", "Business revenue",
        {"ai": ("Research market, draft plan and test pricing"),
         "software": ("Build a low-cost landing page and operations tools"),
         "robot": (), "human": ("Validate demand, own business and deliver service",)}),
    MoneyHelpOption("inventor", "Inventor, prototype and commercialization support", "innovation",
        "Map prototype, IP, university, SBIR/STTR, licensing and commercialization support pathways.",
        ("Document the problem and prototype status.", "Avoid public disclosure before checking IP strategy.", "Find relevant technical and commercialization programs."),
        "$0 to research; IP and prototype costs vary", "Months to years", "Licensing, investment, prize or product revenue",
        {"ai": ("Research prior art at a high level and compare programs"),
         "software": ("Prototype simulations and product demos"),
         "robot": ("Physical prototyping only with safe equipment"),
         "human": ("Own invention decisions and consult qualified IP counsel",)},
        ("Buddy does not provide a patentability opinion or legal advice.",)),
)

def _base_score(profile: MoneyHelpProfile, option: MoneyHelpOption) -> tuple[int, list[str]]:
    score, reasons = 30, []
    if profile.budget == "zero" and ("$0" in option.startup_cost or "no-cost" in option.description.lower()):
        score += 25; reasons.append("Can start with no or very little money")
    if profile.urgency in ("today", "this_week") and option.category in {"emergency", "benefits", "bills", "budgeting", "employment"}:
        score += 30; reasons.append("Addresses a near-term need")
    if profile.goal == "emergency" and option.category in {"emergency", "benefits", "bills"}:
        score += 40; reasons.append("Directly addresses urgent essentials")
    if profile.goal == "stabilize" and option.category in {"budgeting", "bills", "debt", "benefits", "credit"}:
        score += 35; reasons.append("Supports financial stability")
    if profile.goal == "income" and option.category in {"employment", "freelancing", "ai_business", "software_business", "resale"}:
        score += 35; reasons.append("Direct path to earning income")
    if profile.goal == "career" and option.category in {"employment", "training"}:
        score += 40; reasons.append("Matches career and training goal")
    if profile.goal == "business" and option.category in {"ai_business", "software_business", "business", "research", "procurement", "grants_and_funding"}:
        score += 40; reasons.append("Supports building a business")
    if profile.goal == "credit" and option.category in {"credit", "debt", "budgeting"}:
        score += 45; reasons.append("Matches credit and debt goal")
    if profile.wants_remote and option.category in {"ai_business", "software_business", "research", "freelancing"}:
        score += 12; reasons.append("Can often be performed remotely")
    if profile.hours_per_week < 5 and option.category in {"employment", "freelancing", "ai_business"}:
        score -= 8
    if profile.risk_tolerance == "low" and option.category in {"resale", "grants_and_funding", "procurement", "inventor"}:
        score -= 8; reasons.append("Has uncertain outcomes, costs or longer timelines")
    if profile.barriers:
        if "no_transport" in profile.barriers and option.category in {"ai_business", "software_business", "research"}:
            score += 8; reasons.append("Can reduce transportation dependence")
        if "housing_instability" in profile.barriers and option.category in {"emergency", "benefits", "bills"}:
            score += 15; reasons.append("Prioritizes housing-related stability")
    return max(0, min(score, 100)), reasons

def recommend_money_help(profile: MoneyHelpProfile, limit: int = 7) -> MoneyHelpPlan:
    if not isinstance(profile, MoneyHelpProfile):
        raise TypeError("profile must be MoneyHelpProfile")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= len(OPTIONS):
        raise ValueError("limit must be between 1 and the number of available options")
    if not 0 <= profile.hours_per_week <= 168:
        raise ValueError("hours_per_week must be between 0 and 168")
    if profile.location_code and (len(profile.location_code) != 2 or not profile.location_code.isalpha()):
        raise ValueError("location_code must be a two-letter state or territory code")
    ranked = []
    for option in OPTIONS:
        score, reasons = _base_score(profile, option)
        ranked.append(RankedMoneyHelpOption(option, score, tuple(reasons or ["Broadly useful option; confirm fit with the user"])))
    ranked.sort(key=lambda item: (-item.score, item.option.option_id))
    safety = ("If someone may lose housing, utilities, food, medication access or personal safety today, prioritize local emergency services and verified public/community assistance before business or debt products."
              if profile.urgency == "today" or profile.goal == "emergency" else
              "If an essential need becomes urgent, switch to emergency-support triage before income experiments.")
    return MoneyHelpPlan(asdict(profile), tuple(ranked[:limit]), safety)
