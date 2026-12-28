"""Adapter from the canonical ConsentPolicyStore to creator rights checks.

Every successful decision is backed by the store's committed, hash-chained
AUTHORIZATION_CHECK audit entry. No client-supplied identity is trusted here.
"""
from __future__ import annotations

from typing import Any

from media_studio.core.consent_policy import ConsentPolicyStore


class ConsentPolicyRightsAdapter:
    def __init__(self, store: ConsentPolicyStore):
        if not isinstance(store, ConsentPolicyStore):
            raise TypeError("a canonical ConsentPolicyStore instance is required")
        self.store = store

    def assert_generation_authorized(
        self, *, tenant_id: str, requester_buddy_uid: str, asset_id: str,
        asset_name: str, required_tier: str, purpose: str, channel: str,
        territory: str, asset_sha256: str, required_transformations=(),
        synthetic_disclosure_provided: bool = False,
        attribution_included: bool = False, sublicense: bool = False,
        operation: str = "generate",
    ) -> dict[str, Any]:
        record = self.store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=requester_buddy_uid,
            asset_id=asset_id,
            purpose=purpose,
            operation=operation,
            require_commercial=required_tier in {
                "creator_monetized", "commercial_broadcast", "theatrical_film"
            },
            channel=channel,
            territory=territory,
            asset_sha256=asset_sha256,
            asset_name=asset_name,
            required_transformations=required_transformations,
            synthetic_disclosure_provided=synthetic_disclosure_provided,
            attribution_included=attribution_included,
            sublicense=sublicense,
            required_tier=required_tier,
        )
        with self.store._connect() as db:
            receipt = db.execute(
                """SELECT sequence, entry_hash FROM media_audit
                   WHERE tenant_id=? AND actor_id=? AND asset_id=?
                     AND event='AUTHORIZATION_CHECK' AND outcome='ALLOW'
                   ORDER BY sequence DESC LIMIT 1""",
                (tenant_id, requester_buddy_uid, asset_id),
            ).fetchone()
        if receipt is None or not receipt["entry_hash"]:
            raise PermissionError("a committed authorization audit receipt is required")
        return {
            "authorized": True,
            "rights_decision_id": f"media-audit:{receipt['sequence']}:{receipt['entry_hash']}",
            "consent_id": record["consent_id"],
            "attribution_required": bool(record["attribution_required"]),
            "synthetic_disclosure_required": bool(record["synthetic_disclosure_required"]),
            "allow_sublicensing": bool(record["allow_sublicensing"]),
            "tier": record["tier"],
        }
