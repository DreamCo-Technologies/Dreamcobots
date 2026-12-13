"""Evidence-gated property-to-buyer workflow.

Composes the property-only Watchtower signal normalizer, tenant-scoped buyer
registry, and conservative underwriting engine. This is an offline review
workflow: it never contacts sellers or buyers, sends deal packets, makes offers,
opens escrow, or records ledger events during a read/evaluation.
"""
from __future__ import annotations

import importlib
from datetime import datetime, timedelta, timezone
from typing import Any

from buddy.hustles.buyer_registry import BuyerRegistry, apply_verified_buyer_matches
from buddy.hustles.real_estate_flipper import ContractFlippingEngine

_signal_module = importlib.import_module("stages.09_watchtower.real_estate_signals")
normalize_property_signal = _signal_module.normalize_property_signal
score_property_signal = _signal_module.score_property_signal


def _parse_time(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def evaluate_property_for_buyers(
    *,
    tenant_id: str,
    user_id: str,
    signal_record: dict[str, Any],
    lead: dict[str, Any],
    buyer_registry: BuyerRegistry,
    underwriting_engine: ContractFlippingEngine,
    generated_at: str,
    max_source_age_days: int = 7,
) -> dict[str, Any]:
    """Return an evidence-backed review candidate without external side effects.

    The input lead is used only in memory. The returned object contains the
    normalized property-only signal, opaque buyer IDs, and underwriting result;
    it never echoes arbitrary lead fields or owner/contact data.
    """
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id is required")
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id is required")
    if not isinstance(lead, dict):
        raise ValueError("lead must be an object")
    if not isinstance(buyer_registry, BuyerRegistry):
        raise ValueError("buyer_registry must be a BuyerRegistry")
    if not isinstance(underwriting_engine, ContractFlippingEngine):
        raise ValueError("underwriting_engine must be a ContractFlippingEngine")
    if isinstance(max_source_age_days, bool) or not isinstance(max_source_age_days, int) or not 1 <= max_source_age_days <= 30:
        raise ValueError("max_source_age_days must be an integer from 1 to 30")

    now = _parse_time(generated_at, "generated_at")
    normalized = normalize_property_signal(signal_record)
    if not normalized.get("accepted"):
        return {
            "status": "HELD_INELIGIBLE_PROPERTY_SIGNAL",
            "reason": normalized.get("reason"),
            "signal": normalized.get("signal"),
            "buyer_match_count": 0,
            "underwriting": None,
            "human_approval_required": True,
            "external_actions_enabled": False,
        }

    source_observed = _parse_time(normalized["source"]["observed_at"], "source.observed_at")
    if source_observed > now + timedelta(minutes=5):
        return {
            "status": "HELD_FUTURE_DATED_SOURCE",
            "property_id": normalized["property_id"],
            "source_observed_at": source_observed.isoformat(),
            "buyer_match_count": 0,
            "underwriting": None,
            "human_approval_required": True,
            "external_actions_enabled": False,
        }
    if source_observed < now - timedelta(days=max_source_age_days):
        return {
            "status": "HELD_STALE_SOURCE",
            "property_id": normalized["property_id"],
            "source_observed_at": source_observed.isoformat(),
            "max_source_age_days": max_source_age_days,
            "buyer_match_count": 0,
            "underwriting": None,
            "human_approval_required": True,
            "external_actions_enabled": False,
        }

    signal_evidence = score_property_signal(normalized)
    if not signal_evidence.get("eligible"):
        return {
            "status": "HELD_UNVERIFIED_PROPERTY_EVIDENCE",
            "property": normalized,
            "signal_evidence": signal_evidence,
            "buyer_match_count": 0,
            "underwriting": None,
            "human_approval_required": True,
            "external_actions_enabled": False,
        }

    property_id = normalized["property_id"]
    if str(lead.get("property_id", "")).strip() != property_id:
        raise ValueError("lead property_id must match the normalized source property_id")
    state = str(lead.get("state", "")).strip().upper()
    if state != normalized["jurisdiction"]:
        raise ValueError("lead state must match the source jurisdiction")
    required = ("zip_code", "property_type", "seller_contract_price", "repair_high", "arv_low")
    missing = [key for key in required if key not in lead]
    if missing:
        raise ValueError("lead is missing required underwriting fields: " + ", ".join(missing))

    match_result = buyer_registry.match_buyers(
        tenant_id=tenant_id,
        user_id=user_id,
        state=state,
        zip_code=str(lead["zip_code"]),
        property_type=str(lead["property_type"]),
        purchase_price=lead["seller_contract_price"],
        repair_estimate=lead["repair_high"],
        after_repair_value=lead["arv_low"],
        now=now.isoformat(),
    )
    underwriting_lead = dict(lead)
    underwriting_lead["property_signal_tags"] = [normalized["signal"]]
    underwriting_lead["source_provenance_verified"] = True
    underwriting_lead["source_observed_at"] = source_observed.isoformat()
    underwriting_lead = apply_verified_buyer_matches(
        underwriting_lead, match_result, tenant_id=tenant_id, user_id=user_id
    )
    underwriting = underwriting_engine.evaluate_deal(
        tenant_id=tenant_id,
        user_id=user_id,
        lead=underwriting_lead,
        record_event=False,
    )

    return {
        "status": "READY_FOR_HUMAN_REVIEW" if underwriting["qualified_for_human_review"] else "HELD_BY_UNDERWRITING_GATES",
        "property": normalized,
        "signal_evidence": signal_evidence,
        "buyer_match": match_result,
        "buyer_match_count": match_result["match_count"],
        "underwriting": underwriting,
        "source_freshness_verified": True,
        "human_approval_required": True,
        "external_actions_enabled": False,
        "side_effects": {
            "ledger_event_written": False,
            "seller_contacted": False,
            "buyer_contacted": False,
            "deal_packet_sent": False,
            "offer_submitted": False,
            "escrow_opened": False,
        },
    }
