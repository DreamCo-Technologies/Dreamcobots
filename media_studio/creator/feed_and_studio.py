"""Creator feed and rights-aware monetization primitives.

This service is framework-agnostic so the existing DreamCo API can own routing,
authentication, persistence, moderation, and payment-provider integration.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import os
from typing import Callable, Iterable


@dataclass(frozen=True)
class CreatorPost:
    post_id: str
    creator_buddy_uid: str
    media_type: str
    media_uri: str
    media_sha256: str
    caption: str
    asset_ids: tuple[str, ...]
    rights_certificate_hashes: tuple[str, ...]
    created_at: str
    monetization_enabled: bool


class CreatorStudio:
    def __init__(self, authorize_asset: Callable[..., dict],
                 persist_post: Callable[[CreatorPost], None]):
        self.authorize_asset = authorize_asset
        self.persist_post = persist_post

    def publish_post(self, *, post_id: str, creator_buddy_uid: str,
                     media_type: str, media_uri: str, media_sha256: str,
                     caption: str, asset_uses: Iterable[dict],
                     purpose: str, channel: str, territory: str,
                     monetization_enabled: bool = False) -> CreatorPost:
        if os.environ.get("PUBLIC_CREATOR_ONBOARDING", "false").strip().lower() != "true":
            raise PermissionError("BLOCKED: PUBLIC_CREATOR_ONBOARDING is false.")
        if monetization_enabled and os.environ.get("COMMERCIAL_LICENSING_ENABLED", "false").strip().lower() != "true":
            raise PermissionError("BLOCKED: COMMERCIAL_LICENSING_ENABLED is false.")
        if not all((post_id, creator_buddy_uid, media_type, media_uri, media_sha256)):
            raise ValueError("Post identity and rendered media provenance are required.")
        if len(media_sha256) != 64:
            raise ValueError("Rendered media SHA-256 is required.")
        certificates = []
        asset_ids = []
        for use in asset_uses:
            decision = self.authorize_asset(
                requester_buddy_uid=creator_buddy_uid,
                asset_id=use["asset_id"],
                required_tier=use["required_tier"],
                purpose=purpose, channel=channel, territory=territory,
                asset_sha256=use["asset_sha256"])
            if not decision.get("authorized") or not decision.get("certificate_hash", "SELF_OWNED"):
                raise PermissionError("BLOCKED: media asset lacks verifiable rights authorization.")
            asset_ids.append(use["asset_id"])
            if decision.get("certificate_hash"):
                certificates.append(decision["certificate_hash"])
        post = CreatorPost(post_id, creator_buddy_uid, media_type, media_uri,
                           media_sha256, caption, tuple(asset_ids), tuple(certificates),
                           datetime.now(timezone.utc).isoformat(), monetization_enabled)
        self.persist_post(post)
        return post


def split_revenue(gross_cents: int, royalty_bps: Iterable[int]) -> dict:
    """Deterministic split; platform/processor fees must be modeled separately."""
    rates = list(royalty_bps)
    if gross_cents < 0 or any(rate < 0 or rate > 10000 for rate in rates):
        raise ValueError("Invalid gross amount or royalty basis points.")
    total_bps = sum(rates)
    if total_bps > 10000:
        raise ValueError("Combined royalties cannot exceed 100% of gross.")
    # Integer cents: floor each share, assign rounding remainder to creator.
    shares = [gross_cents * rate // 10000 for rate in rates]
    royalties = sum(shares)
    return {"gross_cents": gross_cents, "royalty_shares_cents": shares,
            "creator_cents": gross_cents - royalties,
            "platform_fees_cents": None,
            "note": "Provider fees, taxes, refunds, chargebacks and payout settlement require the canonical commercial ledger."}
