"""Offline public-service, workforce, funding, procurement, credit and inventor navigator.

This module creates evidence-backed checklists from a curated official-source catalog.
It does not determine legal eligibility, submit applications, access credit files,
register entities, bid on contracts, or provide legal/financial advice.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping
from urllib.parse import urlparse

LANES = frozenset({
    "public_benefits", "community_support", "workforce", "government_contracts",
    "grants_and_funding", "credit", "inventor_support",
})

@dataclass(frozen=True)
class ActionStep:
    step_id: str
    title: str
    description: str
    official_url: str
    user_action_required: bool = True

@dataclass(frozen=True)
class OpportunityPath:
    path_id: str
    lane: str
    title: str
    audience: str
    source_ids: tuple[str, ...]
    steps: tuple[ActionStep, ...]
    cautions: tuple[str, ...]
    eligibility_determined: bool = False
    application_submitted: bool = False


def validate_source_catalog(catalog: Mapping[str, Any]) -> list[dict[str, Any]]:
    if catalog.get("schema") != "dreamco.civic_opportunity_sources.v1":
        raise ValueError("Unsupported civic source catalog schema")
    sources = catalog.get("sources")
    if not isinstance(sources, list):
        raise ValueError("sources must be a list")
    seen: set[str] = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("each source must be an object")
        source_id = source.get("source_id")
        lane = source.get("lane")
        url = source.get("url")
        if not isinstance(source_id, str) or not source_id.strip() or source_id in seen:
            raise ValueError("source_id must be unique and non-empty")
        seen.add(source_id)
        if lane not in LANES:
            raise ValueError(f"unsupported source lane: {lane}")
        parsed = urlparse(url or "")
        if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError(f"{source_id}: source URL must be credential-free HTTPS")
        if source.get("authoritative") is not True:
            raise ValueError(f"{source_id}: curated sources must be explicitly marked official")
        if not source.get("title") or not source.get("purpose"):
            raise ValueError(f"{source_id}: title and purpose are required")
    return sources


def build_path(path_id: str, lane: str, title: str, audience: str,
               source_ids: list[str], steps: list[dict[str, str]],
               cautions: list[str]) -> OpportunityPath:
    """Build a reusable checklist; every step must cite an official HTTPS destination."""
    if lane not in LANES:
        raise ValueError(f"unsupported lane: {lane}")
    built_steps = []
    for index, item in enumerate(steps, start=1):
        url = item.get("official_url", "")
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("each action step requires an official HTTPS URL")
        built_steps.append(ActionStep(
            step_id=f"{path_id}-{index}", title=item["title"],
            description=item["description"], official_url=url,
        ))
    return OpportunityPath(
        path_id=path_id, lane=lane, title=title, audience=audience,
        source_ids=tuple(source_ids), steps=tuple(built_steps),
        cautions=tuple(cautions),
    )


def build_registration_checklist(kind: str) -> OpportunityPath:
    """Explain federal entity/grant registration without collecting credentials."""
    if kind == "federal_contracting":
        return build_path(
            "federal-contract-registration", "government_contracts",
            "Prepare to register for federal contracting",
            "Businesses and organizations seeking federal contract opportunities",
            ["sam-contracts", "sba-apex"],
            [
                {"title":"Define the business profile","description":"Prepare legal business name, physical address, entity type, tax information, ownership details, banking information and relevant NAICS/PSC codes. Do not paste sensitive identifiers into Buddy chat.","official_url":"https://sam.gov/content/entity-registration"},
                {"title":"Create or use Login.gov","description":"The authorized person creates and secures their own Login.gov account. Buddy must never ask for or store passwords, one-time codes or recovery codes.","official_url":"https://www.login.gov/"},
                {"title":"Register the entity in SAM.gov","description":"Complete the official entity registration and obtain a Unique Entity ID (UEI). Registration and renewal are free; beware of paid impersonator services.","official_url":"https://sam.gov/content/entity-registration"},
                {"title":"Complete representations and certifications","description":"Complete applicable assertions and maintain an active SAM registration. Verify all representations with the responsible business official.","official_url":"https://sam.gov/"},
                {"title":"Find bid-readiness help","description":"Contact an APEX Accelerator for no-cost or low-cost government-contracting counseling, registration help and bid-readiness support.","official_url":"https://www.apexaccelerators.us/"},
                {"title":"Search and qualify opportunities","description":"Search SAM.gov notices by NAICS, keywords, place of performance, set-aside, deadline and solicitation requirements. Check amendments and attachments.","official_url":"https://sam.gov/opportunities"},
            ],
            ["SAM.gov registration is free; never pay an unofficial service to obtain a UEI.",
             "A UEI alone is not the same as an active entity registration.",
             "A contract notice is not a grant. Bid only after reviewing the full solicitation and costs."],
        )
    if kind == "federal_grants":
        return build_path(
            "federal-grant-registration", "grants_and_funding",
            "Prepare an organization to apply for federal grants",
            "Eligible organizations; individuals only where a notice explicitly permits them",
            ["grants-search", "sam-contracts"],
            [
                {"title":"Confirm applicant eligibility first","description":"Read the specific Notice of Funding Opportunity. Confirm whether individuals, nonprofits, universities, tribal entities, local governments or for-profit businesses may apply.","official_url":"https://www.grants.gov/"},
                {"title":"Obtain the entity's UEI and active SAM registration","description":"The organization completes registration in SAM.gov and maintains an active status. Do not share credentials with Buddy.","official_url":"https://sam.gov/content/entity-registration"},
                {"title":"Create Grants.gov access","description":"Register the organization and have its EBiz Point of Contact assign the appropriate roles and Authorized Organization Representative (AOR).","official_url":"https://www.grants.gov/applicants"},
                {"title":"Build the application package","description":"Prepare the project narrative, budget, timeline, outcomes, required assurances, attachments and partner commitments exactly as the notice specifies.","official_url":"https://www.grants.gov/applicants"},
                {"title":"Submit through the required official channel","description":"The authorized representative reviews and submits before the deadline, then saves the confirmation and tracks agency requests.","official_url":"https://www.grants.gov/"},
            ],
            ["Most federal grants are not personal cash grants. Applicant type and program rules control.",
             "SBA says it does not provide grants to start or expand an ordinary small business; research, export, manufacturing and intermediary programs have specific rules.",
             "Registration is free. Never pay someone who guarantees a government grant."],
        )
    raise ValueError("kind must be federal_contracting or federal_grants")


def credit_improvement_steps() -> OpportunityPath:
    return build_path(
        "credit-foundation-plan", "credit", "Build a lawful credit-improvement action plan",
        "Consumers reviewing their own credit reports",
        ["annual-credit-report", "cfpb-credit-disputes", "ftc-credit-repair"],
        [
            {"title":"Get reports from all three bureaus","description":"Use the federally authorized site and review Equifax, Experian and TransUnion reports. Buddy should work from user-selected, redacted information only.","official_url":"https://www.annualcreditreport.com/"},
            {"title":"Inventory and verify every negative item","description":"Separate accurate information from errors, identity-theft items, duplicate accounts, wrong balances, incorrect dates and accounts that do not belong to the consumer.","official_url":"https://www.consumerfinance.gov/ask-cfpb/how-do-i-dispute-an-error-on-my-credit-report-en-314/"},
            {"title":"Dispute genuine errors with evidence","description":"Dispute with the credit bureau and the company that furnished the information. Keep copies and track response dates. Never dispute accurate information as a tactic.","official_url":"https://www.consumerfinance.gov/ask-cfpb/how-do-i-dispute-an-error-on-my-credit-report-en-314/"},
            {"title":"Protect payment history and manage balances","description":"Build a realistic on-time payment system, address past-due accounts, and compare revolving balances with limits. Avoid taking on unaffordable debt solely to chase a score.","official_url":"https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/"},
            {"title":"Check for identity theft and repair scams","description":"Use IdentityTheft.gov when appropriate. Avoid companies promising guaranteed score increases, removal of accurate negative items, or demanding illegal upfront fees.","official_url":"https://www.identitytheft.gov/"},
        ],
        ["No one can guarantee a score increase or a specific timeline.",
         "Accurate negative information generally cannot be erased simply because it is unfavorable.",
         "Only dispute genuine inaccuracies or identity-theft items supported by evidence; never dispute accurate information as a tactic.",
         "This is educational guidance, not a credit-repair legal opinion or lending approval prediction."],
    )


def serialize_path(path: OpportunityPath) -> dict[str, Any]:
    return asdict(path)


def build_state_benefit_checklist(state_code: str, catalog: Mapping[str, Any]) -> OpportunityPath:
    """Use a state-specific portal when catalogued; otherwise route to the official state directory."""
    code = state_code.strip().upper()
    if len(code) != 2 or not code.isalpha():
        raise ValueError("state_code must be a two-letter state or territory code")
    sources = validate_source_catalog(catalog)
    state_sources = [s for s in sources if s.get("state_code") == code and s.get("lane") == "public_benefits"]
    if state_sources:
        source = state_sources[0]
        return build_path(
            f"{code.lower()}-benefit-access", "public_benefits",
            f"{code} public-benefit application starting point", "Residents applying for state-administered benefits",
            [source["source_id"], "usa-benefits"],
            [
                {"title":"Review the official state portal","description":"Use the state's own eligibility screener and program directory. Program availability and eligibility are determined by the responsible agency.","official_url":source["url"]},
                {"title":"Check related programs together","description":"Look for food, health coverage, child care, housing, utility, employment, disability and family supports that may use a shared application.","official_url":source["url"]},
                {"title":"Prepare documents privately","description":"Gather only the documents the agency requests. Keep Social Security numbers, account credentials and financial records in the official portal, not in Buddy chat.","official_url":source["url"]},
                {"title":"Apply and track agency requests","description":"The resident reviews, submits and saves the confirmation. Follow up on interviews, verification requests, renewals and appeal deadlines.","official_url":source["url"]},
            ],
            ["A screener is not an approval. Only the agency decides eligibility.",
             "Use 211 for local programs that are not covered by the state portal.",
             "Buddy does not submit the application or retain credentials."],
        )
    return build_path(
        f"{code.lower()}-benefit-access", "public_benefits",
        f"{code} state benefit discovery", "Residents looking for state-administered assistance",
        ["usa-benefits", "usa-benefit-finder"],
        [
            {"title":"Find the official state social-services agency","description":"Use the federal state-agency directory to locate the responsible state department and benefit portal.","official_url":"https://www.usa.gov/state-social-services"},
            {"title":"Check federal and state benefit categories","description":"Review food, health, housing, utilities, disability, family, education, employment, disaster and veterans programs.","official_url":"https://www.usa.gov/benefits"},
            {"title":"Find local community support","description":"Search or call 211 for local nonprofits, emergency assistance, food, housing, transportation and referrals.","official_url":"https://211.org/"},
        ],
        ["State and local program names, funding and application processes vary.",
         "Only the responsible agency can determine eligibility."],
    )


def funding_strategy_candidates(profile: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return unranked funding categories with fit reasons and diligence prompts."""
    raw_purposes = profile.get("uses_of_funds", [])
    if not isinstance(raw_purposes, (list, tuple, set)):
        raw_purposes = []
    purpose = {str(v).strip().lower() for v in raw_purposes}
    entity = str(profile.get("entity_type", "unknown")).lower()
    stage = str(profile.get("business_stage", "idea")).lower()
    candidates: list[dict[str, Any]] = []

    def add(category: str, reason: str, questions: list[str], source_ids: list[str]) -> None:
        candidates.append({
            "category": category, "why_it_may_fit": reason,
            "diligence_questions": questions, "source_ids": source_ids,
            "eligibility_determined": False, "approval_or_award_guaranteed": False,
        })

    add("public_benefits_and_support", "Household support can protect personal stability while a person trains, searches for work or starts a business.", ["Which household needs and state/local rules apply?", "Are there reporting, renewal or income-change duties?"], ["usa-benefit-finder", "211-local"])
    if purpose.intersection({"training", "certification", "reskilling", "apprenticeship"}) or stage in {"jobseeker", "career_change"}:
        add("workforce_training_support", "Training and supportive services may be available through workforce programs for eligible participants.", ["Is the provider/program approved locally?", "Can WIOA or another workforce program cover this training before enrollment?"], ["careeronestop-ajc", "careeronestop-training"])
    if profile.get("research_and_development") is True or purpose.intersection({"research", "prototype", "testing", "technology_development"}):
        add("competitive_research_grants", "Research and development work may align with agency research priorities and competitive innovation programs.", ["Does the specific notice allow this applicant type?", "What milestones, matching funds, IP terms and reporting apply?"], ["grants-search", "sbir-sttr"])
    if entity in {"nonprofit", "university", "tribal", "local_government", "school"} or profile.get("public_benefit_project") is True:
        add("mission_aligned_grants", "Some grant programs fund eligible public-purpose organizations and projects.", ["Is the applicant type explicitly eligible?", "Are indirect costs, match and sustainability requirements feasible?"], ["grants-search"])
    if profile.get("exporting") is True or "export" in purpose:
        add("export_assistance", "Export development and trade support may be available through specialized programs.", ["Is the business eligible and export-ready?", "What market, compliance and match requirements apply?"], ["sba-funding"])
    if profile.get("disaster_recovery") is True:
        add("disaster_recovery_financing", "Disaster-related public assistance and low-interest recovery financing may be available after qualifying events.", ["Is the location and loss covered by an active declaration/program?", "Can the applicant document loss and repayment capacity?"], ["usa-benefits", "sba-funding"])
    if profile.get("seeking_contract_revenue") is True or "fulfill_contract" in purpose:
        add("government_contracts_and_subcontracts", "Selling goods or services to public agencies can create earned revenue rather than grant funding.", ["Does the business meet the solicitation's requirements?", "Can it price delivery, insurance, bonding, working capital and compliance?"], (["sam-contracts", "sba-apex", "wi-esupplier"] if str(profile.get("state_code", "")).upper() == "WI" else ["sam-contracts", "sba-apex"]))
    if profile.get("repayment_capacity") is True or purpose.intersection({"equipment", "inventory", "working_capital", "real_estate", "acquisition"}):
        add("loans_and_microloans", "Debt financing may fit a defined use when repayment cash flow and total borrowing cost are supportable.", ["What is the APR, fees, collateral, guarantee and full payment schedule?", "Can the business repay under a downside scenario?"], ["sba-funding"])
    if profile.get("repayment_capacity") is True or profile.get("seeking_community_lender") is True:
        add("community_development_finance", "A certified CDFI or community lender may offer locally focused financing and technical support.", ["Does the CDFI serve this geography and business type?", "What are the full APR, fees, collateral and repayment terms?"], ["cdfi-fund"])
    if profile.get("rural_location") is True:
        add("rural_business_programs", "USDA Rural Development offers selected rural business grants, loans, guarantees and technical assistance through specific programs and intermediaries.", ["Is the address in an eligible rural area?", "Is this applicant type eligible directly, or must an intermediary apply?", "What match, job creation and reporting rules apply?"], ["usda-rural-business", "usda-wisconsin-programs"])
    if str(profile.get("state_code", "")).upper() == "WI":
        add("wisconsin_economic_development", "Wisconsin economic-development resources include technical assistance, community-run small-business support grants and investor tax-credit programs with separate eligibility.", ["Is the program accepting applications and does it fund the business directly or an intermediary?", "Does the company meet size, location, industry and certification requirements?"], ["wedc-small-business", "wedc-sbdg"])
    if profile.get("willing_to_share_equity") is True:
        add("equity_investment", "Equity capital may fit a growth plan when the owner is willing to share ownership and governance.", ["What dilution, control, valuation and investor rights apply?", "Does the business have a credible scale and exit strategy?"], ["sba-funding", "wedc-small-business"] if str(profile.get("state_code", "")).upper() == "WI" else ["sba-funding"])
    if profile.get("has_audience_or_customer_community") is True:
        add("crowdfunding_and_preorders", "An existing community may support a transparent campaign or lawful preorder.", ["Can the project fulfill rewards and refunds?", "What platform, tax, consumer-protection and securities rules apply?"], ["sba-funding"])
    add("in_kind_and_technical_assistance", "Mentoring, shared facilities, technical assistance, procurement counseling and donated services can reduce startup costs without adding debt.", ["What services are free, subsidized or fee-based?", "Are there geographic, demographic or industry eligibility rules?"], ["sba-counseling", "sba-apex", "uspto-probono"])
    add("prizes_and_challenges", "A public challenge or industry competition may offer cash awards, pilot access or technical validation.", ["What IP license or rights does the challenge require?", "Are there entry costs, milestones or restrictions?"], ["sbir-sttr", "grants-search"])
    return candidates



def rank_profile_matched_opportunities(
    profile: Mapping[str, Any], opportunities: list[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """Rank source-backed opportunities against user-approved facts, never decide eligibility.

    Opportunity records may contain: opportunity_id, title, opportunity_type,
    official_url, source_checked_at, eligible_applicant_types, eligible_states,
    eligible_industries, allowed_uses_of_funds, required_capabilities,
    min_amount, max_amount, deadline, repayment_required and match_required.
    Missing criteria are reported as unknown, not treated as a match.
    """
    if not isinstance(opportunities, list):
        raise ValueError("opportunities must be a list")
    applicant = str(profile.get("applicant_type", "")).strip().lower()
    state = str(profile.get("state_code", "")).strip().upper()
    industries = {str(v).strip().upper() for v in profile.get("industry_codes", []) if str(v).strip()}
    uses = {str(v).strip().lower() for v in profile.get("uses_of_funds", []) if str(v).strip()}
    capabilities = {str(v).strip().lower() for v in profile.get("capabilities", []) if str(v).strip()}
    requested_amount = profile.get("funding_amount")
    results: list[dict[str, Any]] = []

    for item in opportunities:
        if not isinstance(item, Mapping):
            raise ValueError("each opportunity must be a mapping")
        opportunity_id = str(item.get("opportunity_id", "")).strip()
        title = str(item.get("title", "")).strip()
        opportunity_type = str(item.get("opportunity_type", "")).strip()
        url = str(item.get("official_url", "")).strip()
        parsed = urlparse(url)
        if not opportunity_id or not title or not opportunity_type:
            raise ValueError("each opportunity requires an id, title and type")
        if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError(f"{opportunity_id}: official_url must be credential-free HTTPS")
        if not item.get("source_checked_at"):
            raise ValueError(f"{opportunity_id}: source_checked_at is required")

        score = 0
        reasons: list[str] = []
        unknowns: list[str] = []
        conflicts: list[str] = []

        eligible_types = item.get("eligible_applicant_types")
        if eligible_types:
            allowed = {str(v).strip().lower() for v in eligible_types}
            if applicant and applicant in allowed:
                score += 30
                reasons.append("Applicant type appears in the published eligible-applicant list.")
            elif applicant:
                conflicts.append("Applicant type does not appear in the published eligible-applicant list.")
            else:
                unknowns.append("Applicant type is needed to compare published applicant rules.")
        else:
            unknowns.append("Eligible applicant types were not supplied in the opportunity record.")

        eligible_states = item.get("eligible_states")
        if eligible_states:
            allowed_states = {str(v).strip().upper() for v in eligible_states}
            if state and (state in allowed_states or "US" in allowed_states or "ALL" in allowed_states):
                score += 20
                reasons.append("User location appears within the published service area.")
            elif state:
                conflicts.append("User location is outside the published service area.")
            else:
                unknowns.append("State or service location is needed.")
        else:
            unknowns.append("Geographic eligibility was not supplied.")

        allowed_uses = item.get("allowed_uses_of_funds")
        if allowed_uses:
            permitted = {str(v).strip().lower() for v in allowed_uses}
            if uses.intersection(permitted):
                score += 20
                reasons.append("At least one stated funding purpose matches a published use.")
            elif uses:
                conflicts.append("The stated funding purpose does not match the published allowed uses.")
            else:
                unknowns.append("Funding purpose is needed.")
        else:
            unknowns.append("Allowed uses of funds were not supplied.")

        eligible_industries = item.get("eligible_industries")
        if eligible_industries:
            allowed = {str(v).strip().upper() for v in eligible_industries}
            if industries.intersection(allowed):
                score += 15
                reasons.append("An industry code matches the published industry list.")
            elif industries:
                conflicts.append("No supplied industry code matches the published industry list.")
            else:
                unknowns.append("Industry code is needed.")
        else:
            unknowns.append("Industry restrictions were not supplied.")

        required_capabilities = {str(v).strip().lower() for v in item.get("required_capabilities", [])}
        if required_capabilities:
            if required_capabilities.issubset(capabilities):
                score += 15
                reasons.append("The profile lists all stated capability requirements.")
            else:
                missing = sorted(required_capabilities - capabilities)
                unknowns.append("Confirm required capabilities: " + ", ".join(missing))
        else:
            score += 5
            reasons.append("No additional capability requirements were listed in the supplied record.")

        if item.get("repayment_required") is True and profile.get("repayment_capacity") is False:
            conflicts.append("The opportunity requires repayment, while the profile says repayment capacity is not available.")
        elif item.get("repayment_required") is True and profile.get("repayment_capacity") is not True:
            unknowns.append("Repayment capacity and full borrowing costs need review.")
        if item.get("match_required") is True and profile.get("match_funds_available") is not True:
            unknowns.append("The opportunity may require match funds; confirm the amount and availability.")

        if isinstance(requested_amount, (int, float)):
            minimum, maximum = item.get("min_amount"), item.get("max_amount")
            if isinstance(minimum, (int, float)) and requested_amount < minimum:
                conflicts.append("Requested amount is below the published minimum.")
            elif isinstance(maximum, (int, float)) and requested_amount > maximum:
                conflicts.append("Requested amount exceeds the published maximum.")
            elif isinstance(minimum, (int, float)) or isinstance(maximum, (int, float)):
                score += 5
                reasons.append("Requested amount is within the supplied published range.")
        else:
            unknowns.append("Requested funding amount was not supplied or is not numeric.")

        status = "not_a_fit_based_on_published_rules" if conflicts else (
            "possible_fit_needs_review" if score >= 30 else "insufficient_information"
        )
        results.append({
            "opportunity_id": opportunity_id,
            "title": title,
            "opportunity_type": opportunity_type,
            "official_url": url,
            "source_checked_at": item["source_checked_at"],
            "match_score": min(score, 100),
            "match_status": status,
            "match_reasons": reasons,
            "missing_or_unverified": unknowns,
            "published_rule_conflicts": conflicts,
            "eligibility_determined": False,
            "approval_or_award_guaranteed": False,
            "next_step": "Review the official notice and confirm missing facts with the responsible agency, lender or contracting office."
        })
    return sorted(results, key=lambda result: (result["match_status"] != "possible_fit_needs_review", -result["match_score"], result["title"].lower()))


def inventor_commercialization_roadmap() -> OpportunityPath:
    return build_path(
        "inventor-commercialization-roadmap", "inventor_support",
        "Protect, validate and commercialize an invention",
        "Independent inventors, research teams and technology startups",
        ["uspto-probono", "sbir-sttr", "uspto-patents"],
        [
            {"title":"Keep unpublished details controlled","description":"Record dated invention notes and contributors. Avoid public disclosure until IP implications have been reviewed with a qualified patent professional; do not paste trade secrets or enabling technical details into public chats.","official_url":"https://www.uspto.gov/patents/basics/using-legal-services/pro-bono/inventors"},
            {"title":"Validate the problem and market","description":"Interview prospective customers without disclosing confidential implementation details. Identify competing products, buyer, price, procurement needs and measurable value.","official_url":"https://www.sba.gov/counseling"},
            {"title":"Assess intellectual-property routes","description":"Discuss patentability, prior art, provisional/nonprovisional strategy, trademarks, copyright, trade secrets, ownership and assignment with qualified counsel.","official_url":"https://www.uspto.gov/patents"},
            {"title":"Find affordable IP support","description":"Check USPTO Patent Pro Bono eligibility, law-school clinics and Patent and Trademark Resource Centers. Confirm program scope, fees and filing costs directly.","official_url":"https://www.uspto.gov/patents/basics/using-legal-services/pro-bono/inventors"},
            {"title":"Match R&D to non-dilutive opportunities","description":"For eligible technology small businesses, review SBIR/STTR agency topics, phase requirements, commercialization expectations and IP terms.","official_url":"https://www.sbir.gov/"},
            {"title":"Build a prototype and commercialization plan","description":"Define prototype milestones, testing, manufacturing, regulatory needs, cost of goods, licensing or direct-sales model, partners and customer validation.","official_url":"https://www.sba.gov/counseling"},
        ],
        ["A patent is not a guarantee of commercial success or funding.",
         "Pro bono patent eligibility and availability vary; filing fees may still apply.",
         "Never assume a grant, competition or accelerator preserves all IP rights; review its terms first."],
    )


def business_launch_checklist() -> OpportunityPath:
    return build_path(
        "business-launch-foundations", "grants_and_funding",
        "Build an entrepreneurship and government-market readiness foundation",
        "New and existing small businesses, solo founders and community entrepreneurs",
        ["sba-counseling", "sam-contracts", "sba-apex"],
        [
            {"title":"Validate a customer problem","description":"Define the customer, urgent problem, competing alternatives, willingness to pay and a low-cost test before taking on debt.","official_url":"https://www.sba.gov/business-guide/plan-your-business"},
            {"title":"Choose a legal and tax structure","description":"Compare sole proprietorship, LLC, partnership and corporation implications with qualified tax/legal help. Check state and local registration, permits and licenses.","official_url":"https://www.sba.gov/business-guide/launch-your-business"},
            {"title":"Set up financial records","description":"Separate business and personal records, establish bookkeeping, track cash flow, understand taxes and prepare realistic unit economics.","official_url":"https://www.sba.gov/business-guide/manage-your-business"},
            {"title":"Get counseling and technical assistance","description":"Contact an SBDC, SCORE, Women's Business Center, VBOC or relevant APEX Accelerator for local mentoring and readiness support.","official_url":"https://www.sba.gov/counseling"},
            {"title":"Prepare to sell to government","description":"Create a capability statement, identify NAICS/NIGP/PSC codes, research agency buyers and register only where the business is ready to pursue solicitations.","official_url":"https://sam.gov/opportunities"},
            {"title":"Build a funding stack without confusing products","description":"Compare grants, contracts, loans, guarantees, equity, crowdfunding, prizes and in-kind assistance separately. Model repayment, dilution, match and compliance costs.","official_url":"https://www.sba.gov/funding-programs"},
        ],
        ["Do not form an entity or borrow money solely because a program advertises funding.",
         "Business licenses, tax obligations and entity rules vary by state, locality and industry.",
         "Buddy prepares checklists and drafts; the owner and qualified professionals verify and submit."],
    )


def build_community_support_checklist() -> OpportunityPath:
    return build_path(
        "community-211-support", "community_support",
        "Find local help through 211 and community providers",
        "People seeking local food, housing, utility, health, transportation, childcare or crisis referrals",
        ["211-local", "usa-benefits"],
        [
            {"title":"Identify the most urgent need","description":"Describe the type of help needed, location, household size and urgency without sharing account numbers or sensitive identity details in Buddy chat.","official_url":"https://211.org/get-help-0"},
            {"title":"Contact the local 211 agency","description":"Call 211 or use the local directory to ask about available programs, eligibility, waitlists, documents, hours and application steps. Local service databases differ.","official_url":"https://211.org/about-us/your-local-211"},
            {"title":"Ask for referrals beyond one program","description":"Ask the specialist to check related food, housing, utility, health, transportation, childcare, legal aid, employment and emergency assistance options.","official_url":"https://211.org/"},
            {"title":"Verify and follow up","description":"Contact the provider directly to confirm current funding, service availability, eligibility, deadlines and any costs before relying on a referral.","official_url":"https://211.org/get-help-0"},
        ],
        ["211 is a referral and information service; it does not itself approve every benefit.",
         "Local hours, channels, directories and eligibility vary by area.",
         "For immediate danger or a medical emergency, use emergency services rather than waiting for a referral."],
    )


def build_workforce_support_checklist() -> OpportunityPath:
    return build_path(
        "american-job-center-wioa", "workforce",
        "Use an American Job Center to find work, training and supportive services",
        "Job seekers, dislocated workers, young adults and people changing careers",
        ["careeronestop-ajc", "careeronestop-training"],
        [
            {"title":"Find the nearest American Job Center","description":"Search for a local center and ask which services are available in person, by phone or online.","official_url":"https://www.careeronestop.org/LocalHelp/AmericanJobCenters/american-job-centers.aspx"},
            {"title":"Request a skills and needs assessment","description":"Ask for career counseling, skills assessment, labor-market information, resume and interview help, job matching and an individualized employment plan.","official_url":"https://www.careeronestop.org/LocalHelp/AmericanJobCenters/american-job-centers.aspx"},
            {"title":"Ask about WIOA before paying for training","description":"Ask whether the participant may qualify for Workforce Innovation and Opportunity Act (WIOA) Adult, Dislocated Worker or Youth services and whether the selected training provider and program are approved locally.","official_url":"https://www.careeronestop.org/News/NewsandAwards/funding-sources-for-training.aspx"},
            {"title":"Check supportive services and other funding","description":"Ask about transportation, childcare, tools, uniforms, work expenses, SNAP Employment and Training, Pell, apprenticeships and other supports that may apply.","official_url":"https://www.careeronestop.org/News/NewsandAwards/funding-sources-for-training.aspx"},
            {"title":"Get written next steps","description":"Ask for eligibility documents, deadlines, training approval, contact person and a written list of any costs not covered before enrolling.","official_url":"https://www.careeronestop.org/LocalHelp/AmericanJobCenters/american-job-centers.aspx"},
        ],
        ["WIOA eligibility and funding are determined by the local workforce area.",
         "Do not assume a training course will be reimbursed if enrolled before approval.",
         "Services vary by American Job Center."],
    )


def build_wisconsin_vendor_checklist(catalog: Mapping[str, Any]) -> OpportunityPath:
    sources = validate_source_catalog(catalog)
    vendor = next((s for s in sources if s.get("source_id") == "wi-esupplier"), None)
    bids = next((s for s in sources if s.get("source_id") == "wi-vendornet"), None)
    if not vendor or not bids:
        raise ValueError("Wisconsin vendor sources are missing from the curated catalog")
    return build_path(
        "wisconsin-state-vendor-registration", "government_contracts",
        "Register to sell to Wisconsin state and participating local government buyers",
        "Businesses and organizations seeking Wisconsin public-sector procurement opportunities",
        ["wi-esupplier", "wi-vendornet"],
        [
            {"title":"Create a MyWisconsin ID","description":"Use the official eSupplier portal to create the identity needed for vendor access. Keep the password and MFA codes private.","official_url":"https://eSupplier.wi.gov/"},
            {"title":"Register as a bidder in eSupplier","description":"Complete the vendor profile and business registration steps. Wisconsin says vendor registration is free.","official_url":vendor["url"]},
            {"title":"Select accurate NIGP commodity and service codes","description":"Choose accurate National Institute of Governmental Purchasing (NIGP) commodity and service codes matching what the business can actually deliver so relevant bid notifications can be routed to the vendor.","official_url":vendor["url"]},
            {"title":"Search eSupplier and VendorNet notices","description":"Review the full solicitation, scope, insurance, deadlines, delivery location, bid format and submission instructions.","official_url":bids["url"]},
            {"title":"Prepare and submit a compliant response","description":"The business owner reviews pricing, capacity and representations, then submits through the exact portal and process stated in the solicitation.","official_url":"https://eSupplier.wi.gov/"},
        ],
        ["Registration does not guarantee a contract or award.",
         "Some construction and other procurement categories use separate portals and rules.",
         "Only submit a bid the business can fulfill at a sustainable price."],
    )


def build_federal_benefit_checklist() -> OpportunityPath:
    return build_path(
        "federal-benefit-discovery", "public_benefits",
        "Find and apply for federal benefits and public assistance",
        "Individuals and households exploring federal and state-administered assistance",
        ["usa-benefit-finder", "usa-benefits", "usa-state-social", "irs-tax-credits", "211-local"],
        [
            {"title":"Screen by life situation and need","description":"Use the official Benefit Finder to explore categories including children and families, disability, disaster, education, food, health, housing and utilities, jobs and unemployment, veterans, retirement and cash assistance.","official_url":"https://www.usa.gov/benefit-finder"},
            {"title":"Follow the official program page","description":"Open the specific program's official page and check current eligibility, residency, income/resource rules, work requirements, application method and deadlines.","official_url":"https://www.usa.gov/benefits"},
            {"title":"Find the responsible state or tribal agency","description":"Many programs are administered locally. Use the official state social-services directory to find the agency and application portal for the applicant's state or tribe.","official_url":"https://www.usa.gov/state-social-services"},
            {"title":"Prepare only the requested evidence","description":"Review the program checklist for identity, household, income, housing, disability, employment or other proof. Keep sensitive records in the official agency portal, not in Buddy chat.","official_url":"https://www.usa.gov/benefits"},
            {"title":"Submit, complete interviews and track notices","description":"The applicant submits through the official agency channel, completes required interviews or verification, tracks renewals and responds to notices. Ask about appeal rights if denied or reduced.","official_url":"https://www.usa.gov/benefits"},
            {"title":"Find local help alongside government programs","description":"Contact 211 for community referrals, emergency resources, nonprofits and services that may fill gaps while an agency decision is pending.","official_url":"https://211.org/"},
        ],
        ["The Benefit Finder is a screening tool, not an eligibility determination or approval.",
         "Federal, state, tribal, county and municipal programs have different rules and application channels.",
         "Do not pay an unofficial company to apply for ordinary public benefits; use the responsible agency."],
    )



def build_jurisdiction_service_checklist(
    jurisdiction_id: str, lane: str, catalog: Mapping[str, Any]
) -> OpportunityPath:
    """Build an official-source checklist for one exact city, county or state jurisdiction."""
    if not isinstance(jurisdiction_id, str) or not jurisdiction_id.strip():
        raise ValueError("jurisdiction_id is required")
    if lane not in LANES:
        raise ValueError(f"unsupported lane: {lane}")
    sources = validate_source_catalog(catalog)
    matched = [
        source for source in sources
        if source.get("jurisdiction_id") == jurisdiction_id and source.get("lane") == lane
    ]
    if not matched:
        raise ValueError(f"no curated {lane} sources found for {jurisdiction_id}")
    steps = [
        {
            "title": f"Review {source['title']}",
            "description": (
                f"{source['purpose']} Check the source for current service availability, "
                "eligibility, application requirements, fees and deadlines before acting."
            ),
            "official_url": source["url"],
        }
        for source in matched
    ]
    cautions = [
        "A listed official source is a discovery route, not proof that a service is open or that the applicant qualifies.",
        "Verify the current program page, responsible office, fees, deadlines and appeal route before relying on it.",
        "Buddy may prepare a checklist, but the user controls portal login, attestations, submissions and payments.",
    ]
    if lane == "government_contracts":
        cautions.append("Check every solicitation, amendment, insurance/bonding requirement and place-of-performance rule before bidding.")
    if lane == "grants_and_funding":
        cautions.append("Distinguish grants to individuals from grants restricted to eligible organizations, local partners or public projects.")
    slug = jurisdiction_id.lower().replace("_", "-")
    return build_path(
        f"{slug}-{lane.replace('_', '-')}",
        lane,
        f"Official {jurisdiction_id} {lane.replace('_', ' ')} starting points",
        "People, businesses and organizations seeking services in this jurisdiction",
        [source["source_id"] for source in matched],
        steps,
        cautions,
    )


def _county_lookup_key(value: str) -> str:
    """Accept canonical county names with or without a trailing 'County'."""
    normalized = " ".join(value.strip().casefold().split())
    return normalized[:-7].strip() if normalized.endswith(" county") else normalized


def build_county_211_checklist(
    state_code: str, county_name: str, registry: Mapping[str, Any]
) -> OpportunityPath:
    """Build a county-specific 211 path only when the registry explicitly lists that county."""
    if not isinstance(state_code, str) or len(state_code.strip()) != 2 or not state_code.strip().isalpha():
        raise ValueError("state_code must be a two-letter code")
    if not isinstance(county_name, str) or not county_name.strip():
        raise ValueError("county_name is required")
    if registry.get("schema") != "dreamco.buddy.211_coverage_registry.v1":
        raise ValueError("unsupported 211 coverage registry schema")
    operators = registry.get("operators")
    if not isinstance(operators, list):
        raise ValueError("211 registry operators must be a list")
    matches = []
    for operator in operators:
        if not isinstance(operator, dict):
            continue
        official_url = operator.get("official_url", "")
        parsed = urlparse(official_url)
        if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            continue
        for area in operator.get("coverage_areas", []):
            if not isinstance(area, dict):
                continue
            if (
                str(area.get("state_code", "")).upper() == state_code.strip().upper()
                and _county_lookup_key(str(area.get("county_name", ""))) == _county_lookup_key(county_name)
                and area.get("coverage_status") == "verified"
            ):
                matches.append((operator, area))
    if not matches:
        raise ValueError(f"211 coverage is not catalogued for {county_name}, {state_code.strip().upper()}")
    operator, area = matches[0]
    contact = operator.get("public_contact", {})
    phone = contact.get("phone") if isinstance(contact, dict) else None
    statewide_phone = contact.get("statewide_access") if isinstance(contact, dict) else None
    verification_url = area.get("verification_source_url", "")
    verified_parsed = urlparse(verification_url)
    if verified_parsed.scheme != "https" or not verified_parsed.netloc:
        raise ValueError("211 coverage record requires an official HTTPS verification source")
    category_status = area.get("category_verification_status", "unknown")
    cautions = [
        "211 is a referral service; the provider or agency determines current availability and eligibility.",
        "County-level coverage does not prove that every ZIP code or every service category is available.",
        "Do not treat a referral as an application, approval, funding award or emergency response.",
    ]
    if category_status != "verified":
        cautions.append("Service-category coverage has not been separately verified for this county; ask the 211 specialist to confirm the exact need.")
    steps = [
        {
            "title": f"Contact the listed 211 operator for {county_name}",
            "description": (
                f"Ask {operator.get('name', 'the listed 211 operator')} about the exact service need, "
                f"ZIP code, intake status and next steps. Regional phone: {phone or 'not listed'}. "
                f"Statewide access: {statewide_phone or 'check the official portal'}."
            ),
            "official_url": operator["official_url"],
        },
        {
            "title": "Search the official local 211 directory",
            "description": "Search by ZIP code and need, then confirm the provider's current hours, eligibility, documents, costs and availability directly.",
            "official_url": operator["official_url"],
        },
        {
            "title": "Verify the county coverage record",
            "description": "Review the official regional coverage listing. If the user's county or exact service is not listed, do not infer coverage from a neighboring county.",
            "official_url": verification_url,
        },
    ]
    return build_path(
        f"{state_code.strip().lower()}-{county_name.strip().lower().replace(' ', '-')}-211",
        "community_support",
        f"211 community-service referrals for {county_name}, {state_code.strip().upper()}",
        "Residents seeking local community services and referrals",
        [operator["operator_id"]],
        steps,
        cautions,
    )


def build_jurisdiction_chain_checklist(
    jurisdiction_ids: list[str], lane: str, catalog: Mapping[str, Any]
) -> dict[str, Any]:
    """Build one checklist across an explicitly supplied local-to-global jurisdiction chain."""
    if not isinstance(jurisdiction_ids, list) or not jurisdiction_ids:
        raise ValueError("jurisdiction_ids must be a non-empty list")
    if lane not in LANES:
        raise ValueError(f"unsupported lane: {lane}")
    ordered_ids: list[str] = []
    for jurisdiction_id in jurisdiction_ids:
        if not isinstance(jurisdiction_id, str) or not jurisdiction_id.strip():
            raise ValueError("each jurisdiction ID must be a non-empty string")
        normalized_id = jurisdiction_id.strip()
        if normalized_id in ordered_ids:
            raise ValueError(f"duplicate jurisdiction ID: {normalized_id}")
        ordered_ids.append(normalized_id)

    sources = validate_source_catalog(catalog)
    source_ids: list[str] = []
    covered: list[str] = []
    unmapped: list[str] = []
    steps: list[dict[str, str]] = []
    for jurisdiction_id in ordered_ids:
        matched = [
            source for source in sources
            if source.get("jurisdiction_id") == jurisdiction_id and source.get("lane") == lane
        ]
        if not matched:
            unmapped.append(jurisdiction_id)
            continue
        covered.append(jurisdiction_id)
        for source in matched:
            source_id = source["source_id"]
            if source_id in source_ids:
                continue
            source_ids.append(source_id)
            steps.append({
                "jurisdiction_id": jurisdiction_id,
                "title": f"Review {source['title']}",
                "description": (
                    f"{source['purpose']} Check the source for current availability, "
                    "applicant type, eligibility, fees, deadlines and application requirements."
                ),
                "official_url": source["url"],
            })
    if not source_ids:
        raise ValueError(f"no curated {lane} sources found in the supplied jurisdiction chain")
    cautions = [
        "Only the exact jurisdiction IDs supplied by the caller were searched; no nearby city, county, state or country coverage was inferred.",
        "A listed source is a discovery route, not proof of eligibility, open application status, award, loan approval or contract award.",
        "The user must review current official terms and approve every submission, signature, payment or credit inquiry.",
        "Multilateral opportunities may require country eligibility, local partners, consortia, accredited entities or place-of-performance rules.",
    ]
    if unmapped:
        cautions.append("Some requested jurisdiction levels have no curated source in this lane; those gaps are returned explicitly.")
    return {
        "lane": lane,
        "jurisdiction_chain": ordered_ids,
        "covered_jurisdictions": covered,
        "unmapped_jurisdictions": unmapped,
        "source_ids": source_ids,
        "steps": steps,
        "cautions": cautions,
        "application_submitted": False,
        "eligibility_determined": False,
    }
