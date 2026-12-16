"""Deterministic top-five real-estate review digest from supplied evidence.

This is an offline ranking function. It does not fetch leads or send alerts.
Stale or future-dated source evidence is held before underwriting, and digest
refreshes do not create duplicate GPS ledger events.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from buddy.hustles.real_estate_flipper import ContractFlippingEngine


def build_daily_digest(
    *,
    engine: ContractFlippingEngine,
    tenant_id: str,
    user_id: str,
    leads: list[dict[str, Any]],
    generated_at: str | None = None,
    limit: int = 5,
    max_source_age_days: int = 7,
) -> dict[str, Any]:
    if not isinstance(tenant_id, str) or not tenant_id.strip() or not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("tenant_id and user_id are required")
    if limit != 5:
        raise ValueError("the daily Hustle Plan digest is capped at five")
    if not isinstance(leads, list):
        raise ValueError("leads must be a list")
    if isinstance(max_source_age_days, bool) or not isinstance(max_source_age_days, int) or not 1 <= max_source_age_days <= 30:
        raise ValueError("max_source_age_days must be an integer from 1 to 30")
    timestamp = generated_at or datetime.now(timezone.utc).isoformat()
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("generated_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError("generated_at must include a timezone")
    generated_utc = parsed.astimezone(timezone.utc)
    oldest_allowed = generated_utc - timedelta(days=max_source_age_days)
    future_allowed = generated_utc + timedelta(minutes=5)

    unique: dict[str, dict[str, Any]] = {}
    duplicate_count = 0
    for lead in leads:
        if not isinstance(lead, dict):
            raise ValueError("each lead must be an object")
        property_id = str(lead.get("property_id", "")).strip()
        if not property_id:
            raise ValueError("each lead requires property_id")
        if property_id in unique:
            duplicate_count += 1
            continue
        unique[property_id] = lead

    qualified: list[dict[str, Any]] = []
    held_count = 0
    stale_count = 0
    for property_id in sorted(unique):
        lead = unique[property_id]
        source_time = str(lead.get("source_observed_at", ""))
        try:
            observed = datetime.fromisoformat(source_time.replace("Z", "+00:00"))
            if observed.tzinfo is None:
                raise ValueError
            observed = observed.astimezone(timezone.utc)
        except (ValueError, TypeError):
            held_count += 1
            stale_count += 1
            continue
        if observed < oldest_allowed or observed > future_allowed:
            held_count += 1
            stale_count += 1
            continue

        # Digest reads are side-effect-free. Normal deal evaluation can still
        # write explicit lifecycle events with record_event at its default True.
        result = engine.evaluate_deal(
            tenant_id=tenant_id, user_id=user_id, lead=lead, record_event=False
        )
        if not result["qualified_for_human_review"]:
            held_count += 1
            continue
        result["digest"] = {
            "property_id": property_id,
            "source_observed_at": observed.isoformat(),
            "source_freshness_verified": True,
        }
        qualified.append(result)

    qualified.sort(key=lambda item: (
        -item["hustle_score"],
        -item["economics"]["conservative_net_after_target_fee"],
        -datetime.fromisoformat(item["digest"]["source_observed_at"]).timestamp(),
        item["deal_id"],
    ))
    selected = qualified[:5]
    return {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "generated_at": generated_utc.isoformat(),
        "status": "OFFLINE_EVIDENCE_DIGEST",
        "selected_count": len(selected),
        "qualified_count": len(qualified),
        "held_count": held_count,
        "stale_source_count": stale_count,
        "duplicate_count": duplicate_count,
        "max_source_age_days": max_source_age_days,
        "plans": selected,
        "human_approval_required": True,
        "external_actions_enabled": False,
        "live_source_connection_verified": False,
    }
