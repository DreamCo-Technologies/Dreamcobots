"""Human-resource discovery over the canonical Watchtower civic registry."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_FILE = ROOT / "config/watchtower/civic-opportunity-sources.json"
DEFAULT_211_ADAPTER_FILE = ROOT / "config/buddy-211-source-adapters.json"

DOMAIN_LANES = {
    "housing": ("public_benefits", "community_support", "grants_and_funding"),
    "food": ("public_benefits", "community_support"),
    "utilities": ("public_benefits", "community_support"),
    "healthcare": ("public_benefits", "community_support"),
    "disability": (
        "public_benefits",
        "community_support",
        "workforce",
    ),
    "veterans": (
        "public_benefits",
        "grants_and_funding",
        "workforce",
        "community_support",
    ),
    "education": (
        "grants_and_funding",
        "workforce",
        "public_benefits",
        "community_support",
    ),
    "employment": ("workforce", "public_benefits"),
    "childcare": ("public_benefits", "community_support"),
    "seniors": ("public_benefits", "community_support"),
    "legal_aid": ("community_support", "public_benefits"),
    "emergency": ("community_support", "public_benefits"),
    "small_business": (
        "grants_and_funding",
        "government_contracts",
        "workforce",
        "inventor_support",
        "credit",
        "community_support",
        "public_benefits",
    ),
    "nonprofit": (
        "grants_and_funding",
        "government_contracts",
        "workforce",
        "community_support",
        "public_benefits",
    ),
    "agriculture": (
        "grants_and_funding",
        "government_contracts",
        "public_benefits",
        "workforce",
        "credit",
    ),
    "inventor": (
        "inventor_support",
        "grants_and_funding",
        "government_contracts",
        "workforce",
        "credit",
    ),
    "credit": ("credit", "public_benefits", "community_support"),
    "housing_finance": (
        "public_benefits",
        "grants_and_funding",
        "community_support",
        "credit",
    ),
    "transportation": (
        "public_benefits",
        "community_support",
        "workforce",
    ),
    "disaster": (
        "public_benefits",
        "community_support",
        "grants_and_funding",
        "government_contracts",
    ),
    "general": (
        "public_benefits",
        "community_support",
        "workforce",
        "government_contracts",
        "grants_and_funding",
        "credit",
        "inventor_support",
    ),
}

ALIASES = {
    "rent": "housing",
    "rental_assistance": "housing",
    "homelessness": "housing",
    "food_assistance": "food",
    "foodshare": "food",
    "energy": "utilities",
    "utility_bill": "utilities",
    "utilities_help": "utilities",
    "medical": "healthcare",
    "health": "healthcare",
    "health_insurance": "healthcare",
    "job": "employment",
    "jobs": "employment",
    "career": "employment",
    "tuition": "education",
    "scholarship": "education",
    "student_aid": "education",
    "child_care": "childcare",
    "senior": "seniors",
    "elder": "seniors",
    "lawyer": "legal_aid",
    "legal": "legal_aid",
    "crisis": "emergency",
    "startup": "small_business",
    "business": "small_business",
    "farm": "agriculture",
    "patent": "inventor",
    "credit_repair": "credit",
    "car": "transportation",
    "transport": "transportation",
    "fema": "disaster",
    "storm": "disaster",
}

KEYWORD_ROUTES = (
    ("housing", ("rent", "rental", "shelter", "homeless", "eviction", "mortgage")),
    ("food", ("food", "hunger", "groceries", "nutrition", "snap", "foodshare")),
    (
        "utilities",
        ("utility", "electric", "heating", "water bill", "energy bill"),
    ),
    (
        "healthcare",
        ("medical", "health", "medicaid", "medicare", "prescription", "hospital"),
    ),
    ("disability", ("disability", "accessibility", "rehabilitation")),
    ("veterans", ("veteran", "military", "va benefits")),
    (
        "education",
        ("tuition", "school", "college", "student aid", "scholarship", "pell"),
    ),
    (
        "employment",
        ("job", "career", "unemployment", "workforce", "apprentice", "training"),
    ),
    ("childcare", ("child care", "childcare", "daycare")),
    ("seniors", ("senior", "elder", "retirement", "caregiver")),
    ("legal_aid", ("legal aid", "lawyer", "attorney", "eviction defense")),
    ("emergency", ("emergency", "crisis", "disaster relief")),
    (
        "small_business",
        ("business", "startup", "entrepreneur", "microloan", "sba"),
    ),
    ("nonprofit", ("nonprofit", "charity", "foundation grant")),
    ("agriculture", ("farm", "agriculture", "rural")),
    ("inventor", ("inventor", "patent", "sbir", "sttr")),
    ("credit", ("credit", "debt counseling", "credit report")),
    (
        "transportation",
        ("transport", "vehicle", "car repair", "bus pass"),
    ),
    ("disaster", ("disaster", "fema", "flood", "storm")),
)


# Ranking is independent of eligibility or availability. Reuse need-routing
# terms, with explicit domain vocabulary for routes whose catalog titles use
# different words. Hard country/state/jurisdiction filtering occurs first.
SOURCE_RELEVANCE_TERMS = {
    **dict(KEYWORD_ROUTES),
    "housing": (
        "housing",
        "rent",
        "rental",
        "shelter",
        "homeless",
        "eviction",
        "mortgage",
        "homebuyer",
        "homeownership",
        "utility assistance",
    ),
    "housing_finance": (
        "housing",
        "mortgage",
        "homeownership",
        "homebuyer",
        "rental",
        "counseling",
    ),
    "education": (
        "education",
        "student",
        "tuition",
        "school",
        "college",
        "workforce",
        "training",
        "wioa",
        "scholarship",
        "pell",
    ),
    "small_business": (
        "small business",
        "business",
        "startup",
        "entrepreneur",
        "microloan",
        "sba",
        "crowdfunding",
        "financing",
        "investment",
        "lender",
    ),
    "credit": (
        "credit",
        "debt",
        "borrower",
        "loan",
        "broker",
        "investor",
        "investment",
        "adviser",
        "lender",
    ),
}


def _source_matches_jurisdiction(
    requested: str | None, source_jurisdictions: set[str]
) -> bool:
    return bool(requested) and any(
        requested == source_id
        or requested.startswith(f"{source_id}-")
        or source_id.startswith(f"{requested}-")
        for source_id in source_jurisdictions
        if source_id != "MULTI"
    )


def _source_jurisdictions(source: dict[str, Any]) -> set[str]:
    jurisdictions = set(source.get("jurisdiction_ids", []))
    single = source.get("jurisdiction_id")
    if isinstance(single, str) and single:
        jurisdictions.add(single)
    return jurisdictions


def _source_rank(
    source: dict[str, Any],
    *,
    terms: tuple[str, ...],
    primary_lane: str,
    state: str | None,
    jurisdiction_id: str | None,
) -> tuple[int, str, str]:
    text = " ".join(
        (str(source.get("title", "")), str(source.get("purpose", "")))
    ).casefold()
    relevance = sum(
        bool(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text))
        for term in terms
    )
    local = _source_matches_jurisdiction(jurisdiction_id, _source_jurisdictions(source))
    state_match = bool(state and str(source.get("state_code", "")).upper() == state)
    # Prefer a relevant local/county handoff or need-matched authoritative lead
    # before alphabetical truncation. Geography alone cannot drown out
    # directly relevant federal/state leads; the candidate inventory is intact.
    score = (
        5 * relevance + 6 * local + state_match + (source.get("lane") == primary_lane)
    )
    return (-score, str(source.get("title", "")).casefold(), source["source_id"])


def load_source_catalog(
    path: str | Path = DEFAULT_SOURCE_FILE,
) -> list[dict[str, Any]]:
    file_path = Path(path)
    if not file_path.is_absolute():
        file_path = ROOT / file_path
    payload = json.loads(file_path.read_text(encoding="utf-8"))
    sources = payload.get("sources") if isinstance(payload, dict) else None
    if not isinstance(sources, list):
        raise TypeError("source registry must contain a sources array")

    seen = set()
    result = []
    for source in sources:
        if not isinstance(source, dict):
            raise TypeError("source rows must be objects")
        source_id = source.get("source_id")
        url = source.get("url")
        parsed = urlparse(url if isinstance(url, str) else "")
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("source_id values must be unique non-empty strings")
        if source_id in seen:
            raise ValueError(f"duplicate source_id: {source_id}")
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            raise ValueError(f"{source_id}: URL must be credential-free HTTPS")
        if source.get("authoritative") is not True:
            raise ValueError(f"{source_id}: source is not marked authoritative")
        seen.add(source_id)
        result.append(dict(source))
    return result


def load_211_adapters(
    path: str | Path = DEFAULT_211_ADAPTER_FILE,
) -> list[dict[str, Any]]:
    """Load adapter capabilities without treating them as live provider listings."""
    file_path = Path(path)
    if not file_path.is_absolute():
        file_path = ROOT / file_path
    payload = json.loads(file_path.read_text(encoding="utf-8"))
    sources = payload.get("sources") if isinstance(payload, dict) else None
    if not isinstance(sources, list):
        raise TypeError("211 adapter registry must contain a sources array")

    seen = set()
    adapters = []
    for source in sources:
        if not isinstance(source, dict):
            raise TypeError("211 adapter entries must be objects")
        adapter_id = source.get("id")
        if not isinstance(adapter_id, str) or not adapter_id.strip():
            raise ValueError("211 adapter IDs must be non-empty strings")
        if adapter_id in seen:
            raise ValueError(f"duplicate 211 adapter ID: {adapter_id}")
        if not source.get("authority") or not source.get("purpose"):
            raise ValueError(f"{adapter_id}: authority and purpose are required")
        if not source.get("runtime_state") or not source.get("freshness_rule"):
            raise ValueError(
                f"{adapter_id}: runtime state and freshness rule are required"
            )
        seen.add(adapter_id)
        adapters.append(dict(source))
    return adapters


DOMAIN_ADAPTERS = {
    "employment": ("usajobs",),
    "small_business": (
        "sam_contract_opportunities",
        "sam_contract_awards",
        "grants_gov",
        "sba",
        "state_local_procurement",
        "cdfi_and_mission_lenders",
        "credit_card_issuer_disclosures",
    ),
    "nonprofit": ("grants_gov", "cdfi_and_mission_lenders"),
    "agriculture": ("federal_agency_programs", "state_benefit_portals"),
    "inventor": ("grants_gov", "federal_agency_programs"),
    "credit": ("cdfi_and_mission_lenders", "credit_card_issuer_disclosures"),
    "education": ("federal_agency_programs", "state_benefit_portals"),
    "disaster": ("federal_agency_programs", "state_benefit_portals"),
}


COMMON_ADAPTERS = (
    "usa_gov_services",
    "usa_gov_benefits",
    "united_way_211",
    "state_social_services",
    "local_government_services",
    "federal_agency_programs",
    "state_benefit_portals",
    "tribal_government_services",
    "211_local_operator_catalogs",
)


def _resolve_need(need: str) -> str:
    raw_key = need.strip().lower().replace(" ", "_")
    if raw_key in ALIASES:
        return ALIASES[raw_key]
    if raw_key in DOMAIN_LANES:
        return raw_key
    return next(
        (
            route
            for route, terms in KEYWORD_ROUTES
            if any(term in need.lower() for term in terms)
        ),
        "general",
    )


def discover_resources(
    *,
    need: str,
    country_code: str = "US",
    state_code: str | None = None,
    jurisdiction_id: str | None = None,
    jurisdiction_label: str | None = None,
    source_file: str | Path = DEFAULT_SOURCE_FILE,
    adapter_file: str | Path = DEFAULT_211_ADAPTER_FILE,
    limit: int = 30,
) -> dict[str, Any]:
    if not isinstance(need, str) or not 2 <= len(need.strip()) <= 500:
        raise ValueError("need must be 2-500 characters")
    if (
        not isinstance(country_code, str)
        or len(country_code) != 2
        or not country_code.isascii()
        or not country_code.isalpha()
    ):
        raise ValueError("country_code must be a two-letter ISO code")
    country = country_code.upper()
    if state_code is not None and country != "US":
        raise ValueError("state_code is only supported for US resource discovery")
    if state_code is not None and (
        not isinstance(state_code, str)
        or len(state_code) != 2
        or not state_code.isascii()
        or not state_code.isalpha()
    ):
        raise ValueError("state_code must be a two-letter code")
    if jurisdiction_id is not None and (
        not isinstance(jurisdiction_id, str) or not 3 <= len(jurisdiction_id) <= 128
    ):
        raise ValueError("invalid jurisdiction_id")
    if jurisdiction_label is not None and (
        not isinstance(jurisdiction_label, str)
        or not 2 <= len(jurisdiction_label.strip()) <= 200
    ):
        raise ValueError("jurisdiction_label must be 2-200 characters")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be 1-100")

    key = _resolve_need(need)
    lanes = DOMAIN_LANES.get(key, DOMAIN_LANES["general"])
    state = state_code.upper() if state_code else None
    matches = []

    for source in load_source_catalog(source_file):
        if source.get("lane") not in lanes:
            continue
        source_state = source.get("state_code")
        jurisdictions = _source_jurisdictions(source)

        source_country = source.get("country_code")
        is_multi_country = "MULTI" in jurisdictions
        if country != "US" and source_country != country and not is_multi_country:
            continue
        if country == "US" and source_country not in (None, "US", "MULTI"):
            continue
        if state and source_state and source_state.upper() != state:
            continue
        if (
            state
            and source.get("scope") in {"city", "county", "local"}
            and not source_state
        ):
            continue
        if jurisdiction_id and jurisdictions:
            is_in_scope = is_multi_country or _source_matches_jurisdiction(
                jurisdiction_id, jurisdictions
            )
            if not is_in_scope:
                continue
        if (
            jurisdiction_id
            and not jurisdictions
            and source.get("scope") in {"city", "county", "local"}
        ):
            continue

        matches.append(
            {
                **source,
                "availability": "not_live_verified",
                "eligibility_determined": False,
                "verification_required": True,
            }
        )

    matches.sort(
        key=lambda item: _source_rank(
            item,
            terms=SOURCE_RELEVANCE_TERMS.get(key, ()),
            primary_lane=lanes[0],
            state=state,
            jurisdiction_id=jurisdiction_id,
        )
    )
    selected_adapter_ids = set()
    if country == "US":
        selected_adapter_ids.update(COMMON_ADAPTERS)
        selected_adapter_ids.update(DOMAIN_ADAPTERS.get(key, ()))
    adapters = [
        {
            **adapter,
            "availability": "adapter_status_not_live_service_availability",
            "verification_required": True,
        }
        for adapter in load_211_adapters(adapter_file)
        if adapter["id"] in selected_adapter_ids
    ]
    return {
        "need": need.strip(),
        "country_code": country,
        "state_code": state,
        "jurisdiction_id": jurisdiction_id,
        "jurisdiction_label": jurisdiction_label,
        "discovery_adapters": adapters,
        "local_211_handoff_required": country == "US",
        "coverage_scope": (
            "US-first federal, state, territorial, tribal and local curated sources"
            if country == "US"
            else (
                "Multi-country official directories only; country-specific "
                "local services are not established"
            )
        ),
        "international_coverage_status": (
            "not_established"
            if country == "US"
            else "multi_country_sources_only_country_specific_coverage_not_established"
        ),
        "matched_sources": matches[:limit],
        "candidate_count": len(matches),
        "coverage_claim": (
            "curated leads only; not exhaustive and not proof of current availability"
        ),
        "next_steps": [
            (
                "Verify current rules, service area, availability and deadline "
                "on each official source."
            ),
            ("Compare only voluntarily supplied facts with published requirements."),
            (
                "Prepare documents and questions; the user reviews and submits "
                "any application."
            ),
        ],
        "no_application_submitted": True,
    }
