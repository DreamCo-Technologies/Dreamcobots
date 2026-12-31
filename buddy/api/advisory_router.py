"""Authenticated FastAPI routes for Buddy multi-domain advisory preparation."""

from __future__ import annotations

from collections.abc import Callable
from io import BytesIO
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from buddy.advisory.case_research import CaseRecord
from buddy.advisory.document_builder import BuddyDocumentBuilder, render_docx_bytes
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


class CaseRecordRequest(BaseModel):
    citation: str = Field(min_length=1, max_length=300)
    jurisdiction: str = Field(min_length=1, max_length=200)
    court: str = Field(min_length=1, max_length=200)
    decision_date: str = Field(min_length=10, max_length=10)
    procedural_posture: str = Field(min_length=1, max_length=500)
    source_url: str = Field(min_length=1, max_length=1000)
    excerpt: str = Field(min_length=1, max_length=20000)

    model_config = ConfigDict(extra="forbid", strict=True)


class CaseSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    records: list[CaseRecordRequest] = Field(max_length=50)
    jurisdiction: str | None = Field(default=None, min_length=1, max_length=200)
    limit: int = Field(default=10, ge=1, le=50)

    model_config = ConfigDict(extra="forbid", strict=True)


class DocumentBuildRequest(BaseModel):
    document_type: str = Field(min_length=1, max_length=32)
    facts: dict[str, Any]
    jurisdiction: str | None = Field(default=None, min_length=2, max_length=200)

    model_config = ConfigDict(extra="forbid")


def create_advisory_router(*, principal_dependency: Callable) -> APIRouter:
    """Create advisory routes protected by the host's trusted identity."""
    if not callable(principal_dependency):
        # ValueError is the documented contract; routes map it to 422.
        raise ValueError("trusted principal dependency is required")  # noqa: TRY004

    router = APIRouter(
        prefix="/api/buddy/advisory",
        tags=["Buddy Multi-Domain Advisory"],
    )
    engine = BuddyMultiDomainAdvisoryEngine()
    document_builder = BuddyDocumentBuilder()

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

    @router.post("/legal/cases/search")
    def search_legal_cases(
        request: CaseSearchRequest,
        response: Response,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        response.headers["Cache-Control"] = "private, no-store"
        try:
            return engine.research_cases(
                request.query,
                [CaseRecord(**record.model_dump()) for record in request.records],
                jurisdiction=request.jurisdiction,
                limit=request.limit,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=422,
                detail="Invalid case research input",
                headers={"Cache-Control": "private, no-store"},
            ) from exc

    @router.post("/documents/build")
    def build_document(
        request: DocumentBuildRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            return document_builder.build(
                request.document_type,
                request.facts,
                request.jurisdiction,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/documents/docx")
    def build_docx(
        request: DocumentBuildRequest,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
    ):
        _check(principal)
        try:
            result = document_builder.build(
                request.document_type,
                request.facts,
                request.jurisdiction,
            )
            if result["status"] != "draft_ready_for_human_review":
                raise HTTPException(
                    status_code=422,
                    detail={
                        "status": result["status"],
                        "missing_fields": result["missing_fields"],
                    },
                )
            document_bytes = render_docx_bytes(result["markdown"])
            filename = (
                f"buddy-{request.document_type.lower()}-{result['document_id']}.docx"
            )
            return StreamingResponse(
                BytesIO(document_bytes),
                media_type=(
                    "application/vnd.openxmlformats-officedocument."
                    "wordprocessingml.document"
                ),
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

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
