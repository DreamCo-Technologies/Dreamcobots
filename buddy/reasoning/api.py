from __future__ import annotations

"""Optional FastAPI adapter. Execution is disabled unless host auth is injected."""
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
VerifyProductionApproval = Callable[[str, str], bool]


def create_reasoning_router(
    engine: BuddyReasoningEngine | None = None,
    *,
    authorize_execute: AuthorizeRequest | None = None,
    verify_production_approval: VerifyProductionApproval | None = None,
) -> APIRouter:
    """Create a router whose mutating execution endpoint is closed by default.

    The host application must supply its real authenticated authorization policy.
    A request-body boolean is never accepted as proof of human approval. For
    production mutations, the host must also validate an approval reference
    against its trusted approval ledger and bind it to the task.
    """
    runtime = engine or BuddyReasoningEngine()
    router = APIRouter(prefix="/api/v1/reasoning", tags=["reasoning"])

    @router.get("/strategies")
    def strategies(category: str | None = None) -> dict[str, Any]:
        rows = list_strategies_by_category(category)
        return {
            "total": len(rows),
            "strategies": [{**asdict(s), "required_tools": list(s.required_tools)} for s in rows],
            "presets": PIPELINE_PRESETS,
        }

    @router.post("/execute")
    def execute(req: ExecuteRequest, request: Request) -> dict[str, Any]:
        if authorize_execute is None:
            raise HTTPException(status_code=503, detail="Execution is disabled: host authorization is not configured")
        if authorize_execute(request, req) is not True:
            raise HTTPException(status_code=403, detail="Execution is not authorized")
        mutates_production = req.metadata.get("mutates_production") is True
        approved = False
        if mutates_production:
            if verify_production_approval is None or not req.approval_ref:
                raise HTTPException(status_code=403, detail="A trusted production approval is required")
            approved = verify_production_approval(req.task_id, req.approval_ref) is True
            if not approved:
                raise HTTPException(status_code=403, detail="Production approval is invalid or out of scope")
        try:
            ctx = ReasoningContext(
                task_id=req.task_id,
                objective=req.objective,
                domain=req.domain,
                constraints=req.constraints,
                evidence=req.evidence,
                token_budget=req.token_budget,
                require_human_approval_for_writes=True,
                human_approved=approved,
                metadata=req.metadata,
            )
            return runtime.execute(ctx, req.explicit_strategies).to_dict()
        except (ValueError, KeyError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/leaderboard")
    def leaderboard(request: Request) -> dict[str, Any]:
        if authorize_execute is None or authorize_execute(request, ExecuteRequest(
            task_id="telemetry-read", objective="Read reasoning telemetry"
        )) is not True:
            raise HTTPException(status_code=403, detail="Telemetry access is not authorized")
        return {
            "registered_strategies": len(REASONING_STRATEGIES),
            "telemetry": runtime.get_strategy_leaderboard(),
        }

    return router
