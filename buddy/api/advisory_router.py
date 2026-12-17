"""Authenticated FastAPI routes for Buddy multi-domain advisory preparation."""
from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from buddy.advisory.multi_domain_advisory_engine import (
    BuddyMultiDomainAdvisoryEngine,
)
from buddy.persona.custom_persona_studio import AuthenticatedPrincipal


class AdvisorySessionRequest(BaseModel):
    domain: str = Field(min_length=1, max_length=32)
    objective: str = Field(min_length=4, max_length=2000)
    user_context: str = Field(default="", max_length=4000)
    jurisdiction: str = Field(
        default="Wisconsin, USA",
        min_length=2,
        max_length=200,
    )
    skill_level: str = Field(
        default="intermediate",
        pattern="^(beginner|intermediate|advanced)$",
    )

    model_config = ConfigDict(extra="forbid")


def create_advisory_router(*, principal_dependency: Callable) -> APIRouter:
    """Create advisory routes protected by the host's trusted identity."""
    if not callable(principal_dependency):
        raise ValueError("trusted principal dependency is required")

    router = APIRouter(
        prefix="/api/buddy/advisory",
        tags=["Buddy Multi-Domain Advisory"],
    )
    engine = BuddyMultiDomainAdvisoryEngine()

    def _check(principal: AuthenticatedPrincipal) -> None:
        if not isinstance(principal, AuthenticatedPrincipal):
            raise HTTPException(
                status_code=401,
                detail="Authenticated principal required",
            )

    @router.get("/domains")
    def domains(
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        return {"domains": engine.list_all_domains()}

    @router.get("/domains/{domain}")
    def domain(
        domain: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return engine.get_domain_spec(domain)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/execute")
    def execute(
        request: AdvisorySessionRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return engine.execute_advisory_session(
                domain=request.domain,
                objective=request.objective,
                user_context=request.user_context,
                jurisdiction=request.jurisdiction,
                skill_level=request.skill_level,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return router
