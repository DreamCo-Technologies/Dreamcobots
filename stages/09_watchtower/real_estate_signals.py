"""Privacy-preserving normalization of real-estate opportunity signals.

Only property/transaction facts are eligible for scoring. Personal life events
(death, probate status, wills, divorce, illness, age, bankruptcy, etc.) are not
seller-motivation scores and must never be used to rank or target individuals.

This is an offline normalizer. It does not fetch records, identify owners, contact
sellers, provide legal advice, or establish that a seller is willing to transact.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


# Signals describe the property or an explicitly marketed transaction, never a person.
PROPERTY_SIGNALS = {
    "foreclosure_filing",
    "foreclosure_auction_notice",
    "reo_listing",
    "estate_property_listing",
    "court_ordered_property_sale_listing",
    "stale_listing",
    "price_reduction",
    "as_is_listing",
    "cash_only_listing",
    "vacant_property_verified",
    "code_violation_verified",
}

# These are intentionally excluded: they describe personal circumstances.
PROHIBITED_PERSONAL_SIGNALS = {
    "death", "deceased_owner", "probate", "will", "inheritance",
    "divorce", "separation", "bankruptcy", "illness", "disability",
    "elderly", "age", "financial_hardship",
}

REQUIRED_FIELDS = {
    "property_id", "jurisdiction", "signal", "source_name",
    "source_record_id", "source_url", "observed_at",
}


def _parse_timestamp(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("observed_at must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("observed_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError("observed_at must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat()


def normalize_property_signal(record: dict[str, Any]) -> dict[str, Any]:
    """Validate and minimize a source record into a property-only signal."""
    if not isinstance(record, dict):
        raise ValueError("record must be an object")
    missing = sorted(REQUIRED_FIELDS - record.keys())
    if missing:
        raise ValueError(f"missing required fields: {', '.join(missing)}")

    signal = str(record["signal"]).strip().lower()
    if signal in PROHIBITED_PERSONAL_SIGNALS:
        return {
            "accepted": False,
            "reason": "PERSONAL_LIFE_EVENT_NOT_ELIGIBLE_FOR_TARGETING_OR_SCORING",
            "signal": signal,
        }
    if signal not in PROPERTY_SIGNALS:
        raise ValueError("unsupported property signal")

    jurisdiction = str(record["jurisdiction"]).strip().upper()
    if not jurisdiction:
        raise ValueError("jurisdiction is required")
    source_url = str(record["source_url"]).strip()
    if not source_url.startswith("https://"):
        raise ValueError("source_url must use HTTPS")

    # Deliberate allowlist: do not persist owner names, personal addresses, phone
    # numbers, emails, family relationships, or sensitive narrative text.
    normalized = {
        "accepted": True,
        "property_id": str(record["property_id"]).strip(),
        "jurisdiction": jurisdiction,
        "signal": signal,
        "source": {
            "name": str(record["source_name"]).strip(),
            "record_id": str(record["source_record_id"]).strip(),
            "url": source_url,
            "observed_at": _parse_timestamp(record["observed_at"]),
            "provenance_verified": bool(record.get("provenance_verified", False)),
            "terms_reviewed": bool(record.get("terms_reviewed", False)),
        },
        "transaction_context": {
            "explicitly_marketed_for_sale": bool(record.get("explicitly_marketed_for_sale", False)),
            "seller_or_representative_authority_verified": bool(
                record.get("seller_or_representative_authority_verified", False)
            ),
        },
        "review": {
            "jurisdiction_status": str(record.get("jurisdiction_status", "NOT_REVIEWED")),
            "human_review_required": True,
        },
        "scoring": {
            "eligible_property_signal": True,
            "eligible_for_automatic_contact": False,
            "points": 0,
            "requires_human_review": True,
        },
    }

    if not normalized["property_id"] or not normalized["source"]["name"] or not normalized["source"]["record_id"]:
        raise ValueError("property and source identifiers must be non-empty")
    return normalized


def score_property_signal(normalized: dict[str, Any]) -> dict[str, Any]:
    """Return conservative evidence points; never infer seller motivation."""
    if not normalized.get("accepted"):
        return {"points": 0, "eligible": False, "reason": normalized.get("reason")}
    source = normalized["source"]
    context = normalized["transaction_context"]
    review = normalized["review"]
    signal = normalized["signal"]

    # Foreclosure notices are property-status evidence, not proof of willingness.
    # Estate/divorce-adjacent transaction listings only qualify if an authorized
    # representative is verified and the property is explicitly marketed.
    points_by_signal = {
        "foreclosure_filing": 8,
        "foreclosure_auction_notice": 12,
        "reo_listing": 10,
        "estate_property_listing": 6,
        "court_ordered_property_sale_listing": 6,
        "stale_listing": 8,
        "price_reduction": 6,
        "as_is_listing": 5,
        "cash_only_listing": 4,
        "vacant_property_verified": 5,
        "code_violation_verified": 5,
    }
    points = points_by_signal[signal]
    source_verified = source["provenance_verified"] and source["terms_reviewed"]
    transaction_authorized = (
        context["explicitly_marketed_for_sale"]
        and context["seller_or_representative_authority_verified"]
    )
    jurisdiction_approved = review["jurisdiction_status"] == "APPROVED_FOR_THIS_WORKFLOW"
    eligible = source_verified and transaction_authorized and jurisdiction_approved
    return {
        "points": points if eligible else 0,
        "eligible": eligible,
        "evidence_only": True,
        "seller_motivation_verified": False,
        "human_review_required": True,
        "automatic_contact_allowed": False,
        "blocked_reasons": [
            reason for condition, reason in (
                (source_verified, "SOURCE_PROVENANCE_OR_TERMS_UNVERIFIED"),
                (transaction_authorized, "SALE_LISTING_OR_REPRESENTATIVE_AUTHORITY_UNVERIFIED"),
                (jurisdiction_approved, "JURISDICTION_REVIEW_REQUIRED"),
            ) if not condition
        ],
    }
