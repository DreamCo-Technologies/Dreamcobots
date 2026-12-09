"""Consent-aware, evidence-conscious matching for public services and opportunities.

This is a deterministic pre-screening helper, not an eligibility, credit, legal,
lending, grant-award, or procurement decision engine. It never submits anything.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Mapping
from urllib.parse import urlparse

WEIGHTS = {
    "applicant_type": 25,
    "jurisdiction": 25,
    "eligible_uses": 15,
    "capabilities": 10,
    "naics_codes": 10,
    "certifications": 5,
    "service_categories": 10,
}
PROFILE_FIELDS = frozenset({
    "applicant_type", "jurisdiction", "uses_of_funds", "capabilities",
    "naics_codes", "certifications", "service_categories",
    "eligibility_facts", "revenue_band", "business_age_months",
    "repayment_capacity", "credit_band",
})
# These fields are never used by this general-purpose ranking function.
PROHIBITED_PROFILE_FIELDS = frozenset({
    "race", "ethnicity", "religion", "national_origin", "sex",
    "sexual_orientation", "gender_identity", "genetic_information",
})


def _as_set(value: Any) -> set[str]:
    if isinstance(value, str):
        return {value.strip().casefold()} if value.strip() else set()
    if isinstance(value, (list, tuple, set)):
        return {str(item).strip().casefold() for item in value if str(item).strip()}
    return set()


def _is_https(url: Any) -> bool:
    parsed = urlparse(url if isinstance(url, str) else "")
    return parsed.scheme == "https" and bool(parsed.netloc) and not parsed.username and not parsed.password


def _date_status(value: Any, as_of: date, max_age_days: int) -> str:
    if not isinstance(value, str) or not value:
        return "unknown"
    try:
        verified = date.fromisoformat(value[:10])
    except ValueError:
        return "unknown"
    age = (as_of - verified).days
    if age < 0:
        return "future_or_invalid"
    return "fresh" if age <= max_age_days else "stale"


def match_opportunities(
    profile: Mapping[str, Any],
    opportunities: list[Mapping[str, Any]],
    *,
    as_of: date | None = None,
    max_source_age_days: int = 30,
    minimum_score: int = 50,
) -> list[dict[str, Any]]:
    """Rank supplied opportunities using only fields explicitly consented to.

    Each opportunity must contain opportunity_id, title and an official HTTPS
    source_url. Applicant type, jurisdiction and explicitly stated eligibility
    facts are hard constraints when the corresponding profile facts are known.
    Missing consent or facts become unknowns, never inferred values.
    """
    if not isinstance(profile, Mapping):
        raise TypeError("profile must be a mapping")
    if not isinstance(opportunities, list):
        raise TypeError("opportunities must be a list")
    if max_source_age_days < 0 or not 0 <= minimum_score <= 100:
        raise ValueError("invalid freshness or score threshold")

    consented = _as_set(profile.get("consented_fields", []))
    used = {
        field: profile[field]
        for field in PROFILE_FIELDS
        if field in consented and field in profile
    }
    # Protected/sensitive fields are intentionally ignored even if present.
    for field in PROHIBITED_PROFILE_FIELDS:
        used.pop(field, None)

    today = as_of or date.today()
    results: list[dict[str, Any]] = []
    for item in opportunities:
        if not isinstance(item, Mapping):
            raise ValueError("each opportunity must be a mapping")
        opportunity_id = item.get("opportunity_id")
        title = item.get("title")
        source_url = item.get("source_url")
        if not isinstance(opportunity_id, str) or not opportunity_id.strip():
            raise ValueError("opportunity_id is required")
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"{opportunity_id}: title is required")
        if not _is_https(source_url):
            raise ValueError(f"{opportunity_id}: source_url must be credential-free HTTPS")

        blockers: list[str] = []
        unknowns: list[str] = []
        points = 0
        available_weight = 0

        applicant_types = _as_set(item.get("applicant_types", []))
        if applicant_types:
            if "applicant_type" not in used:
                unknowns.append("applicant_type")
            else:
                available_weight += WEIGHTS["applicant_type"]
                if _as_set(used["applicant_type"]) & applicant_types:
                    points += WEIGHTS["applicant_type"]
                else:
                    blockers.append("applicant_type_not_eligible")

        jurisdictions = _as_set(item.get("jurisdictions", []))
        if jurisdictions:
            if "jurisdiction" not in used:
                unknowns.append("jurisdiction")
            else:
                available_weight += WEIGHTS["jurisdiction"]
                if _as_set(used["jurisdiction"]) & jurisdictions:
                    points += WEIGHTS["jurisdiction"]
                else:
                    blockers.append("outside_service_area")

        requirements = {
            "eligible_uses": ("uses_of_funds", WEIGHTS["eligible_uses"]),
            "required_capabilities": ("capabilities", WEIGHTS["capabilities"]),
            "required_naics_codes": ("naics_codes", WEIGHTS["naics_codes"]),
            "required_certifications": ("certifications", WEIGHTS["certifications"]),
            "service_categories": ("service_categories", WEIGHTS["service_categories"]),
        }
        for opportunity_field, (profile_field, weight) in requirements.items():
            required = _as_set(item.get(opportunity_field, []))
            if not required:
                continue
            if profile_field not in used:
                unknowns.append(profile_field)
                continue
            available_weight += weight
            if _as_set(used[profile_field]) & required:
                points += weight
            else:
                blockers.append(f"{opportunity_field}_not_matched")

        required_facts = item.get("required_eligibility_facts", {})
        if required_facts:
            if not isinstance(required_facts, Mapping):
                raise ValueError(f"{opportunity_id}: required_eligibility_facts must be an object")
            if "eligibility_facts" not in used:
                unknowns.append("eligibility_facts")
            else:
                facts = used["eligibility_facts"]
                if not isinstance(facts, Mapping):
                    unknowns.append("eligibility_facts")
                else:
                    for key, expected in required_facts.items():
                        if key not in facts:
                            unknowns.append(f"eligibility_facts.{key}")
                        elif facts[key] != expected:
                            blockers.append(f"eligibility_fact_mismatch:{key}")

        score = round(100 * points / available_weight) if available_weight else 0
        freshness = _date_status(item.get("last_verified_at"), today, max_source_age_days)
        if freshness in {"stale", "unknown", "future_or_invalid"}:
            unknowns.append(f"source_freshness:{freshness}")
        if item.get("is_open") is False:
            blockers.append("opportunity_closed")

        if blockers:
            status = "excluded_by_known_constraint"
        elif score >= minimum_score and not unknowns:
            status = "potential_match_needs_official_verification"
        elif score >= minimum_score or (available_weight == 0 and unknowns):
            status = "possible_match_missing_information"
        else:
            status = "insufficient_match_evidence"

        results.append({
            "opportunity_id": opportunity_id,
            "title": title,
            "funding_type": item.get("funding_type", "unspecified"),
            "source_url": source_url,
            "match_score": score,
            "score_is_probability": False,
            "status": status,
            "known_blockers": sorted(set(blockers)),
            "unknowns_to_resolve": sorted(set(unknowns)),
            "source_freshness": freshness,
            "last_verified_at": item.get("last_verified_at"),
            "deadline": item.get("deadline"),
            "repayment_terms": item.get("repayment_terms"),
            "application_action": "prepare_only_user_review_and_approval_required",
            "eligibility_determined": False,
            "approval_or_award_guaranteed": False,
            "credit_inquiry_authorized": False,
        })

    return sorted(
        results,
        key=lambda row: (
            row["status"] == "excluded_by_known_constraint",
            -row["match_score"],
            row["opportunity_id"],
        ),
    )
