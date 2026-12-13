"""Deterministic top-five real-estate review digest from supplied evidence.

This is an offline ranking function. It does not fetch leads or send alerts.
"""
from __future__ import annotations

from datetime import datetime, timezone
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
) -> dict[str, Any]:
    if not tenant_id.strip() or not user_id.strip():
        raise ValueError("tenant_id and user_id are required")
    if limit != 5:
        raise ValueError("the daily Hustle Plan digest is capped at five")
    if not isinstance(leads, list):
        raise ValueError("leads must be a list")
    timestamp = generated_at or datetime.now(timezone.utc).isoformat()
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("generated_at must include a timezone")

    # Stable property-level deduplication before scoring prevents duplicate ledger events.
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
    for property_id in sorted(unique):
        lead = unique[property_id]
        result = engine.evaluate_deal(tenant_id=tenant_id, user_id=user_id, lead=lead)
        if not result["qualified_for_human_review"]:
            held_count += 1
            continue
        source_time = str(lead.get("source_observed_at", ""))
        try:
            observed = datetime.fromisoformat(source_time.replace("Z", "+00:00"))
            if observed.tzinfo is None:
                raise ValueError
            freshness = observed.timestamp()
        except (ValueError, TypeError):
            freshness = 0.0
        result["digest"] = {
            "property_id": property_id,
            "source_observed_at": source_time or None,
            "source_freshness_verified": freshness > 0,
        }
        qualified.append(result)

    qualified.sort(
        key=lambda item: (
            -item["hustle_score"],
            -item["economics"]["conservative_net_after_target_fee"],
            -(
                datetime.fromisoformat(
                    item["digest"]["source_observed_at"].replace("Z", "+00:00")
                ).timestamp()
                if item["digest"]["source_freshness_verified"] else 0.0
            ),
            item["deal_id"],
        )
    )
    selected = qualified[:5]
    return {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "generated_at": parsed.astimezone(timezone.utc).isoformat(),
        "status": "OFFLINE_EVIDENCE_DIGEST",
        "selected_count": len(selected),
        "qualified_count": len(qualified),
        "held_count": held_count,
        "duplicate_count": duplicate_count,
        "plans": selected,
        "human_approval_required": True,
        "external_actions_enabled": False,
        "live_source_connection_verified": False,
    }
