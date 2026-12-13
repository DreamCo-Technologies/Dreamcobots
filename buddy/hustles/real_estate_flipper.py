"""Explainable Watchtower scoring and human-gated real-estate hustle plans.

This module scores supplied, provenance-backed records. It does not scrape sites,
contact people, determine legal compliance, value property autonomously, or promise
that a transaction can be completed with zero cash.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from buddy.gps.hustle_ledger import BuddyGPSLedger


REHAB_COST_PER_SQFT = {
    "cosmetic": 15.0,
    "moderate": 35.0,
    "heavy": 60.0,
    "land": 0.0,
}
PROPERTY_SIGNAL_TAGS = {
    "foreclosure_filing", "foreclosure_auction_notice", "reo_listing",
    "estate_property_listing", "court_ordered_property_sale_listing",
    "stale_listing", "price_reduction", "as_is", "as_is_listing",
    "cash_only", "cash_only_listing", "code_violation", "code_violation_verified",
    "vacant_property", "vacant_property_verified", "auction_notice",
}
SUPPORTED_STRATEGIES = {
    "assignable_wholesale", "co_wholesale_jv", "buyer_first",
    "land_infill", "small_multifamily", "commercial",
}


def _finite_number(value: Any, field: str, *, minimum: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(result) or result < minimum:
        raise ValueError(f"{field} must be finite and at least {minimum}")
    return result


@dataclass(frozen=True)
class Underwriting:
    arv_low: float
    arv_high: float
    repair_low: float
    repair_high: float
    seller_contract_price: float
    target_assignment_fee: float = 10000.0
    closing_holding_buffer: float = 3000.0
    buyer_discount: float = 0.70


class ContractFlippingEngine:
    """Score deals without treating estimates as verified facts or legal advice."""

    def __init__(
        self,
        gps_ledger: BuddyGPSLedger | None = None,
        *,
        qualification_score: int = 75,
        minimum_net_spread: float = 8000.0,
        minimum_safety_buffer: float = 5000.0,
    ) -> None:
        if not 0 <= qualification_score <= 100:
            raise ValueError("qualification_score must be between 0 and 100")
        self.gps = gps_ledger
        self.qualification_score = qualification_score
        self.minimum_net_spread = _finite_number(minimum_net_spread, "minimum_net_spread")
        self.minimum_safety_buffer = _finite_number(minimum_safety_buffer, "minimum_safety_buffer")

    @staticmethod
    def _underwrite(lead: dict[str, Any]) -> dict[str, float]:
        arv_low = _finite_number(lead.get("arv_low"), "arv_low")
        arv_high = _finite_number(lead.get("arv_high"), "arv_high")
        if arv_high < arv_low:
            raise ValueError("arv_high cannot be below arv_low")
        repair_low = _finite_number(lead.get("repair_low", 0), "repair_low")
        repair_high = _finite_number(lead.get("repair_high", repair_low), "repair_high")
        if repair_high < repair_low:
            raise ValueError("repair_high cannot be below repair_low")
        contract_price = _finite_number(lead.get("seller_contract_price", lead.get("asking_price")), "seller_contract_price")
        target_fee = _finite_number(lead.get("target_assignment_fee", 10000), "target_assignment_fee")
        buffer = _finite_number(lead.get("closing_holding_buffer", 3000), "closing_holding_buffer")
        discount = _finite_number(lead.get("buyer_discount", 0.70), "buyer_discount")
        if discount > 1:
            raise ValueError("buyer_discount must not exceed 1")
        # Conservative: low ARV, high repairs and full cost buffer.
        conservative_end_buyer_ceiling = arv_low * discount - repair_high - buffer
        conservative_spread = conservative_end_buyer_ceiling - contract_price
        conservative_net = conservative_spread - target_fee
        max_offer = conservative_end_buyer_ceiling - target_fee
        return {
            "arv_low": arv_low, "arv_high": arv_high, "repair_low": repair_low,
            "repair_high": repair_high, "seller_contract_price": contract_price,
            "target_assignment_fee": target_fee, "closing_holding_buffer": buffer,
            "buyer_discount": discount, "conservative_end_buyer_ceiling": conservative_end_buyer_ceiling,
            "conservative_gross_spread": conservative_spread,
            "conservative_net_after_target_fee": conservative_net,
            "max_allowable_offer": max_offer,
        }

    def evaluate_deal(self, *, tenant_id: str, user_id: str, lead: dict[str, Any], record_event: bool = True) -> dict[str, Any]:
        if not tenant_id.strip() or not user_id.strip():
            raise ValueError("tenant_id and user_id are required")
        state = str(lead.get("state", "")).upper()
        zip_code = str(lead.get("zip_code", ""))
        if len(zip_code) not in (5, 10) or not zip_code[:5].isdigit():
            raise ValueError("zip_code must be a valid US ZIP or ZIP+4")
        strategy = str(lead.get("strategy", "assignable_wholesale"))
        if strategy not in SUPPORTED_STRATEGIES:
            raise ValueError("unsupported strategy")
        economics = self._underwrite(lead)

        days_on_market = int(_finite_number(lead.get("days_on_market", 0), "days_on_market"))
        tags = {str(tag).lower() for tag in lead.get("property_signal_tags", [])}
        # Do not use probate, divorce, bankruptcy, age, health, or personal hardship as a score.
        property_signal = days_on_market >= 60 or bool(tags & PROPERTY_SIGNAL_TAGS)
        verified_sources = bool(lead.get("source_provenance_verified", False))
        score = 30 if property_signal and verified_sources else 0
        margin_pass = economics["conservative_net_after_target_fee"] >= self.minimum_net_spread
        score += 30 if margin_pass else 0

        emd = _finite_number(lead.get("emd_required", 0), "emd_required")
        inspection_days = int(_finite_number(lead.get("inspection_period_days", 0), "inspection_period_days"))
        buyer_funded_emd_verified = bool(lead.get("buyer_funded_emd_verified", False))
        zero_cash_claim_supported = emd == 0 or (buyer_funded_emd_verified and bool(lead.get("title_company_escrow_confirmation", False)))
        zero_cash_feasible = zero_cash_claim_supported and bool(lead.get("no_unfunded_obligations_confirmed", False))
        score += 20 if zero_cash_feasible else 0

        cash_sales = int(_finite_number(lead.get("verified_cash_sales_1mi_90d", 0), "verified_cash_sales_1mi_90d"))
        cash_sales_provenance = bool(lead.get("cash_sales_source_verified", False))
        buyer_demand_evidence = cash_sales >= 3 and cash_sales_provenance
        score += 20 if buyer_demand_evidence else 0

        # Cash-sale comps indicate market activity, not three identified buyers.
        identified_buyers = int(_finite_number(lead.get("identified_vetted_buyers", 0), "identified_vetted_buyers"))
        buyer_matches = int(_finite_number(lead.get("verified_buyer_matches", 0), "verified_buyer_matches"))
        pre_matched_buyer = buyer_matches >= 1 and bool(lead.get("buyer_match_evidence_verified", False))

        risk_flags: list[str] = []
        if not verified_sources:
            risk_flags.append("PROPERTY_SOURCE_PROVENANCE_UNVERIFIED")
        if not cash_sales_provenance:
            risk_flags.append("CASH_SALE_EVIDENCE_UNVERIFIED")
        if not zero_cash_feasible:
            risk_flags.append("ZERO_CASH_NOT_VERIFIED")
        if inspection_days < 10:
            risk_flags.append("INSPECTION_WINDOW_UNDER_10_DAYS_OR_UNVERIFIED")
        if not pre_matched_buyer:
            risk_flags.append("NO_VERIFIED_PREMATCHED_BUYER")
        if economics["conservative_net_after_target_fee"] < self.minimum_safety_buffer:
            risk_flags.append("MARGIN_BELOW_SAFETY_BUFFER")
        if emd > 0 and not buyer_funded_emd_verified:
            risk_flags.append("BUYER_FUNDED_EMD_NOT_VERIFIED")

        jv_ready = strategy != "co_wholesale_jv" or all(bool(lead.get(key, False)) for key in (
            "verified_jv_partner", "jv_agreement_approved", "contract_assignability_verified"
        ))
        if strategy == "co_wholesale_jv" and not jv_ready:
            risk_flags.append("CO_WHOLESALE_JV_PARTNER_AGREEMENT_OR_ASSIGNABILITY_UNVERIFIED")

        qualified = (
            score >= self.qualification_score
            and margin_pass
            and economics["conservative_net_after_target_fee"] >= self.minimum_safety_buffer
            and zero_cash_feasible
            and pre_matched_buyer
            and jv_ready
        )
        compliance_status = str(lead.get("jurisdiction_review_status", "NOT_REVIEWED"))
        compliance_blocked = compliance_status != "APPROVED_FOR_THIS_WORKFLOW"
        if compliance_blocked:
            risk_flags.append("JURISDICTION_REVIEW_REQUIRED_OR_BLOCKED")
        if compliance_blocked:
            qualified = False

        deal_id = str(lead.get("deal_id") or f"RE-{zip_code}-{str(lead.get('property_id', 'UNVERIFIED'))}")
        result = {
            "deal_id": deal_id,
            "qualified_for_human_review": qualified,
            "hustle_score": min(score, 100),
            "strategy": strategy,
            "market": f"{zip_code}, {state}",
            "economics": {key: round(value, 2) for key, value in economics.items()},
            "evidence": {
                "property_sources_verified": verified_sources,
                "verified_cash_sales_1mi_90d": cash_sales if cash_sales_provenance else None,
                "cash_sales_are_not_buyer_identity_proof": True,
                "identified_vetted_buyers": identified_buyers,
                "verified_buyer_matches": buyer_matches if lead.get("buyer_match_evidence_verified", False) else 0,
                "zero_cash_feasibility_verified": zero_cash_feasible,
                "inspection_period_days": inspection_days,
            },
            "compliance": {
                "jurisdiction_review_status": compliance_status,
                "state": state,
                "warning": "Not legal advice. No contract or property marketing until state-specific counsel-approved workflow and required disclosures are verified.",
            },
            "risk_flags": risk_flags,
            "human_approval_required": True,
            "external_actions_enabled": False,
            "next_action": "HUMAN_REVIEW_ONLY" if qualified else "HOLD_AND_RESOLVE_RISK_FLAGS",
            "no_money_down_disclaimer": "Zero upfront cash is not guaranteed. Deposits, inspections, title, legal, access, and termination obligations may still create costs or liability.",
        }

        if self.gps and record_event:
            result["gps_receipt"] = self.gps.log_event(
                tenant_id=tenant_id, user_id=user_id, hustle_domain="REAL_ESTATE_CONTRACT_FLIPPING",
                deal_id=deal_id, stage="SCORED_PENDING_HUMAN_REVIEW" if qualified else "HELD_BY_GUARDRAILS",
                actor="BUDDY_WATCHTOWER_SCORER", upfront_cash_required=(0.0 if (emd == 0 or (buyer_funded_emd_verified and bool(lead.get("title_company_escrow_confirmation", False)))) else emd),
                projected_profit=max(economics["conservative_net_after_target_fee"], 0.0) if qualified else 0.0,
                market_region=f"{state}-{zip_code}",
                approval_status="PENDING_HUMAN_REVIEW" if qualified else "NOT_APPROVED",
                metadata={"hustle_score": score, "strategy": strategy, "risk_flags": risk_flags},
            )
        return result
