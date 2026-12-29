"""Travel quote comparison and package economics with fail-closed booking gates.

No live fares are fetched and no reservations, payments, or supplier submissions
are made here. Provider adapters must supply timestamped, sourced quotes.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

COST_COMPONENTS = (
    "base_fare",
    "taxes",
    "baggage",
    "seat_selection",
    "resort_destination_fees",
    "local_transit",
    "airport_transfers",
    "parking",
    "foreign_transaction_fees",
    "travel_insurance",
    "visa_entry_costs",
    "fx_spread",
    "booking_fees",
    "mandatory_addons",
)


def _time(value: Any) -> datetime | None:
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


def _https(value: Any) -> bool:
    try:
        parsed = urlparse(str(value))
        host = (parsed.hostname or "").lower().rstrip(".")
        shorteners = {
            "bit.ly",
            "tinyurl.com",
            "t.co",
            "goo.gl",
            "ow.ly",
            "buff.ly",
            "rebrand.ly",
            "cutt.ly",
            "shorturl.at",
        }
        redirect_keys = {
            "url",
            "u",
            "redirect",
            "redirect_url",
            "target",
            "dest",
            "destination",
            "aff",
            "affiliate",
            "ref",
            "referrer",
        }
        return (
            parsed.scheme == "https"
            and bool(host)
            and not parsed.username
            and not parsed.password
            and parsed.port in (None, 443)
            and host not in shorteners
            and not any(host.endswith("." + domain) for domain in shorteners)
            and not any(key.lower() in redirect_keys for key in parse_qs(parsed.query))
            and not parsed.path.lower().startswith(
                ("/redirect", "/out", "/click", "/go/")
            )
        )
    except (TypeError, ValueError):
        return False


def normalize_travel_quote(
    quote: dict[str, Any], *, now: datetime | None = None, max_age_hours: int = 6
) -> dict[str, Any]:
    """Normalize a provider quote to USD; missing fees make it non-comparable."""
    result = deepcopy(quote) if isinstance(quote, dict) else {"_invalid_input": True}
    current = now or datetime.now(UTC)
    current = (
        current.replace(tzinfo=UTC)
        if current.tzinfo is None
        else current.astimezone(UTC)
    )
    errors: list[str] = []
    if not result.get("quote_id") or not result.get("supplier"):
        errors.append("quote_id and supplier are required")
    if (
        not isinstance(result.get("comparison_key"), str)
        or not result["comparison_key"].strip()
    ):
        errors.append(
            "comparison_key is required to prove quotes describe the same trip"
        )
    trip = result.get("trip_constraints")
    if (
        not isinstance(trip, dict)
        or not all(
            isinstance(trip.get(key), str) and trip[key].strip()
            for key in (
                "origin",
                "destination",
                "departure_date",
                "service_scope",
                "cabin_class",
            )
        )
        or not isinstance(trip.get("traveler_count"), int)
        or trip["traveler_count"] < 1
    ):
        errors.append(
            "trip_constraints must include origin, destination, departure_date, service_scope, cabin_class, and positive traveler_count"
        )
    if not _https(result.get("supplier_url")):
        errors.append("supplier_url must be a direct HTTPS source")
    retrieved = _time(result.get("retrieved_at"))
    fresh = (
        retrieved is not None
        and retrieved <= current + timedelta(minutes=5)
        and current - retrieved <= timedelta(hours=max_age_hours)
    )
    if not fresh:
        errors.append("quote is stale, missing retrieval time, or future-dated")
    currency = result.get("currency")
    rate = result.get("fx_to_usd")
    rate_checked = _time(result.get("fx_rate_checked_at"))
    if currency != "USD" and (
        not isinstance(rate, (int, float))
        or isinstance(rate, bool)
        or rate <= 0
        or rate_checked is None
        or current - rate_checked > timedelta(hours=24)
        or rate_checked > current + timedelta(minutes=5)
        or not _https(result.get("fx_rate_source_url"))
    ):
        errors.append("non-USD quote requires a fresh, sourced FX conversion rate")
    multiplier = (
        1.0
        if currency == "USD"
        else (
            float(rate)
            if isinstance(rate, (int, float))
            and not isinstance(rate, bool)
            and rate > 0
            else None
        )
    )
    components = result.get("costs") if isinstance(result.get("costs"), dict) else {}
    normalized: dict[str, float] = {}
    unknown: list[str] = []
    for component in COST_COMPONENTS:
        value = components.get(component)
        if value is None:
            unknown.append(component)
        elif (
            not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0
        ):
            errors.append(
                f"costs.{component} must be a non-negative number or explicit zero"
            )
        elif multiplier is not None:
            normalized[component] = round(float(value) * multiplier, 2)
    if "base_fare" not in normalized:
        errors.append("base_fare is required")
    total = round(sum(normalized.values()), 2) if normalized else None
    result["costs_usd"] = normalized
    result["known_total_usd"] = total
    result["unknown_cost_components"] = unknown
    result["all_in_total_usd"] = total if not unknown and not errors else None
    result["fresh"] = fresh
    result["comparable"] = not errors and not unknown and total is not None
    result["quote_errors"] = errors + (
        ["all-in fees are incomplete; missing components must be confirmed"]
        if unknown
        else []
    )
    result["price_warning"] = (
        None if fresh else "Price may have changed; re-quote before relying on it."
    )
    return result


def compare_travel_quotes(
    quotes: Iterable[dict[str, Any]],
    *,
    now: datetime | None = None,
    max_age_hours: int = 6,
) -> dict[str, Any]:
    """Compare at least two fresh complete quotes and expose savings transparently."""
    normalized = [
        normalize_travel_quote(q, now=now, max_age_hours=max_age_hours) for q in quotes
    ]
    comparable = [q for q in normalized if q["comparable"]]
    keys = {q.get("comparison_key") for q in comparable}
    constraints = {
        json.dumps(q.get("trip_constraints"), sort_keys=True, separators=(",", ":"))
        for q in comparable
    }
    if len(keys) != 1 or len(constraints) != 1:
        return {
            "status": "incomparable_trip_constraints",
            "quotes": normalized,
            "savings_usd": None,
            "recommendation": None,
        }
    comparable = sorted(comparable, key=lambda q: q["all_in_total_usd"])
    if len(comparable) < 2:
        return {
            "status": "insufficient_comparable_quotes",
            "quotes": normalized,
            "savings_usd": None,
            "recommendation": None,
        }
    baseline = comparable[-1]["all_in_total_usd"]
    best = comparable[0]
    return {
        "status": "compared",
        "quotes": normalized,
        "best_quote_id": best["quote_id"],
        "best_all_in_total_usd": best["all_in_total_usd"],
        "baseline_quote_id": comparable[-1]["quote_id"],
        "baseline_all_in_total_usd": baseline,
        "savings_usd": round(baseline - best["all_in_total_usd"], 2),
        "savings_basis": "difference between supplied fresh comparable quotes; not guaranteed savings",
        "recommendation": best["quote_id"],
    }


def calculate_package_economics(package: dict[str, Any]) -> dict[str, Any]:
    """Calculate digital/affiliate/hosted package unit economics, not a booking."""
    result = deepcopy(package)
    errors: list[str] = []
    cost = result.get("base_cost_estimate_usd")
    model = (
        result.get("markup_or_fee_model")
        if isinstance(result.get("markup_or_fee_model"), dict)
        else {}
    )
    payment_pct = model.get("payment_fee_pct")
    payment_fixed = model.get("payment_fee_fixed_usd")
    platform_pct = model.get("platform_fee_pct")
    platform_fixed = model.get("platform_fee_fixed_usd")
    refund_reserve_pct = model.get("refund_reserve_pct")
    fulfillment_cost = model.get("fulfillment_cost_usd")
    if not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost < 0:
        errors.append("base_cost_estimate_usd must be non-negative")
    for field, value in (
        ("payment_fee_pct", payment_pct),
        ("platform_fee_pct", platform_pct),
        ("refund_reserve_pct", refund_reserve_pct),
    ):
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not 0 <= value < 100
        ):
            errors.append(f"{field} must be explicitly set between 0 and 100")
    for field, value in (
        ("payment_fee_fixed_usd", payment_fixed),
        ("platform_fee_fixed_usd", platform_fixed),
        ("fulfillment_cost_usd", fulfillment_cost),
    ):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
            errors.append(f"{field} must be explicitly set to a non-negative amount")
    kind = model.get("type")
    if kind == "fixed_fee":
        fee = model.get("amount_usd")
        if not isinstance(fee, (int, float)) or isinstance(fee, bool) or fee < 0:
            errors.append("fixed_fee requires non-negative amount_usd")
        else:
            retail = float(cost or 0) + float(fee)
    elif kind == "markup_pct":
        pct = model.get("percent")
        if not isinstance(pct, (int, float)) or isinstance(pct, bool) or pct < 0:
            errors.append("markup_pct requires non-negative percent")
        else:
            retail = float(cost or 0) * (1 + float(pct) / 100)
    elif kind == "commission_pct":
        pct = model.get("percent")
        if (
            not isinstance(pct, (int, float))
            or isinstance(pct, bool)
            or not 0 <= pct <= 100
        ):
            errors.append("commission_pct requires percent from 0 to 100")
        else:
            retail = float(cost or 0)
            result["commission_estimate_usd"] = round(retail * float(pct) / 100, 2)
    else:
        errors.append(
            "markup_or_fee_model.type must be fixed_fee, markup_pct, or commission_pct"
        )
        retail = None
    if retail is not None and not errors:
        payment_fee = round(retail * float(payment_pct) / 100 + float(payment_fixed), 2)
        platform_fee = round(
            retail * float(platform_pct) / 100 + float(platform_fixed), 2
        )
        refund_reserve = round(retail * float(refund_reserve_pct) / 100, 2)
        fulfillment = float(fulfillment_cost)
        commission = float(result.get("commission_estimate_usd", 0))
        result["suggested_retail_usd"] = round(retail, 2)
        result["payment_fee_estimate_usd"] = payment_fee
        result["platform_fee_estimate_usd"] = platform_fee
        result["refund_reserve_estimate_usd"] = refund_reserve
        result["fulfillment_cost_usd"] = fulfillment
        result["estimated_net_margin_usd"] = round(
            retail
            - float(cost)
            - payment_fee
            - platform_fee
            - refund_reserve
            - fulfillment
            + commission,
            2,
        )
        result["margin_is_estimate"] = True
        if result["estimated_net_margin_usd"] <= 0:
            errors.append(
                "estimated net margin must be positive after all configured fees, fulfillment, and refund reserve"
            )
    else:
        result["suggested_retail_usd"] = None
        result["estimated_net_margin_usd"] = None
    result["economics_errors"] = errors
    result["bookable"] = False
    result["external_booking_authorized"] = False
    return result


def booking_authorization_gate(
    *,
    booking_type: str,
    user_approved: bool,
    licensing_verified: bool = False,
    host_agreement_verified: bool = False,
    seller_of_travel_verified: bool = False,
    supplier_terms_verified: bool = False,
    payment_authorized: bool = False,
) -> dict[str, Any]:
    """A hosted booking needs explicit approval and jurisdictional/supplier proof."""
    if booking_type == "digital_itinerary":
        allowed = bool(user_approved)
        requirements = [] if allowed else ["explicit user approval"]
    elif booking_type in {
        "affiliate_referral",
        "hosted_booking",
        "commissioned_package",
    }:
        requirements = []
        if not user_approved:
            requirements.append("explicit user approval")
        if not supplier_terms_verified:
            requirements.append("verified supplier terms and cancellation policy")
        if booking_type in {"hosted_booking", "commissioned_package"}:
            if not licensing_verified:
                requirements.append("verified licensing for target jurisdiction")
            if not host_agreement_verified:
                requirements.append("verified host-agency agreement")
            if not seller_of_travel_verified:
                requirements.append(
                    "verified seller-of-travel applicability and compliance"
                )
        if not payment_authorized:
            requirements.append("separate explicit payment authorization")
        allowed = not requirements
    else:
        allowed = False
        requirements = ["recognized booking_type"]
    return {
        "booking_type": booking_type,
        "authorized": allowed,
        "requirements_not_met": requirements,
        "payment_or_booking_executed": False,
    }


def build_travel_package(
    package: dict[str, Any], *, approval: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Build an auditable proposal; this function never submits a reservation."""
    result = calculate_package_economics(package)
    persona = result.get("target_persona")
    if not isinstance(persona, str) or not persona.strip():
        result.setdefault("economics_errors", []).append("target_persona is required")
    if (
        not isinstance(result.get("season_window"), str)
        or not result["season_window"].strip()
    ):
        result.setdefault("economics_errors", []).append("season_window is required")
    suppliers = result.get("supplier_links")
    if (
        not isinstance(suppliers, list)
        or not suppliers
        or any(not _https(x) for x in suppliers)
    ):
        result.setdefault("economics_errors", []).append(
            "supplier_links must contain direct HTTPS URLs"
        )
    if (
        not isinstance(result.get("cancellation_policy"), str)
        or not result["cancellation_policy"].strip()
    ):
        result.setdefault("economics_errors", []).append(
            "cancellation_policy is required"
        )
    if (
        not isinstance(result.get("base_cost_estimate_includes"), list)
        or not result["base_cost_estimate_includes"]
        or any(
            not isinstance(x, str) or not x.strip()
            for x in result["base_cost_estimate_includes"]
        )
    ):
        result.setdefault("economics_errors", []).append(
            "base_cost_estimate_includes must itemize what is included in estimated cost"
        )
    if (
        not isinstance(result.get("disclosures"), list)
        or not result["disclosures"]
        or any(not isinstance(x, str) or not x.strip() for x in result["disclosures"])
    ):
        result.setdefault("economics_errors", []).append("disclosures are required")
    if result.get("booking_type") == "affiliate_referral" and not any(
        "affiliate" in x.lower() or "commission" in x.lower()
        for x in result.get("disclosures", [])
        if isinstance(x, str)
    ):
        result.setdefault("economics_errors", []).append(
            "affiliate referral proposals require an explicit affiliate/commission disclosure"
        )
    gate = approval or {}
    result["booking_gate"] = booking_authorization_gate(
        booking_type=result.get("booking_type", "digital_itinerary"),
        user_approved=gate.get("user_approved") is True,
        licensing_verified=gate.get("licensing_verified") is True,
        host_agreement_verified=gate.get("host_agreement_verified") is True,
        seller_of_travel_verified=gate.get("seller_of_travel_verified") is True,
        supplier_terms_verified=gate.get("supplier_terms_verified") is True,
        payment_authorized=gate.get("payment_authorized") is True,
    )
    result["bookable"] = False
    result["external_booking_authorized"] = False
    result["proposal_ready"] = not result.get("economics_errors")
    return result
