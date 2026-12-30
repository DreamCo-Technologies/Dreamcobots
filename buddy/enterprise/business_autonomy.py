"""Governed business autonomy planning for capital, procurement, contracts and tooling.

This module performs evidence-bound discovery normalization, readiness analysis,
matching and draft preparation. It does not submit credit applications, trigger
credit inquiries, send messages, submit bids, sign agreements, place orders or pay.
Live data must come from explicitly configured source adapters; missing evidence
is reported as unknown, never guessed.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Protocol


class ActionRiskTier(str, Enum):
    READ_ONLY = "read_only"
    DRAFT_PREP = "draft_prep"
    EXTERNAL_SEND = "external_send"
    FINANCIAL_LEGAL = "financial_legal"


class EvidenceStatus(str, Enum):
    VERIFIED = "verified"
    USER_SUPPLIED = "user_supplied_unverified"
    MISSING = "missing"
    EXPIRED = "expired"
    CONFLICTING = "conflicting"


@dataclass(frozen=True)
class EvidenceItem:
    name: str
    status: EvidenceStatus
    source: str | None = None
    observed_at: str | None = None
    expires_at: str | None = None
    sha256: str | None = None
    notes: str | None = None


@dataclass(frozen=True)
class FundingOffer:
    offer_id: str
    provider: str
    product_type: str
    source_url: str
    source_observed_at: str
    apr_min: float | None = None
    apr_max: float | None = None
    annual_fee: float | None = None
    origination_fee_percent: float | None = None
    introductory_apr_percent: float | None = None
    introductory_months: int | None = None
    credit_pull_type: str = "unknown"
    stated_minimum_revenue: float | None = None
    stated_minimum_time_in_business_months: int | None = None
    stated_credit_requirements: str | None = None
    maximum_amount: float | None = None
    source_verified: bool = False
    terms_text: str | None = None


@dataclass(frozen=True)
class FundingProfile:
    business_name: str
    jurisdiction: str
    entity_type: str | None = None
    time_in_business_months: int | None = None
    annual_revenue: float | None = None
    monthly_revenue: float | None = None
    average_monthly_deposits: float | None = None
    requested_amount: float | None = None
    intended_use: str | None = None
    evidence: tuple[EvidenceItem, ...] = ()


@dataclass(frozen=True)
class Supplier:
    supplier_id: str
    legal_name: str
    source_url: str
    source_observed_at: str
    country: str | None = None
    product_categories: tuple[str, ...] = ()
    minimum_order_quantity: int | None = None
    unit_price: float | None = None
    currency: str | None = None
    lead_time_days: int | None = None
    payment_terms: str | None = None
    license_or_registration_evidence: str | None = None
    review_evidence: str | None = None
    sanctions_screening_status: str = "not_checked"
    verified: bool = False


@dataclass(frozen=True)
class ContractOpportunity:
    opportunity_id: str
    title: str
    buyer: str
    source_url: str
    source_observed_at: str
    jurisdiction: str | None = None
    industry_tags: tuple[str, ...] = ()
    set_aside: str | None = None
    due_at: str | None = None
    estimated_value: float | None = None
    required_certifications: tuple[str, ...] = ()
    required_capabilities: tuple[str, ...] = ()
    required_documents: tuple[str, ...] = ()
    source_verified: bool = False


@dataclass(frozen=True)
class CapabilityOption:
    capability: str
    provider: str
    deployment: str
    price_monthly: float | None
    source_url: str | None = None
    self_hostable: bool = False
    supports_mcp: bool = False
    supports_openapi: bool = False
    permission_scopes: tuple[str, ...] = ()
    evidence_status: str = "catalogued_not_runtime_verified"


class FundingSource(Protocol):
    def search_funding(self, profile: FundingProfile) -> Sequence[FundingOffer]: ...


class SupplierSource(Protocol):
    def search_suppliers(
        self, query: str, jurisdiction: str | None = None
    ) -> Sequence[Supplier]: ...


class ContractSource(Protocol):
    def search_opportunities(
        self, industry: str, jurisdiction: str
    ) -> Sequence[ContractOpportunity]: ...


class CapabilityCatalog(Protocol):
    def options_for(self, capability: str) -> Sequence[CapabilityOption]: ...


class BusinessAutonomyError(ValueError):
    """Invalid or unsafe business autonomy request."""


def _canonical_hash(value: Any) -> str:
    raw = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _safe_nonnegative(value: float | None, field_name: str) -> float | None:
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or value < 0
    ):
        raise BusinessAutonomyError(f"{field_name}_must_be_nonnegative_finite")
    return float(value)


def _require_text(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise BusinessAutonomyError(f"{name}_must_be_nonempty_text")
    return value.strip()


def readiness_audit(profile: FundingProfile) -> dict[str, Any]:
    """Assess packet completeness without storing raw financial documents."""
    _require_text(profile.business_name, "business_name")
    _require_text(profile.jurisdiction, "jurisdiction")
    required = (
        "formation_documents",
        "ein_confirmation",
        "business_bank_statements",
        "profit_and_loss",
        "balance_sheet",
        "cash_flow_projection",
        "ownership_information",
        "business_credit_profile",
    )
    by_name = {item.name: item for item in profile.evidence}
    checks = []
    for name in required:
        item = by_name.get(name)
        status = item.status.value if item else EvidenceStatus.MISSING.value
        checks.append(
            {
                "document": name,
                "status": status,
                "source": item.source if item else None,
            }
        )
    complete = sum(row["status"] == EvidenceStatus.VERIFIED.value for row in checks)
    return {
        "business_name": profile.business_name,
        "jurisdiction": profile.jurisdiction,
        "required_evidence": checks,
        "verified_count": complete,
        "required_count": len(required),
        "readiness_percent": round(100 * complete / len(required)),
        "missing_or_unverified": [
            row["document"]
            for row in checks
            if row["status"] != EvidenceStatus.VERIFIED.value
        ],
        "credit_inquiry_performed": False,
        "bank_account_linked": False,
        "raw_document_storage": "not_performed",
    }


def rank_funding_offers(
    profile: FundingProfile, offers: Iterable[FundingOffer]
) -> list[dict[str, Any]]:
    """Rank only using published, source-backed terms; never predict approval odds."""
    revenue = _safe_nonnegative(profile.annual_revenue, "annual_revenue")
    requested = _safe_nonnegative(profile.requested_amount, "requested_amount")
    ranked = []
    for offer in offers:
        _require_text(offer.offer_id, "offer_id")
        _require_text(offer.provider, "provider")
        _require_text(offer.source_url, "source_url")
        _require_text(offer.source_observed_at, "source_observed_at")
        if not offer.source_verified:
            continue
        for value, field_name in (
            (offer.apr_min, "apr_min"),
            (offer.apr_max, "apr_max"),
            (offer.annual_fee, "annual_fee"),
            (offer.origination_fee_percent, "origination_fee_percent"),
            (offer.introductory_apr_percent, "introductory_apr_percent"),
            (offer.maximum_amount, "maximum_amount"),
            (offer.stated_minimum_revenue, "stated_minimum_revenue"),
        ):
            _safe_nonnegative(value, field_name)
        if (
            offer.apr_min is not None
            and offer.apr_max is not None
            and offer.apr_min > offer.apr_max
        ):
            raise BusinessAutonomyError("apr_min_exceeds_apr_max")
        if offer.introductory_months is not None and (
            type(offer.introductory_months) is not int or offer.introductory_months < 0
        ):
            raise BusinessAutonomyError(
                "introductory_months_must_be_nonnegative_integer"
            )
        if offer.stated_minimum_time_in_business_months is not None and (
            type(offer.stated_minimum_time_in_business_months) is not int
            or offer.stated_minimum_time_in_business_months < 0
        ):
            raise BusinessAutonomyError(
                "minimum_time_in_business_must_be_nonnegative_integer"
            )
        gaps = []
        if offer.stated_minimum_revenue is not None and (
            revenue is None or revenue < offer.stated_minimum_revenue
        ):
            gaps.append("published_minimum_revenue_not_met_or_unknown")
        if offer.stated_minimum_time_in_business_months is not None and (
            profile.time_in_business_months is None
            or profile.time_in_business_months
            < offer.stated_minimum_time_in_business_months
        ):
            gaps.append("published_time_in_business_requirement_not_met_or_unknown")
        if (
            requested is not None
            and offer.maximum_amount is not None
            and requested > offer.maximum_amount
        ):
            gaps.append("requested_amount_exceeds_published_maximum")
        annual_cost = None
        if offer.apr_max is not None and requested is not None:
            annual_cost = round(requested * offer.apr_max / 100, 2)
        ranked.append(
            {
                "offer_id": offer.offer_id,
                "provider": offer.provider,
                "product_type": offer.product_type,
                "source_url": offer.source_url,
                "source_observed_at": offer.source_observed_at,
                "published_apr_range": [offer.apr_min, offer.apr_max],
                "introductory_apr": offer.introductory_apr_percent,
                "introductory_months": offer.introductory_months,
                "annual_fee": offer.annual_fee,
                "origination_fee_percent": offer.origination_fee_percent,
                "credit_pull_type": offer.credit_pull_type,
                "published_maximum": offer.maximum_amount,
                "estimated_simple_annual_interest_at_max_apr": annual_cost,
                "eligibility_gaps": gaps,
                "eligibility_status": (
                    "REVIEW_REQUIRED"
                    if gaps
                    else "PUBLISHED_CRITERIA_NOT_DISQUALIFYING"
                ),
                "approval_probability": None,
                "approval_probability_reason": "Not estimated; lender underwriting and credit data are not available to this matching workflow.",
                "hard_inquiry_performed": False,
                "application_submitted": False,
            }
        )
    ranked.sort(
        key=lambda row: (
            row["eligibility_status"] != "PUBLISHED_CRITERIA_NOT_DISQUALIFYING",
            row["published_apr_range"][1] is None,
            (
                row["published_apr_range"][1]
                if row["published_apr_range"][1] is not None
                else float("inf")
            ),
            row["annual_fee"] if row["annual_fee"] is not None else float("inf"),
            row["provider"].casefold(),
        )
    )
    return ranked


def vet_suppliers(suppliers: Iterable[Supplier]) -> list[dict[str, Any]]:
    results = []
    for item in suppliers:
        _require_text(item.legal_name, "supplier_legal_name")
        _require_text(item.source_url, "supplier_source_url")
        missing = []
        _safe_nonnegative(item.unit_price, "supplier_unit_price")
        if item.minimum_order_quantity is not None and (
            type(item.minimum_order_quantity) is not int
            or item.minimum_order_quantity <= 0
        ):
            raise BusinessAutonomyError(
                "minimum_order_quantity_must_be_positive_integer"
            )
        if item.lead_time_days is not None and (
            type(item.lead_time_days) is not int or item.lead_time_days < 0
        ):
            raise BusinessAutonomyError("lead_time_days_must_be_nonnegative_integer")
        if not item.license_or_registration_evidence:
            missing.append("business_registration_or_license")
        if not item.review_evidence:
            missing.append("independent_reviews_or_references")
        if item.sanctions_screening_status != "clear":
            missing.append("sanctions_screening")
        if item.minimum_order_quantity is None:
            missing.append("minimum_order_quantity")
        if item.unit_price is None or item.currency is None:
            missing.append("unit_price_and_currency")
        results.append(
            {
                **asdict(item),
                "verification_gaps": missing,
                "vetting_status": (
                    "VERIFIED"
                    if item.verified and not missing
                    else "UNVERIFIED_REQUIRES_DUE_DILIGENCE"
                ),
                "purchase_order_created": False,
                "payment_released": False,
            }
        )
    return sorted(
        results,
        key=lambda row: (
            row["vetting_status"] != "VERIFIED",
            row["legal_name"].casefold(),
        ),
    )


def prepare_rfq(
    supplier: Supplier,
    *,
    product_specification: str,
    quantity: int,
    delivery_country: str,
    target_delivery_date: str | None = None,
) -> dict[str, Any]:
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise BusinessAutonomyError("quantity_must_be_positive_integer")
    spec = _require_text(product_specification, "product_specification")
    country = _require_text(delivery_country, "delivery_country")
    return {
        "rfq_id": f"RFQ-{uuid.uuid4().hex[:12].upper()}",
        "supplier_id": supplier.supplier_id,
        "supplier_name": supplier.legal_name,
        "subject": f"Request for quotation: {spec}",
        "body": (
            f"Please quote {quantity} units of {spec} for delivery to {country}. "
            "Please include unit pricing, MOQ, production lead time, shipping, payment terms, "
            "warranty, certifications, country of origin, and quote validity."
        ),
        "target_delivery_date": target_delivery_date,
        "risk_tier": ActionRiskTier.EXTERNAL_SEND.value,
        "status": "DRAFT_PENDING_APPROVAL",
        "sent": False,
    }


def match_contract_opportunities(
    opportunities: Iterable[ContractOpportunity],
    *,
    industry: str,
    jurisdiction: str,
    capabilities: Iterable[str] = (),
    certifications: Iterable[str] = (),
) -> list[dict[str, Any]]:
    industry_key = _require_text(industry, "industry").casefold()
    jurisdiction_key = _require_text(jurisdiction, "jurisdiction").casefold()
    certification_set = {x.casefold() for x in certifications}
    capability_set = {x.casefold() for x in capabilities}
    results = []
    for item in opportunities:
        if not item.source_verified:
            continue
        _safe_nonnegative(item.estimated_value, "contract_estimated_value")
        tags = {x.casefold() for x in item.industry_tags}
        required = {x.casefold() for x in item.required_certifications}
        required_capabilities = {x.casefold() for x in item.required_capabilities}
        matched = sorted(tags & {industry_key})
        missing = sorted(required - certification_set)
        missing_capabilities = sorted(required_capabilities - capability_set)
        jurisdiction_match = (
            not item.jurisdiction or item.jurisdiction.casefold() == jurisdiction_key
        )
        score = (
            (40 if matched else 0)
            + (25 if jurisdiction_match else 0)
            + (20 if not missing else 0)
            + (15 if not missing_capabilities else 0)
        )
        results.append(
            {
                "opportunity_id": item.opportunity_id,
                "title": item.title,
                "buyer": item.buyer,
                "source_url": item.source_url,
                "source_observed_at": item.source_observed_at,
                "due_at": item.due_at,
                "estimated_value": item.estimated_value,
                "match_score": score,
                "matched_industry_tags": matched,
                "missing_certifications": missing,
                "missing_capabilities": missing_capabilities,
                "jurisdiction_match": jurisdiction_match,
                "required_documents": list(item.required_documents),
                "bid_submission": "NOT_SUBMITTED",
                "legal_review_required": True,
            }
        )
    return sorted(
        results, key=lambda row: (-row["match_score"], row["due_at"] or "9999")
    )


DEFAULT_INDUSTRY_BLUEPRINTS: dict[str, tuple[str, ...]] = {
    "ecommerce": (
        "storefront",
        "payments",
        "inventory",
        "supplier_procurement",
        "accounting",
        "crm",
        "analytics",
        "customer_support",
    ),
    "automotive_repair": (
        "booking",
        "work_orders",
        "parts_inventory",
        "supplier_procurement",
        "invoicing",
        "payments",
        "crm",
        "accounting",
    ),
    "construction": (
        "lead_management",
        "estimating",
        "contracts",
        "scheduling",
        "job_costing",
        "procurement",
        "invoicing",
        "compliance",
    ),
    "professional_services": (
        "crm",
        "proposals",
        "contracts",
        "project_management",
        "time_tracking",
        "invoicing",
        "payments",
        "accounting",
    ),
    "logistics": (
        "fleet_management",
        "dispatch",
        "route_optimization",
        "warehouse",
        "procurement",
        "invoicing",
        "compliance",
        "analytics",
    ),
    "healthcare": (
        "scheduling",
        "patient_communications",
        "billing",
        "records_management",
        "compliance",
        "identity_access",
        "analytics",
    ),
    "manufacturing": (
        "production_planning",
        "inventory",
        "procurement",
        "quality_management",
        "maintenance",
        "shipping",
        "accounting",
        "analytics",
    ),
}


def resolve_business_capabilities(
    industry: str, catalog: CapabilityCatalog
) -> dict[str, Any]:
    key = re.sub(
        r"[^a-z0-9]+", "_", _require_text(industry, "industry").casefold()
    ).strip("_")
    required = DEFAULT_INDUSTRY_BLUEPRINTS.get(
        key,
        (
            "crm",
            "accounting",
            "contracts",
            "procurement",
            "scheduling",
            "analytics",
            "customer_support",
        ),
    )
    selected = []
    missing = []
    for capability in required:
        options = list(catalog.options_for(capability))
        for option in options:
            _require_text(option.provider, "capability_provider")
            if option.price_monthly is not None:
                _safe_nonnegative(option.price_monthly, "capability_monthly_price")
        options.sort(
            key=lambda option: (
                not (option.self_hostable or option.price_monthly == 0),
                option.price_monthly is None,
                (
                    option.price_monthly
                    if option.price_monthly is not None
                    else float("inf")
                ),
                option.provider.casefold(),
            )
        )
        if not options:
            missing.append(capability)
            continue
        chosen = options[0]
        selected.append(
            {
                "capability": capability,
                "provider": chosen.provider,
                "deployment": chosen.deployment,
                "price_monthly": chosen.price_monthly,
                "source_url": chosen.source_url,
                "self_hostable": chosen.self_hostable,
                "supports_mcp": chosen.supports_mcp,
                "supports_openapi": chosen.supports_openapi,
                "permission_scopes": list(chosen.permission_scopes),
                "evidence_status": chosen.evidence_status,
                "production_enabled": False,
            }
        )
    return {
        "industry": key,
        "required_capabilities": list(required),
        "selected_options": selected,
        "unavailable_capabilities": missing,
        "selection_policy": "zero_cost_and_self_hosted_first_then_lowest_published_monthly_price",
        "paid_purchase_performed": False,
        "production_credentials_configured": False,
    }


@dataclass(frozen=True)
class BusinessPlanReceipt:
    receipt_id: str
    task_id: str
    module: str
    action: str
    risk_tier: ActionRiskTier
    status: str
    evidence_hash: str
    timestamp: str


def make_preparation_receipt(
    task_id: str,
    module: str,
    action: str,
    risk_tier: ActionRiskTier,
    payload: Mapping[str, Any],
) -> BusinessPlanReceipt:
    """Create an immutable evidence receipt for a preparation result, not a dispatch claim."""
    task = _require_text(task_id, "task_id")
    mod = _require_text(module, "module")
    act = _require_text(action, "action")
    digest = _canonical_hash(
        {"task_id": task, "module": mod, "action": act, "payload": dict(payload)}
    )
    return BusinessPlanReceipt(
        receipt_id=f"prep-{digest[:16]}",
        task_id=task,
        module=mod,
        action=act,
        risk_tier=risk_tier,
        status=(
            "PREPARED"
            if risk_tier in {ActionRiskTier.READ_ONLY, ActionRiskTier.DRAFT_PREP}
            else "PENDING_APPROVAL"
        ),
        evidence_hash=digest,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
