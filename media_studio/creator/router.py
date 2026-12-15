"""Authenticated render-and-publish routes with rights and provenance gates.

The host must mount this router from an application that supplies its real
authenticated principal and canonical services. It intentionally has no
standalone authentication fallback.
"""
from __future__ import annotations

import os
import uuid
from typing import Callable, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from media_studio.creator.feed_and_studio import CreatorStudio
from media_studio.creator.provenance import MediaProvenanceReceiptEmitter
from media_studio.rights.consent_ledger import LicenseTier, MutualConsentVault


class AuthenticatedCreatorPrincipal(Protocol):
    user_id: str
    tenant_id: str


class MediaRendererProtocol(Protocol):
    def render_media(self, media_type: Literal["movie", "music"],
                     prompt: str, asset_ids: list[str]) -> dict: ...


class AssetUse(BaseModel):
    asset_id: str = Field(min_length=1, max_length=128)
    required_tier: LicenseTier
    asset_sha256: str = Field(pattern="^[0-9a-fA-F]{64}$")

    model_config = ConfigDict(extra="forbid")


class RenderAndPublishRequest(BaseModel):
    media_type: Literal["movie", "music"]
    title: str = Field(min_length=1, max_length=160)
    prompt: str = Field(min_length=1, max_length=12000)
    asset_uses: list[AssetUse] = Field(default_factory=list, max_length=32)
    purpose: str = Field(min_length=1, max_length=64)
    channel: str = Field(min_length=1, max_length=64)
    territory: str = Field(min_length=1, max_length=64)
    monetize_on_feed: bool = False

    model_config = ConfigDict(extra="forbid")


def build_creator_studio_router(
    *,
    principal_dependency: Callable,
    consent_vault_dependency: Callable,
    renderer_dependency: Callable,
    creator_studio_dependency: Callable,
    provenance_emitter_dependency: Callable,
) -> APIRouter:
    if any(dep is None for dep in (
        principal_dependency, consent_vault_dependency, renderer_dependency,
        creator_studio_dependency, provenance_emitter_dependency,
    )):
        raise RuntimeError("FAIL-CLOSED: authenticated principal and all creator services must be injected.")

    router = APIRouter(prefix="/api/buddy/creator-studio", tags=["Buddy Creator Studio"])

    @router.post("/render-and-publish")
    def render_and_publish(
        request: RenderAndPublishRequest,
        principal: AuthenticatedCreatorPrincipal = Depends(principal_dependency),
        consent_vault: MutualConsentVault = Depends(consent_vault_dependency),
        renderer: MediaRendererProtocol = Depends(renderer_dependency),
        studio: CreatorStudio = Depends(creator_studio_dependency),
        receipt_emitter: MediaProvenanceReceiptEmitter = Depends(provenance_emitter_dependency),
    ):
        if os.environ.get("PUBLIC_CREATOR_ONBOARDING", "false").strip().lower() != "true":
            raise HTTPException(status_code=503, detail="Public Creator Studio is disabled pending release gates.")
        if request.monetize_on_feed and os.environ.get("COMMERCIAL_LICENSING_ENABLED", "false").strip().lower() != "true":
            raise HTTPException(status_code=503, detail="Commercial creator publishing is disabled pending release gates.")
        clearances = []
        asset_uses = [item.model_dump() if hasattr(item, "model_dump") else item.dict()
                      for item in request.asset_uses]
        try:
            for item in asset_uses:
                clearances.append(consent_vault.assert_generation_authorized(
                    requester_buddy_uid=principal.user_id,
                    asset_id=item["asset_id"],
                    required_tier=item["required_tier"],
                    purpose=request.purpose,
                    channel=request.channel,
                    territory=request.territory,
                    asset_sha256=item["asset_sha256"],
                ))
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

        try:
            render_output = renderer.render_media(
                request.media_type, request.prompt,
                [item["asset_id"] for item in asset_uses],
            )
            receipt = receipt_emitter.emit(
                creator_buddy_uid=principal.user_id,
                media_type=request.media_type,
                title=request.title,
                render_output=render_output,
                clearances=clearances,
                receipt_id="prov_" + uuid.uuid4().hex,
            )
            media_uri = render_output.get("media_uri") or render_output.get("output_path")
            post = studio.publish_post(
                post_id="post_" + uuid.uuid4().hex,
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
            )
            return {"post": post, "provenance_receipt": receipt,
                    "published_to_feed": True, "monetized": request.monetize_on_feed}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Creator render/publish unavailable: {type(exc).__name__}") from exc

    return router


def mount_creator_studio_router(app, **dependencies) -> APIRouter:
    """Mount only into a host that injects real authentication and canonical services."""
    router = build_creator_studio_router(**dependencies)
    app.include_router(router)
    return router
