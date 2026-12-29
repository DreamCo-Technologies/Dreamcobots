"""Authenticated FastAPI routes for Buddy capital and resource discovery.

The host injects its trusted AuthenticatedPrincipal dependency; no identity is
accepted from request payloads and no anonymous singleton router is exported.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from buddy.finance.capital_funding_engine import BuddyCapitalFundingEngine
from buddy.finance.proposal_generator import BuddyProposalGenerator
from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.resources.human_resource_navigator import discover_resources
from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub


class FundingMatchRequest(BaseModel):
    target_amount_usd: float = Field(gt=0, le=1_000_000_000)
    credit_score: int | None = Field(default=None, ge=300, le=850)
    monthly_revenue_usd: float | None = Field(
        default=None,
        ge=0,
        le=1_000_000_000,
    )
    has_collateral: bool | None = None
    willing_to_give_equity: bool | None = None
    urgency_days: int = Field(default=30, ge=1, le=3650)
    repayment_capacity: bool | None = None
    applicant_type: str | None = Field(default=None, max_length=100)
    uses_of_funds: list[str] = Field(default_factory=list, max_length=30)
    consented_fields: set[str] = Field(default_factory=set, max_length=20)

    model_config = ConfigDict(extra="forbid")


class LoanCostRequest(BaseModel):
    principal_usd: float = Field(gt=0, le=1_000_000_000)
    annual_apr_pct: float = Field(ge=0, le=200)
    term_months: int = Field(ge=1, le=600)
    origination_fee_pct: float = Field(default=0, ge=0, le=25)

    model_config = ConfigDict(extra="forbid")


class FactorCostRequest(BaseModel):
    advance_usd: float = Field(gt=0, le=1_000_000_000)
    factor_rate: float = Field(ge=1, le=10)
    expected_term_days: int = Field(ge=1, le=1825)
    upfront_fee_pct: float = Field(default=0, ge=0, le=25)

    model_config = ConfigDict(extra="forbid")


class EquityCostRequest(BaseModel):
    pre_money_valuation_usd: float = Field(gt=0, le=1_000_000_000_000)
    investment_usd: float = Field(gt=0, le=1_000_000_000_000)
    founder_ownership_pct: float = Field(default=100, gt=0, le=100)

    model_config = ConfigDict(extra="forbid")


class ProposalDraftRequest(BaseModel):
    proposal_type: str = Field(min_length=1, max_length=32)
    facts: dict[str, Any]

    model_config = ConfigDict(extra="forbid")


class ResourceSearchRequest(BaseModel):
    need: str = Field(min_length=2, max_length=500)
    country_code: str = Field(
        default="US", min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"
    )
    state_code: str | None = Field(
        default=None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"
    )
    jurisdiction_id: str | None = Field(default=None, min_length=3, max_length=128)
    jurisdiction_label: str | None = Field(default=None, min_length=2, max_length=200)
    limit: int = Field(default=30, ge=1, le=100)

    model_config = ConfigDict(extra="forbid")


class FundingDiscoveryRequest(BaseModel):
    city: str = Field(min_length=2, max_length=120)
    state: str = Field(default="", max_length=120)
    country_code: str = Field(
        default="US", min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"
    )
    state_code: str | None = Field(
        default=None, min_length=2, max_length=2, pattern="^[A-Za-z]{2}$"
    )
    jurisdiction_id: str | None = Field(default=None, min_length=3, max_length=128)
    jurisdiction_label: str | None = Field(default=None, min_length=2, max_length=200)

    model_config = ConfigDict(extra="forbid")


def create_funding_router(
    *,
    principal_dependency: Callable,
    global_hub_dependency: Callable | None = None,
) -> APIRouter:
    """Create funding routes protected by the host's trusted principal dependency."""
    if not callable(principal_dependency):
        # ValueError is the documented contract; routes map it to 422.
        raise ValueError("trusted principal dependency is required")  # noqa: TRY004
    if global_hub_dependency is not None and not callable(global_hub_dependency):
        raise ValueError("global hub dependency must be callable when supplied")

    router = APIRouter(
        prefix="/api/buddy/funding",
        tags=["Buddy Capital and Human Resources"],
    )
    engine = BuddyCapitalFundingEngine()
    proposal_generator = BuddyProposalGenerator()

    def _check(principal: AuthenticatedPrincipal) -> None:
        if not isinstance(principal, AuthenticatedPrincipal):
            raise HTTPException(
                status_code=401,
                detail="Authenticated principal required",
            )

    @router.get("/catalog")
    def catalog(
        category: str = "all",
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        return {
            "category": category,
            "instruments": engine.list_all_instruments(category),
            "risk_guardrails": engine.list_risk_guardrails(),
        }

    @router.post("/match")
    def match(
        request: FundingMatchRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return engine.match_funding_options(
                target_amount_usd=request.target_amount_usd,
                credit_score=request.credit_score,
                monthly_revenue_usd=request.monthly_revenue_usd,
                has_collateral=request.has_collateral,
                willing_to_give_equity=request.willing_to_give_equity,
                urgency_days=request.urgency_days,
                repayment_capacity=request.repayment_capacity,
                applicant_type=request.applicant_type,
                uses_of_funds=request.uses_of_funds,
                consented_fields=request.consented_fields,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/calculate-cost")
    def cost(
        request: LoanCostRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return engine.calculate_loan_and_credit_cost(
                request.principal_usd,
                request.annual_apr_pct,
                request.term_months,
                request.origination_fee_pct,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/calculate-factor-cost")
    def factor_cost(
        request: FactorCostRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return engine.calculate_factor_cost(
                request.advance_usd,
                request.factor_rate,
                request.expected_term_days,
                request.upfront_fee_pct,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/calculate-equity-dilution")
    def equity(
        request: EquityCostRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return engine.calculate_equity_dilution(
                request.pre_money_valuation_usd,
                request.investment_usd,
                request.founder_ownership_pct,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/proposals/draft")
    def draft_proposal(
        request: ProposalDraftRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return proposal_generator.generate(
                request.proposal_type,
                request.facts,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/resources/search")
    def resources(
        request: ResourceSearchRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return discover_resources(
                need=request.need,
                country_code=request.country_code,
                state_code=request.state_code,
                jurisdiction_id=request.jurisdiction_id,
                jurisdiction_label=request.jurisdiction_label,
                limit=request.limit,
            )
        except (TypeError, ValueError, OSError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    if global_hub_dependency is not None:

        @router.post("/resources/funding-discovery")
        def funding_discovery(
            request: FundingDiscoveryRequest,
            principal: AuthenticatedPrincipal = Depends(principal_dependency),
            hub: BuddyGlobalIntelligenceHub = Depends(global_hub_dependency),
        ):
            _check(principal)
            if not isinstance(hub, BuddyGlobalIntelligenceHub):
                raise HTTPException(
                    status_code=503,
                    detail="Configured global funding discovery service unavailable",
                )
            try:
                local_resources = discover_resources(
                    need="small business funding",
                    country_code=request.country_code,
                    state_code=request.state_code,
                    jurisdiction_id=request.jurisdiction_id,
                    jurisdiction_label=request.jurisdiction_label,
                )
                global_directories = hub.find_funding_resources(
                    city=request.city,
                    state=request.state,
                    country_code=request.country_code,
                )
                return {
                    "location": {
                        "city": request.city,
                        "state": request.state,
                        "country_code": request.country_code.upper(),
                        "jurisdiction_id": request.jurisdiction_id,
                    },
                    "local_official_resource_discovery": local_resources,
                    "global_funding_directories": global_directories,
                    "eligibility_determined": False,
                    "funding_verified": False,
                    "application_submitted": False,
                    "note": (
                        "These are official directory entry points or curated "
                        "discovery leads, not current offers or eligibility decisions."
                    ),
                }
            except (TypeError, ValueError, OSError) as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

    return router
