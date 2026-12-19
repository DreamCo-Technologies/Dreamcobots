from __future__ import annotations

"""Optional FastAPI adapter for the reasoning engine."""
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException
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
    require_human_approval_for_writes: bool = True
    human_approved: bool = False
    explicit_strategies: list[str] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

def create_reasoning_router(engine: BuddyReasoningEngine | None = None) -> APIRouter:
    runtime = engine or BuddyReasoningEngine()
    router = APIRouter(prefix="/api/v1/reasoning", tags=["reasoning"])

    @router.get("/strategies")
    def strategies(category: str | None = None) -> dict[str, Any]:
        rows = list_strategies_by_category(category)
        return {"total": len(rows), "strategies": [{**asdict(s), "required_tools": list(s.required_tools)} for s in rows], "presets": PIPELINE_PRESETS}

    @router.post("/execute")
    def execute(req: ExecuteRequest) -> dict[str, Any]:
        try:
            ctx = ReasoningContext(task_id=req.task_id, objective=req.objective, domain=req.domain,
                constraints=req.constraints, evidence=req.evidence, token_budget=req.token_budget,
                require_human_approval_for_writes=req.require_human_approval_for_writes,
                human_approved=req.human_approved, metadata=req.metadata)
            return runtime.execute(ctx, req.explicit_strategies).to_dict()
        except (ValueError, KeyError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/leaderboard")
    def leaderboard() -> dict[str, Any]:
        return {"registered_strategies": len(REASONING_STRATEGIES), "telemetry": runtime.get_strategy_leaderboard()}
    return router
