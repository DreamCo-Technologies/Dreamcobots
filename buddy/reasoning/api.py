from __future__ import annotations

"""Optional FastAPI adapter. Execution is closed unless host policy is injected."""
from dataclasses import asdict
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .engine import BuddyReasoningEngine, ReasoningContext
from .registry import PIPELINE_PRESETS, REASONING_STRATEGIES, list_strategies_by_category


class ExecuteRequest(BaseModel):
    task_id: str = Field(min_length=1, max_length=200)
    objective: str = Field(min_length=1, max_length=12000)
    domain: str = "general"
    constraints: list[str] = Field(default_factory=list, max_length=100)
    evidence: dict[str, Any] = Field(default_factory=dict)
    token_budget: int = Field(default=16000, ge=1, le=500000)
    approval_ref: str | None = Field(default=None, min_length=1, max_length=256)
    explicit_strategies: list[str] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


AuthorizeRequest = Callable[[Request, ExecuteRequest], bool]
ClassifyProductionMutation = Callable[[Request, ExecuteRequest], bool]
VerifyProductionApproval = Callable[[str, str], bool]


def create_reasoning_router(
    engine: BuddyReasoningEngine | None = None,
    *,
    authorize_execute: AuthorizeRequest | None = None,
    classify_production_mutation: ClassifyProductionMutation | None = None,
    verify_production_approval: VerifyProductionApproval | None = None,
) -> APIRouter:
    """Create a router requiring host authorization and trusted task classification.

    Production mutation classification must come from host policy, never request metadata.
    Approval references must be checked against a trusted ledger and bound to task_id.
    """
    runtime = engine or BuddyReasoningEngine()
    router = APIRouter(prefix="/api/v1/reasoning", tags=["reasoning"])

    @router.get("/strategies")
    def strategies(category: str | None = None) -> dict[str, Any]:
        rows = list_strategies_by_category(category)
        return {
            "total": len(rows),
            "strategies": [{**asdict(spec), "required_tools": list(spec.required_tools)} for spec in rows],
            "presets": PIPELINE_PRESETS,
        }

    @router.post("/execute")
    def execute(req: ExecuteRequest, request: Request) -> dict[str, Any]:
        if authorize_execute is None or classify_production_mutation is None:
            raise HTTPException(
                status_code=503,
                detail="Execution is disabled: host authorization and production-task classification are required",
            )
        if authorize_execute(request, req) is not True:
            raise HTTPException(status_code=403, detail="Execution is not authorized")

        try:
            mutates_production = classify_production_mutation(request, req)
        except Exception:
            raise HTTPException(status_code=503, detail="Host production-task classification is unavailable") from None
        if type(mutates_production) is not bool:
            raise HTTPException(status_code=503, detail="Host production-task classification returned an invalid result")

        approved = False
        if mutates_production:
            if verify_production_approval is None or not req.approval_ref:
                raise HTTPException(status_code=403, detail="A trusted production approval is required")
            try:
                approved = verify_production_approval(req.task_id, req.approval_ref) is True
            except Exception:
                raise HTTPException(status_code=503, detail="Trusted production approval verification is unavailable") from None
            if not approved:
                raise HTTPException(status_code=403, detail="Production approval is invalid or out of scope")

        # Do not pass caller-controlled mutation flags into the runtime.
        trusted_metadata = dict(req.metadata)
        trusted_metadata.pop("mutates_production", None)
        trusted_metadata["mutates_production"] = mutates_production
        try:
            context = ReasoningContext(
                task_id=req.task_id,
                objective=req.objective,
                domain=req.domain,
                constraints=req.constraints,
                evidence=req.evidence,
                token_budget=req.token_budget,
                require_human_approval_for_writes=True,
                human_approved=approved,
                metadata=trusted_metadata,
            )
            return runtime.execute(context, req.explicit_strategies).to_dict()
        except (ValueError, KeyError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/leaderboard")
    def leaderboard(request: Request) -> dict[str, Any]:
        if authorize_execute is None:
            raise HTTPException(status_code=503, detail="Telemetry authorization is not configured")
        read_request = ExecuteRequest(task_id="telemetry-read", objective="Read reasoning telemetry")
        if authorize_execute(request, read_request) is not True:
            raise HTTPException(status_code=403, detail="Telemetry access is not authorized")
        return {
            "registered_strategies": len(REASONING_STRATEGIES),
            "telemetry": runtime.get_strategy_leaderboard(),
        }

    return router
