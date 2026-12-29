"""Deterministic, fail-closed demand and revenue evidence gates.

This module never performs outreach, billing, fulfillment, or network access.
Statuses are derived from evidence; caller-supplied status fields are ignored.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

TIERS = (
    "signal",
    "demand_evidenced",
    "buyer_committed",
    "revenue_verified",
    "archived_no_wtp",
)


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return (
            parsed.replace(tzinfo=UTC)
            if parsed.tzinfo is None
            else parsed.astimezone(UTC)
        )
    except ValueError:
        return None


def _valid_http_url(value: Any) -> bool:
    try:
        parsed = urlparse(str(value))
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
            and parsed.port in (None, 443)
        )
    except (TypeError, ValueError):
        return False


def validate_opportunity(card: dict[str, Any]) -> list[str]:
    """Return structural/safety errors without trusting the supplied status."""
    errors: list[str] = []
    if not isinstance(card, dict):
        return ["card must be an object"]
    for field in (
        "idea_id",
        "title",
        "category",
        "deliverable_outcome",
        "lead_source",
        "proof_hook",
    ):
        if not isinstance(card.get(field), str) or not card[field].strip():
            errors.append(f"{field} is required")
    if not _valid_http_url(card.get("source_evidence_url")):
        errors.append("source_evidence_url must be an http(s) URL")
    buyer = card.get("target_buyer")
    if not isinstance(buyer, dict) or any(
        not isinstance(buyer.get(k), str) or not buyer[k].strip()
        for k in ("role", "company_size", "niche")
    ):
        errors.append("target_buyer must identify role, company_size, and niche")
    workflow = card.get("workflow")
    if not isinstance(workflow, dict) or any(
        not isinstance(workflow.get(k), str) or not workflow[k].strip()
        for k in ("recurring_task", "deadline")
    ):
        errors.append("workflow must identify a recurring_task and deadline")
    pricing = card.get("suggested_pricing")
    if not isinstance(pricing, dict) or any(
        not isinstance(pricing.get(k), (int, float))
        or isinstance(pricing.get(k), bool)
        or pricing[k] < 0
        for k in ("setup_usd", "monthly_retainer_usd", "est_monthly_cost_usd")
    ):
        errors.append(
            "suggested_pricing requires non-negative numeric setup, retainer, and cost values"
        )
    adapters = card.get("buddy_adapters")
    if (
        not isinstance(adapters, list)
        or not adapters
        or any(not isinstance(x, str) or not x.strip() for x in adapters)
    ):
        errors.append("buddy_adapters must name at least one concrete adapter")
    if (
        not isinstance(card.get("detected_at"), str)
        or _parse_time(card.get("detected_at")) is None
    ):
        errors.append("detected_at must be an ISO-8601 timestamp")
    coverage = card.get("adapter_coverage_pct")
    if (
        not isinstance(coverage, (int, float))
        or isinstance(coverage, bool)
        or not 0 <= coverage <= 100
        or coverage < 80
    ):
        errors.append("adapter_coverage_pct must be 80-100 for a user-facing offer")
    return errors


def score_opportunity(card: dict[str, Any]) -> int:
    """Return a deterministic 0-100 evidence/fit score; never a revenue score."""
    if not isinstance(card, dict):
        return 0
    evidence = (
        card.get("validation_evidence")
        if isinstance(card.get("validation_evidence"), dict)
        else {}
    )
    buyer = (
        card.get("target_buyer") if isinstance(card.get("target_buyer"), dict) else {}
    )
    workflow = card.get("workflow") if isinstance(card.get("workflow"), dict) else {}
    smoke = (
        evidence.get("smoke_test_metrics")
        if isinstance(evidence.get("smoke_test_metrics"), dict)
        else {}
    )
    score = 0
    if all(
        isinstance(buyer.get(k), str) and buyer[k].strip()
        for k in ("role", "company_size", "niche")
    ):
        score += 15
    if all(
        isinstance(workflow.get(k), str) and workflow[k].strip()
        for k in ("recurring_task", "deadline")
    ):
        score += 15
    pain = (
        evidence.get("pain_sources")
        if isinstance(evidence.get("pain_sources"), list)
        else []
    )
    if any(_valid_http_url(u) for u in pain):
        score += 15
    price = evidence.get("existing_price_anchor_usd")
    if (
        isinstance(price, (int, float))
        and not isinstance(price, bool)
        and price > 0
        and _valid_http_url(evidence.get("existing_price_anchor_url"))
    ):
        score += 15
    if (
        isinstance(evidence.get("workaround_today"), str)
        and evidence["workaround_today"].strip()
    ):
        score += 10
    if _valid_http_url(smoke.get("evidence_url")) and any(
        isinstance(smoke.get(k), int)
        and not isinstance(smoke.get(k), bool)
        and smoke.get(k, 0) > 0
        for k in ("clicks", "reply_count", "deposit_count")
    ):
        score += 15
    coverage = card.get("adapter_coverage_pct")
    if isinstance(coverage, (int, float)) and not isinstance(coverage, bool):
        score += round(15 * max(0, min(100, coverage)) / 100)
    return min(100, score)


def evaluate_opportunity(
    card: dict[str, Any],
    *,
    now: datetime | None = None,
    free_resources: list[dict[str, Any]] | None = None,
    user_eligibility_tags: list[str] | None = None,
    commercial_use_required: bool = False,
) -> dict[str, Any]:
    """Return a copy with a status derived solely from attached evidence.

    A competitor price anchor is market evidence, not buyer willingness-to-pay.
    Buyer commitments and settled receipts must be individually marked verified
    by a trusted upstream verifier (e.g. reconciled DreamPayments events).
    """
    result = deepcopy(card) if isinstance(card, dict) else {"_invalid_input": True}
    errors = validate_opportunity(result)
    evidence = (
        result.get("validation_evidence")
        if isinstance(result.get("validation_evidence"), dict)
        else {}
    )
    reasons: list[str] = list(errors)
    current = now or datetime.now(UTC)
    current = (
        current.replace(tzinfo=UTC)
        if current.tzinfo is None
        else current.astimezone(UTC)
    )
    detected = _parse_time(result.get("detected_at"))
    rule = (
        evidence.get("commitment_rule")
        if isinstance(evidence.get("commitment_rule"), dict)
        else {}
    )
    target = rule.get("target_paid_customers")
    days = rule.get("deadline_days")
    deadline = _parse_time(rule.get("deadline_at"))
    if (
        deadline is None
        and detected is not None
        and isinstance(days, int)
        and not isinstance(days, bool)
        and days > 0
    ):
        deadline = detected + timedelta(days=days)

    receipts = (
        evidence.get("settled_payment_receipts")
        if isinstance(evidence.get("settled_payment_receipts"), list)
        else []
    )
    verified_receipts = [
        r
        for r in receipts
        if isinstance(r, dict)
        and r.get("verified") is True
        and r.get("status") == "settled"
        and bool(r.get("provider_event_id"))
        and _parse_time(r.get("settled_at")) is not None
        and isinstance(r.get("amount_usd"), (int, float))
        and not isinstance(r.get("amount_usd"), bool)
        and r.get("amount_usd", 0) > 0
        and bool(r.get("customer_id"))
    ]
    paid_customers = len({str(r["customer_id"]) for r in verified_receipts})

    commitments = (
        evidence.get("buyer_commitments")
        if isinstance(evidence.get("buyer_commitments"), list)
        else []
    )
    verified_commitments = [
        c
        for c in commitments
        if isinstance(c, dict)
        and c.get("verified") is True
        and c.get("commitment_type") in ("signed_loi", "paid_pilot")
        and _valid_http_url(c.get("evidence_url"))
    ]

    pain = (
        evidence.get("pain_sources")
        if isinstance(evidence.get("pain_sources"), list)
        else []
    )
    valid_pain = [u for u in pain if _valid_http_url(u)]
    price = evidence.get("existing_price_anchor_usd")
    price_url = evidence.get("existing_price_anchor_url")
    workaround = evidence.get("workaround_today")
    smoke = (
        evidence.get("smoke_test_metrics")
        if isinstance(evidence.get("smoke_test_metrics"), dict)
        else {}
    )
    commitment_valid = (
        isinstance(target, int)
        and not isinstance(target, bool)
        and target > 0
        and isinstance(days, int)
        and not isinstance(days, bool)
        and days > 0
        and rule.get("auto_archive_if_missed") is True
        and deadline is not None
    )
    smoke_has_signal = any(
        isinstance(smoke.get(k), int)
        and not isinstance(smoke.get(k), bool)
        and smoke.get(k, 0) > 0
        for k in ("clicks", "reply_count", "deposit_count")
    )
    smoke_proven = _valid_http_url(smoke.get("evidence_url")) and smoke_has_signal
    demand_ready = (
        not errors
        and bool(valid_pain)
        and isinstance(price, (int, float))
        and not isinstance(price, bool)
        and price > 0
        and _valid_http_url(price_url)
        and isinstance(workaround, str)
        and bool(workaround.strip())
        and commitment_valid
        and smoke_proven
    )

    if (
        commitment_valid
        and rule.get("auto_archive_if_missed") is True
        and deadline <= current
        and paid_customers < target
    ):
        status = "archived_no_wtp"
        reasons.append(
            f"commitment deadline expired: {paid_customers}/{target} verified paid customers"
        )
    elif demand_ready and verified_receipts and paid_customers >= target:
        status = "revenue_verified"
    elif demand_ready and verified_commitments:
        status = "buyer_committed"
    elif demand_ready:
        status = "demand_evidenced"
    else:
        status = "signal"
        if not valid_pain:
            reasons.append("demand requires at least one valid documented pain source")
        if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
            reasons.append("demand requires a positive existing_price_anchor_usd")
        if not _valid_http_url(price_url):
            reasons.append(
                "demand requires an evidence URL for the existing paid-market price anchor"
            )
        if not isinstance(workaround, str) or not workaround.strip():
            reasons.append("demand requires workaround_today")
        if not commitment_valid:
            reasons.append(
                "demand requires a valid commitment_rule with deadline and auto-archive"
            )
        if not smoke_proven:
            reasons.append(
                "demand requires a zero-build smoke test with measurable clicks, replies, or deposits and an evidence URL"
            )

    result["status"] = status
    result["validation_score"] = score_opportunity(result)
    result["validation_evidence"] = {
        **evidence,
        "tier": status,
        "verified_paid_customer_count": paid_customers,
    }
    result["gate_reasons"] = reasons
    result["autonomy_level"] = "supervised"
    if free_resources is not None:
        from .free_resource_scout import enrich_opportunity_with_free_resources

        result = enrich_opportunity_with_free_resources(
            result,
            free_resources,
            user_eligibility_tags=user_eligibility_tags or [],
            now=now,
            commercial_use_required=commercial_use_required,
        )
    return result
