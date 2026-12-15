"""Adapter over the canonical tenant-scoped ConsentPolicyStore.

This module deliberately creates no tables, databases, or competing rights
ledger. Asset consent, invitations, KMS signatures, lifecycle state, and
identity-asset hashes remain in media_studio.core.consent_policy.
"""
from __future__ import annotations

from typing import Iterable

from media_studio.core.consent_policy import ConsentPolicyStore, ConsentPolicyError


COMMERCIAL_TIERS = frozenset({"creator_monetized", "commercial_broadcast", "theatrical_film"})


class ConsentPolicyRightsAdapter:
    def __init__(self, *, policy_store: ConsentPolicyStore, identity_adapter):
        if policy_store is None or identity_adapter is None:
            raise RuntimeError("FAIL-CLOSED: canonical ConsentPolicyStore and Buddy Identity adapter are required.")
        self.policy_store = policy_store
        self.identity_adapter = identity_adapter

    def request_license(
        self, *, tenant_id: str, requester_buddy_uid: str, asset_owner_buddy_uid: str,
        asset_id: str, modality: str, purposes: Iterable[str], operations: Iterable[str],
        channels: Iterable[str], territories: Iterable[str], tier: str = "peer_shared",
        royalty_bps: int = 0, price_cents: int = 0,
        allowed_transformations: Iterable[str] = (), attribution_required: bool = True,
        allow_sublicensing: bool = False, synthetic_disclosure_required: bool = True,
        ttl_seconds: int = 86400,
    ) -> dict:
        if not tenant_id or not requester_buddy_uid or not asset_owner_buddy_uid:
            raise ValueError("Authenticated tenant, requester, and asset owner are required.")
        if not self.identity_adapter(requester_buddy_uid):
            raise ConsentPolicyError("Requester Buddy identity is not active and verified.")
        commercial = tier in COMMERCIAL_TIERS or price_cents > 0
        if commercial:
            self.identity_adapter.require_commercial_account(requester_buddy_uid)
        token = self.policy_store.create_invite(
            tenant_id=tenant_id,
            inviter_id=requester_buddy_uid,
            intended_subject_id=asset_owner_buddy_uid,
            asset_id=asset_id,
            requested_modality=modality,
            requested_purposes=purposes,
            requested_operations=operations,
            commercial_requested=commercial,
            ttl_seconds=ttl_seconds,
            requested_channels=channels,
            requested_territories=territories,
            allowed_transformations=allowed_transformations,
            attribution_required=attribution_required,
            allow_sublicensing=allow_sublicensing,
            synthetic_disclosure_required=synthetic_disclosure_required,
            tier=tier,
            royalty_bps=royalty_bps,
            price_cents=price_cents,
        )
        invite_id = token.split(".", 1)[0]
        return {"invite_id": invite_id, "invite_token": token,
                "status": "PENDING_ASSET_OWNER_ACCEPTANCE",
                "kms_key_id": self.policy_store.signer.key_id,
                "signing_key_version": self.policy_store.signer.key_version}

    def accept_license(
        self, *, tenant_id: str, asset_owner_buddy_uid: str, invite_token: str,
        asset_sha256: str, asset_name: str, consent_attestation: str,
        liveness_attestation: str, consent_ttl_seconds: int | None = None,
    ) -> dict:
        if not self.identity_adapter(asset_owner_buddy_uid):
            raise ConsentPolicyError("Asset owner's Buddy identity is not active and verified.")
        terms = self.policy_store.preview_invite(invite_token)
        if terms["tenant_id"] != tenant_id or terms["intended_subject_id"] != asset_owner_buddy_uid:
            raise ConsentPolicyError("Invite tenant or intended asset owner does not match authenticated session.")
        if terms["commercial"]:
            self.identity_adapter.require_commercial_account(asset_owner_buddy_uid)
        consent_id = self.policy_store.accept_invite(
            invite_token,
            authenticated_subject_id=asset_owner_buddy_uid,
            modality=terms["modality"],
            asset_id=terms["asset_id"],
            approved_purposes=terms["purposes"],
            approved_operations=terms["operations"],
            commercial_approved=terms["commercial"],
            consent_attestation=consent_attestation,
            liveness_attestation=liveness_attestation,
            ttl_seconds=consent_ttl_seconds,
            asset_sha256=asset_sha256,
            asset_name=asset_name,
            approved_channels=terms["channels"],
            approved_territories=terms["territories"],
            approved_transformations=terms["transformations"],
        )
        return {"consent_id": consent_id, "status": "ACTIVE",
                "tenant_id": tenant_id, "asset_owner_buddy_uid": asset_owner_buddy_uid}

    def assert_generation_authorized(
        self, *, tenant_id: str, requester_buddy_uid: str, asset_id: str,
        required_tier: str, purpose: str, channel: str, territory: str,
        asset_sha256: str, asset_name: str,
        required_transformations: Iterable[str] = (),
        synthetic_disclosure_provided: bool = False,
        attribution_included: bool = False, sublicense: bool = False,
        operation: str = "generate",
    ) -> dict:
        if not self.identity_adapter(requester_buddy_uid):
            raise ConsentPolicyError("Requester Buddy identity is not active and verified.")
        commercial = required_tier in COMMERCIAL_TIERS
        if commercial:
            self.identity_adapter.require_commercial_account(requester_buddy_uid)
        record = self.policy_store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=requester_buddy_uid,
            asset_id=asset_id,
            purpose=purpose,
            operation=operation,
            require_commercial=commercial,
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
        if commercial:
            self.identity_adapter.require_commercial_account(record["owner_id"])
        elif not self.identity_adapter(record["owner_id"]):
            raise ConsentPolicyError("Asset owner's Buddy identity is not active and verified.")
        return {
            "authorized": True,
            "mode": "CANONICAL_CONSENT_POLICY_STORE",
            "consent_id": record["consent_id"],
            "rights_decision_id": record["consent_id"],
            "owner_buddy_uid": record["owner_id"],
            "asset_sha256": record["asset_sha256"],
            "tier": record["tier"],
            "royalty_bps": record["royalty_bps"],
            "price_cents": record["price_cents"],
            "attribution_required": bool(record["attribution_required"]),
            "synthetic_disclosure_required": bool(record["synthetic_disclosure_required"]),
            "allow_sublicensing": bool(record["allow_sublicensing"]),
            "kms_key_id": record["record_key_id"],
            "kms_key_version": record["record_key_version"],
            "signature_algorithm": record["record_signature_algorithm"],
            "signing_context": record["record_signing_context"],
            "consent_signature": record["record_hmac"],
        }

    def revoke_consent(self, *, tenant_id: str, authenticated_owner_buddy_uid: str, asset_id: str) -> None:
        self.policy_store.revoke(
            tenant_id=tenant_id,
            authenticated_actor_id=authenticated_owner_buddy_uid,
            asset_id=asset_id,
        )

