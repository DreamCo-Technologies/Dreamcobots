"""Transparent real-estate hustle earnings scenarios.

These are arithmetic scenarios, not forecasts. Only closed and settled fees
count as realized revenue. This module does not predict deal volume.
"""
from __future__ import annotations

from math import isfinite
from typing import Any


def calculate_earnings_scenario(
    *,
    closed_deals_per_month: int,
    average_collected_fee: float,
    partner_split_percent: float = 0.0,
    monthly_operating_costs: float = 0.0,
    one_time_setup_costs: float = 0.0,
) -> dict[str, Any]:
    """Calculate gross collected fees and pre-tax operating contribution."""
    if isinstance(closed_deals_per_month, bool) or not isinstance(closed_deals_per_month, int):
        raise ValueError("closed_deals_per_month must be an integer")
    if closed_deals_per_month < 0 or closed_deals_per_month > 100:
        raise ValueError("closed_deals_per_month must be between 0 and 100")
    values = (average_collected_fee, partner_split_percent, monthly_operating_costs, one_time_setup_costs)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not isfinite(v) for v in values):
        raise ValueError("all monetary and percentage inputs must be finite numbers")
    if average_collected_fee < 0 or monthly_operating_costs < 0 or one_time_setup_costs < 0:
        raise ValueError("fees and costs cannot be negative")
    if not 0 <= partner_split_percent <= 100:
        raise ValueError("partner_split_percent must be between 0 and 100")

    gross = closed_deals_per_month * float(average_collected_fee)
    partner_share = gross * (float(partner_split_percent) / 100.0)
    retained_before_costs = gross - partner_share
    monthly_net = retained_before_costs - float(monthly_operating_costs)
    first_month_net = monthly_net - float(one_time_setup_costs)
    return {
        "scenario_only": True,
        "closed_deals_per_month": closed_deals_per_month,
        "average_collected_fee": round(float(average_collected_fee), 2),
        "gross_collected_fees": round(gross, 2),
        "partner_share": round(partner_share, 2),
        "retained_before_costs": round(retained_before_costs, 2),
        "monthly_operating_costs": round(float(monthly_operating_costs), 2),
        "pre_tax_operating_contribution": round(monthly_net, 2),
        "first_month_pre_tax_contribution": round(first_month_net, 2),
        "taxes_and_unmodeled_costs_included": False,
        "realized_income_definition": "closed_and_settled_fees_only",
        "not_a_forecast": True,
    }
