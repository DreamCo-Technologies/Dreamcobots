"""Authenticated render-and-publish routes over canonical consent, feed, and evidence services.

The host must mount this router from an application that supplies its real
authenticated principal, tenant, moderation, renderer, and canonical stores.
No client-supplied actor or tenant identity is accepted.
"""
from __future__ import annotations

import os
import uuid
from typing import Callable, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from media_studio.creator.feed_and_studio import CreatorStudio
from media_studio.creator.provenance import MediaProvenanceReceiptEmitter
from media_studio.rights.consent_ledger import ConsentPolicyRightsAdapter


class AuthenticatedCreatorPrincipal(Protocol):
    user_id: str
    tenant_id: str


class MediaRendererProtocol(Protocol):
    def render_media(self, media_type: Literal["movie", "music"], prompt: str,
                     asset_ids: list[str], job_id: str) -> dict: ...


class ModerationServiceProtocol(Protocol):
    def review_output(self, *, render_output: dict, title: str, prompt: str,
                      attribution_text: str, synthetic_disclosure_text: str,
                      principal: AuthenticatedCreatorPrincipal) -> dict: ...


class AssetUse(BaseModel):
    asset_id: str = Field(min_length=1, max_length=128)
    asset_name: str = Field(min_length=1, max_length=128)
    required_tier: Literal[
        "synthetic_original", "peer_shared", "creator_monetized",
        "commercial_broadcast", "theatrical_film",
    ]
    asset_sha256: str = Field(pattern="^[0-9a-fA-F]{64}$")
    required_transformations: list[str] = Field(default_factory=list, max_length=32)
    sublicense: bool = False

    model_config = ConfigDict(extra="forbid")


class RenderAndPublishRequest(BaseModel):
    media_type: Literal["movie", "music"]
    title: str = Field(min_length=1, max_length=160)
    prompt: str = Field(min_length=1, max_length=12000)
    asset_uses: list[AssetUse] = Field(default_factory=list, max_length=32)
    purpose: str = Field(min_length=1, max_length=64)
    channel: str = Field(min_length=1, max_length=64)
    territory: str = Field(min_length=1, max_length=64)
    attribution_text: str = Field(default="", max_length=2000)
    synthetic_disclosure_text: str = Field(default="", max_length=2000)
    monetize_on_feed: bool = False

    model_config = ConfigDict(extra="forbid")


def build_creator_studio_router(
    *,
    principal_dependency: Callable,
    consent_vault_dependency: Callable,
    renderer_dependency: Callable,
    creator_studio_dependency: Callable,
    provenance_emitter_dependency: Callable,
    moderation_dependency: Callable,
    commit_sha_dependency: Callable,
) -> APIRouter:
    if any(dep is None for dep in (
        principal_dependency, consent_vault_dependency, renderer_dependency,
        creator_studio_dependency, provenance_emitter_dependency,
        moderation_dependency, commit_sha_dependency,
    )):
        raise RuntimeError("FAIL-CLOSED: authenticated principal, tenant, rights, renderer, moderation, feed, and evidence services must be injected.")

    router = APIRouter(prefix="/api/buddy/creator-studio", tags=["Buddy Creator Studio"])

    @router.post("/render-and-publish")
    def render_and_publish(
        request: RenderAndPublishRequest,
        principal: AuthenticatedCreatorPrincipal = Depends(principal_dependency),
        consent_vault: ConsentPolicyRightsAdapter = Depends(consent_vault_dependency),
        renderer: MediaRendererProtocol = Depends(renderer_dependency),
        studio: CreatorStudio = Depends(creator_studio_dependency),
        receipt_emitter: MediaProvenanceReceiptEmitter = Depends(provenance_emitter_dependency),
        moderation: ModerationServiceProtocol = Depends(moderation_dependency),
        commit_sha: str = Depends(commit_sha_dependency),
    ):
        if not principal.user_id or not principal.tenant_id:
            raise HTTPException(status_code=401, detail="Authenticated Buddy user and tenant context are required.")
        if os.environ.get("PUBLIC_CREATOR_ONBOARDING", "false").strip().lower() != "true":
            raise HTTPException(status_code=503, detail="Public Creator Studio is disabled pending release gates.")
        if request.monetize_on_feed and os.environ.get("COMMERCIAL_LICENSING_ENABLED", "false").strip().lower() != "true":
            raise HTTPException(status_code=503, detail="Commercial creator publishing is disabled pending release gates.")
        asset_uses = [item.model_dump() if hasattr(item, "model_dump") else item.dict()
                      for item in request.asset_uses]
        clearances = []
        try:
            for item in asset_uses:
                clearances.append(consent_vault.assert_generation_authorized(
                    tenant_id=principal.tenant_id,
                    requester_buddy_uid=principal.user_id,
                    asset_id=item["asset_id"],
                    asset_name=item["asset_name"],
                    required_tier=item["required_tier"],
                    purpose=request.purpose,
                    channel=request.channel,
                    territory=request.territory,
                    asset_sha256=item["asset_sha256"],
                    required_transformations=item["required_transformations"],
                    synthetic_disclosure_provided=bool(request.synthetic_disclosure_text),
                    attribution_included=bool(request.attribution_text),
                    sublicense=item["sublicense"],
                    operation="generate",
                ))
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

        job_id = "job_" + uuid.uuid4().hex
        try:
            render_output = renderer.render_media(
                request.media_type, request.prompt,
                [item["asset_id"] for item in asset_uses], job_id,
            )
            moderation_result = moderation.review_output(
                render_output=render_output, title=request.title, prompt=request.prompt,
                attribution_text=request.attribution_text,
                synthetic_disclosure_text=request.synthetic_disclosure_text,
                principal=principal,
            )
            if not isinstance(moderation_result, dict) or moderation_result.get("approved") is not True:
                raise PermissionError("BLOCKED: media moderation did not approve this output.")
            if moderation_result.get("disclosure_verified") is not True:
                raise PermissionError("BLOCKED: synthetic-media disclosure was not independently verified.")
            moderation_receipt_id = moderation_result.get("receipt_id")
            if not moderation_receipt_id:
                raise RuntimeError("Moderation service did not return a durable receipt ID.")
            rights_decision_ids = [item["rights_decision_id"] for item in clearances]
            receipt = receipt_emitter.emit(
                tenant_id=principal.tenant_id,
                creator_buddy_uid=principal.user_id,
                media_type=request.media_type,
                title=request.title,
                render_output=render_output,
                clearances=clearances,
                receipt_id="prov_" + uuid.uuid4().hex,
                commit_sha=commit_sha,
                job_id=job_id,
                renderer_id=render_output["renderer_id"],
                model_id=render_output["model_id"],
                runtime_metrics=render_output["runtime_metrics"],
                rights_decision_ids=rights_decision_ids,
                moderation_receipt_id=moderation_receipt_id,
            )
            media_uri = render_output.get("media_uri")
            if not media_uri:
                raise ValueError("Renderer must return a durable media URI.")
            post = studio.publish_post(
                post_id="post_" + uuid.uuid4().hex,
                tenant_id=principal.tenant_id,
                creator_buddy_uid=principal.user_id,
                media_type=request.media_type,
                media_uri=media_uri,
                media_sha256=receipt["output_sha256"],
                caption=request.title,
                asset_uses=asset_uses,
                purpose=request.purpose,
                channel=request.channel,
                territory=request.territory,
                monetization_enabled=request.monetize_on_feed,
                attribution_text=request.attribution_text,
                synthetic_disclosure_text=request.synthetic_disclosure_text,
            )
            return {"post": post, "provenance_receipt": receipt,
                    "published_to_feed": True, "monetized": request.monetize_on_feed}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (ValueError, FileNotFoundError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Creator render/publish unavailable: {type(exc).__name__}") from exc

    return router


def mount_creator_studio_router(app, **dependencies) -> APIRouter:
    """Mount only into a host that injects real authentication and canonical services."""
    router = build_creator_studio_router(**dependencies)
    app.include_router(router)
    return router
