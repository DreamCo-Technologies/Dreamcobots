"""Offline public-service, workforce, funding, procurement, credit and inventor navigator.

This module creates evidence-backed checklists from a curated official-source catalog.
It does not determine legal eligibility, submit applications, access credit files,
register entities, bid on contracts, or provide legal/financial advice.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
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
        if source.get("official") is not True:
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
         "This is educational guidance, not a credit-repair legal opinion or lending approval prediction."],
    )


def serialize_path(path: OpportunityPath) -> dict[str, Any]:
    return asdict(path)
