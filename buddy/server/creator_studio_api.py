"""Authenticated FastAPI routes for Buddy Creator Studio jobs.

The host must provide real authentication and a configured CreatorPipeline. This
router deliberately accepts no tenant/user identity from request data and does
not expose a customer-triggered synchronous render endpoint.
"""
from __future__ import annotations

import os
from typing import Callable

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.media.nl_script_writer import NaturalLanguageBriefError, NaturalLanguageScriptWriter
from media_studio.services.storyboard_planner import (
    StoryboardBackendUnavailable,
    StoryboardError,
    StoryboardPlanner,
)
from media_studio.services.creator_pipeline import (
    AssetBinding,
    CreatorAuthorizationError,
    CreatorBackendUnavailable,
    CreatorPipeline,
    CreatorPipelineError,
    CreatorProductionRequest,
    CreatorRequestError,
    CreatorStateError,
)


class StoryboardPlanPayload(BaseModel):
    brief: str = Field(min_length=1, max_length=12000)
    duration_seconds: int | None = Field(default=None, ge=1, le=7200)
    production_type: str | None = Field(default=None, max_length=64)
    target_platform: str = Field(default="youtube", min_length=1, max_length=32)
    visual_style: str = Field(default="", max_length=128)
    music_genre: str = Field(default="", max_length=64)
    asset_selection_ids: list[str] = Field(default_factory=list, max_length=32)

    model_config = ConfigDict(extra="forbid")


class CreatorAssetPayload(BaseModel):
    asset_id: str = Field(min_length=1, max_length=256)
    modality: str = Field(min_length=1, max_length=32)
    source_type: str = Field(default="self", min_length=1, max_length=32)

    class Config:
        extra = "forbid"


class CreatorJobPayload(BaseModel):
    production_type: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=160)
    brief: str = Field(min_length=1, max_length=12000)
    model_ids: list[str] = Field(min_length=1, max_length=8)
    assets: list[CreatorAssetPayload] = Field(default_factory=list, max_length=32)
    duration_seconds: int = Field(default=60, ge=1, le=7200)
    aspect_ratio: str = Field(default="16:9", max_length=8)
    commercial_intent: bool = False
    visual_style: str = Field(default="", max_length=128)
    music_genre: str = Field(default="", max_length=64)
    target_platform: str = Field(default="youtube", max_length=32)
    script_text: str = Field(default="", max_length=12000)
    synthetic_disclosure_text: str = Field(default="", max_length=2000)
    attribution_text: str = Field(default="", max_length=2000)

    class Config:
        extra = "forbid"


def _dump(value):
    return value.model_dump() if hasattr(value, "model_dump") else value.dict()


def create_creator_studio_router(
    *,
    principal_dependency: Callable,
    pipeline_dependency: Callable,
    storyboard_planner_dependency: Callable | None = None,
    trusted_asset_ids_resolver: Callable | None = None,
) -> APIRouter:
    """Build routes only when trusted principal and pipeline dependencies exist."""
    router = APIRouter(prefix="/api/buddy/creator", tags=["Buddy Creator Studio"])

    def require_storyboard_planner():
        if storyboard_planner_dependency is None:
            raise HTTPException(
                status_code=503,
                detail="Natural-language storyboard provider is not configured.",
            )
        planner = storyboard_planner_dependency()
        if not isinstance(planner, StoryboardPlanner):
            raise HTTPException(status_code=503, detail="Storyboard planner dependency is invalid.")
        return planner

    @router.post("/plan", status_code=status.HTTP_200_OK)
    def plan_storyboard(
        payload: StoryboardPlanPayload,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        planner: StoryboardPlanner = Depends(require_storyboard_planner),
    ):
        try:
            requested_asset_ids = tuple(payload.asset_selection_ids)
            if len(set(requested_asset_ids)) != len(requested_asset_ids):
                raise HTTPException(status_code=422, detail="asset_selection_ids must be unique.")
            trusted_asset_ids: tuple[str, ...] = ()
            if requested_asset_ids:
                if trusted_asset_ids_resolver is None:
                    raise HTTPException(
                        status_code=503,
                        detail="Trusted voice/avatar asset lookup is not configured.",
                    )
                try:
                    trusted_asset_ids = trusted_asset_ids_resolver(principal, requested_asset_ids)
                except PermissionError as exc:
                    raise HTTPException(status_code=403, detail="Selected voice/avatar assets are not authorized.") from exc
                if (
                    not isinstance(trusted_asset_ids, tuple)
                    or len(trusted_asset_ids) != len(requested_asset_ids)
                    or any(not isinstance(item, str) or not item.strip() for item in trusted_asset_ids)
                    or set(trusted_asset_ids) != set(requested_asset_ids)
                ):
                    raise HTTPException(status_code=403, detail="Selected voice/avatar assets could not be verified.")
            plan = NaturalLanguageScriptWriter(planner).plan(
                payload.brief,
                duration_seconds=payload.duration_seconds,
                production_type=payload.production_type,
                target_platform=payload.target_platform,
                visual_style=payload.visual_style,
                music_genre=payload.music_genre,
                trusted_asset_ids=trusted_asset_ids,
                provider_context={
                    "tenant_id": principal.tenant_id,
                    "authenticated_owner_id": principal.user_id,
                },
            )
            return {"plan": plan.to_dict()}
        except NaturalLanguageBriefError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except StoryboardBackendUnavailable as exc:
            raise HTTPException(
                status_code=503,
                detail="The approved storyboard model provider is unavailable.",
            ) from exc
        except StoryboardError as exc:
            raise HTTPException(status_code=502, detail="The storyboard provider returned an invalid plan.") from exc

    @router.post("/jobs", status_code=status.HTTP_202_ACCEPTED)
    def submit_job(
        payload: CreatorJobPayload,
        idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=128),
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        pipeline: CreatorPipeline = Depends(pipeline_dependency),
    ):
        if payload.commercial_intent and os.environ.get("COMMERCIAL_LICENSING_ENABLED", "false").strip().lower() != "true":
            raise HTTPException(status_code=503, detail="Commercial creator jobs are disabled pending legal/security release gates.")
        try:
            request = CreatorProductionRequest(
                production_type=payload.production_type,
                title=payload.title,
                brief=payload.brief,
                model_ids=tuple(payload.model_ids),
                assets=tuple(AssetBinding(**_dump(asset)) for asset in payload.assets),
                duration_seconds=payload.duration_seconds,
                aspect_ratio=payload.aspect_ratio,
                commercial_intent=payload.commercial_intent,
                visual_style=payload.visual_style,
                music_genre=payload.music_genre,
                target_platform=payload.target_platform,
                script_text=payload.script_text,
                synthetic_disclosure_text=payload.synthetic_disclosure_text,
                attribution_text=payload.attribution_text,
            )
            job = pipeline.submit(
                tenant_id=principal.tenant_id,
                authenticated_owner_id=principal.user_id,
                idempotency_key=idempotency_key,
                request=request,
            )
            return {"job": job}
        except CreatorAuthorizationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except CreatorBackendUnavailable as exc:
            raise HTTPException(status_code=503, detail="Creator production dependencies are not configured.") from exc
        except CreatorStateError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except CreatorRequestError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except CreatorPipelineError as exc:
            raise HTTPException(status_code=503, detail="Creator production is unavailable.") from exc

    @router.get("/jobs/{job_id}")
    def get_job(
        job_id: str,
        principal: AuthenticatedPrincipal = Depends(principal_dependency),
        pipeline: CreatorPipeline = Depends(pipeline_dependency),
    ):
        try:
            return {
                "job": pipeline.get_job(
                    tenant_id=principal.tenant_id,
                    authenticated_owner_id=principal.user_id,
                    job_id=job_id,
                )
            }
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Creator job not found.") from exc
        except CreatorPipelineError as exc:
            raise HTTPException(status_code=503, detail="Creator job service is unavailable.") from exc

    return router
