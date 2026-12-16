"""Creator feed persistence primitive backed by injected canonical services."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable


@dataclass(frozen=True)
class CreatorPost:
    post_id: str
    tenant_id: str
    creator_buddy_uid: str
    media_type: str
    media_uri: str
    media_sha256: str
    caption: str
    attribution_text: str
    synthetic_disclosure_text: str
    created_at: str


class CreatorStudio:
    """Rights-gated post writer; moderation and durable feed store are injected by the host."""

    def __init__(self, authorize_asset: Callable[..., dict], persist_post: Callable[[CreatorPost], None]):
        if authorize_asset is None or persist_post is None:
            raise RuntimeError("FAIL-CLOSED: rights authorization and durable feed persistence are required.")
        self.authorize_asset = authorize_asset
        self.persist_post = persist_post

    def publish_post(
        self,
        *,
        post_id: str,
        tenant_id: str,
        creator_buddy_uid: str,
        media_type: str,
        media_uri: str,
        media_sha256: str,
        caption: str,
        asset_uses: list[dict],
        purpose: str,
        channel: str,
        territory: str,
        monetization_enabled: bool = False,
        attribution_text: str = "",
        synthetic_disclosure_text: str = "",
    ) -> CreatorPost:
        if os.environ.get("PUBLIC_CREATOR_ONBOARDING", "false").strip().lower() != "true":
            raise PermissionError("BLOCKED: PUBLIC_CREATOR_ONBOARDING is false.")
        if monetization_enabled and os.environ.get("COMMERCIAL_LICENSING_ENABLED", "false").strip().lower() != "true":
            raise PermissionError("BLOCKED: COMMERCIAL_LICENSING_ENABLED is false.")
        if not all((post_id, tenant_id, creator_buddy_uid, media_type, media_uri, media_sha256)):
            raise ValueError("Tenant, post identity, creator, and rendered media provenance are required.")
        if len(media_sha256) != 64:
            raise ValueError("media_sha256 must be a SHA-256 hex digest.")
        for use in asset_uses:
            decision = self.authorize_asset(
                tenant_id=tenant_id,
                requester_buddy_uid=creator_buddy_uid,
                asset_id=use["asset_id"],
                required_tier=use["required_tier"],
                purpose=purpose,
                operation="publish",
                channel=channel,
                territory=territory,
                asset_sha256=use["asset_sha256"],
                asset_name=use["asset_name"],
                required_transformations=use.get("required_transformations", ()),
                synthetic_disclosure_provided=bool(synthetic_disclosure_text),
                attribution_included=bool(attribution_text),
                sublicense=bool(use.get("sublicense", False)),
            )
            if not decision.get("authorized") or not decision.get("rights_decision_id"):
                raise PermissionError("BLOCKED: a canonical signed rights decision is required for every asset.")
            if decision.get("attribution_required") and not attribution_text:
                raise PermissionError("BLOCKED: required rights-owner attribution is missing.")
            if decision.get("synthetic_disclosure_required") and not synthetic_disclosure_text:
                raise PermissionError("BLOCKED: required synthetic-media disclosure is missing.")
        post = CreatorPost(
            post_id=post_id,
            tenant_id=tenant_id,
            creator_buddy_uid=creator_buddy_uid,
            media_type=media_type,
            media_uri=media_uri,
            media_sha256=media_sha256,
            caption=caption,
            attribution_text=attribution_text,
            synthetic_disclosure_text=synthetic_disclosure_text,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self.persist_post(post)
        return post
