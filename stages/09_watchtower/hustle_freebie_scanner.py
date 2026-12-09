"""Offline, evidence-first side-hustle and free-resource evaluators.

No job applications, purchases, payments, referrals, or account actions occur here.
Scores are triage signals, not proof that an offer is legitimate or profitable.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import math
from typing import Any
from urllib.parse import urlparse


def _https_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc) and not parsed.username and not parsed.password


def _aware_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("observed_at must include a timezone")
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True)
class HustleAssessment:
    listing_id: str
    title: str
    risk_level: str
    risk_flags: tuple[str, ...]
    estimated_net_earnings: float | None
    estimated_net_hourly: float | None
    earnings_data_complete: bool
    requires_human_review: bool
    guaranteed_income: bool = False
    application_or_payment_automation_enabled: bool = False


@dataclass(frozen=True)
class FreebieAssessment:
    listing_id: str
    title: str
    genuinely_free_based_on_inputs: bool
    total_known_cost: float
    hidden_cost_flags: tuple[str, ...]
    eligibility_known: bool
    expiration_known: bool
    requires_human_review: bool = True
    redemption_automation_enabled: bool = False


class HustleFreebieScanner:
    """Deterministic, conservative scoring for user-selected source observations."""

    HUSTLE_LANE = "hustles"
    FREEBIE_LANE = "free_resources"

    @staticmethod
    def _base(data: dict[str, Any]) -> None:
        for key in ("listing_id", "title", "source_id", "source_url", "observed_at"):
            if not isinstance(data.get(key), str) or not data[key].strip():
                raise ValueError(f"{key} is required")
        if not _https_url(data["source_url"]):
            raise ValueError("source_url must be a credential-free HTTPS URL")
        _aware_timestamp(data["observed_at"])

    @classmethod
    def assess_hustle(cls, data: dict[str, Any]) -> HustleAssessment:
        cls._base(data)
        flags: list[str] = []
        upfront = data.get("upfront_fee_usd", 0)
        if isinstance(upfront, bool) or not isinstance(upfront, (int, float)) or upfront < 0:
            raise ValueError("upfront_fee_usd must be a non-negative number")
        if upfront > 0:
            flags.append("upfront_payment_required")
        if data.get("recruitment_required") is True:
            flags.append("income_depends_on_recruiting")
        if data.get("guaranteed_income_claim") is True:
            flags.append("guaranteed_income_claim")
        if data.get("get_rich_quick_claim") is True:
            flags.append("get_rich_quick_or_effortless_wealth_claim")
        if data.get("unrealistic_return_claim") is True:
            flags.append("unrealistic_return_claim")
        if data.get("pressure_tactics") is True:
            flags.append("high_pressure_sales_tactics")
        if data.get("payout_evidence_verified") is not True:
            flags.append("payout_evidence_not_verified")
        if data.get("business_identity_verified") is not True:
            flags.append("business_identity_not_verified")
        if data.get("licensing_required") is True and data.get("licensing_verified") is not True:
            flags.append("required_license_not_verified")
        if data.get("material_terms_disclosed") is not True:
            flags.append("material_terms_not_disclosed")
        if data.get("employment_status") == "employee" and data.get("employer_payroll_verified") is not True:
            flags.append("payroll_or_employer_not_verified")

        gross = data.get("gross_earnings_usd")
        hours = data.get("hours_required")
        costs = data.get("other_costs_usd", 0)
        fees = data.get("platform_fees_usd", 0)
        numeric = (gross, hours, costs, fees)
        complete = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in numeric)
        if complete and (not all(math.isfinite(float(v)) for v in numeric) or gross < 0 or hours <= 0 or costs < 0 or fees < 0):
            raise ValueError("earnings, hours and costs must be valid non-negative values; hours must be positive")
        net = round(float(gross) - float(costs) - float(fees), 2) if complete else None
        hourly = round(net / float(hours), 2) if complete else None
        if not complete:
            flags.append("net_earnings_cannot_be_estimated_from_supplied_data")
        if complete and net <= 0:
            flags.append("estimated_net_earnings_not_positive")

        severe = {"income_depends_on_recruiting", "high_pressure_sales_tactics", "required_license_not_verified"}
        elevated = {"upfront_payment_required", "guaranteed_income_claim", "get_rich_quick_or_effortless_wealth_claim", "unrealistic_return_claim"}
        if severe.intersection(flags):
            risk = "high"
        elif elevated.intersection(flags) or len(flags) >= 4:
            risk = "elevated"
        elif flags:
            risk = "caution"
        else:
            risk = "unverified"
        return HustleAssessment(
            listing_id=data["listing_id"], title=data["title"], risk_level=risk,
            risk_flags=tuple(flags), estimated_net_earnings=net,
            estimated_net_hourly=hourly, earnings_data_complete=complete,
            requires_human_review=True,
        )

    @classmethod
    def assess_freebie(cls, data: dict[str, Any]) -> FreebieAssessment:
        cls._base(data)
        cost_fields = ("item_price_usd", "shipping_usd", "handling_usd", "required_membership_usd")
        costs: dict[str, float] = {}
        for field in cost_fields:
            value = data.get(field, 0)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"{field} must be a non-negative number")
            costs[field] = float(value)
        flags: list[str] = []
        if costs["item_price_usd"] > 0:
            flags.append("item_not_free")
        if costs["shipping_usd"] > 0:
            flags.append("shipping_cost")
        if costs["handling_usd"] > 0:
            flags.append("handling_cost")
        if costs["required_membership_usd"] > 0:
            flags.append("paid_membership_required")
        if data.get("payment_card_required") is True:
            flags.append("payment_card_required")
        if data.get("trial_auto_renews") is True:
            flags.append("auto_renewing_trial")
        if data.get("personal_data_exchange_required") is True:
            flags.append("personal_data_required")
        if data.get("eligibility_verified") is not True:
            flags.append("eligibility_not_verified")
        if data.get("source_terms_reviewed") is not True:
            flags.append("source_terms_not_reviewed")
        total = round(sum(costs.values()), 2)
        return FreebieAssessment(
            listing_id=data["listing_id"], title=data["title"],
            genuinely_free_based_on_inputs=(total == 0 and not any(
                flag in flags for flag in ("payment_card_required", "auto_renewing_trial", "paid_membership_required", "personal_data_required")
            )),
            total_known_cost=total, hidden_cost_flags=tuple(flags),
            eligibility_known=data.get("eligibility_verified") is True,
            expiration_known=bool(data.get("expires_at")),
        )

    @staticmethod
    def to_record(assessment: HustleAssessment | FreebieAssessment) -> dict[str, Any]:
        """JSON-ready result; callers must preserve source provenance alongside it."""
        return asdict(assessment)
