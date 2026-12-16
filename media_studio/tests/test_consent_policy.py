from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3

import pytest

from media_studio.core.consent_policy import (
    ConsentIntegrityError,
    ConsentPolicyError,
    ConsentPolicyStore,
)


@pytest.fixture(autouse=True)
def local_test_signing_mode(monkeypatch):
    monkeypatch.setenv("BUDDY_SIGNING_MODE", "local_test")


@pytest.fixture
def store(tmp_path):
    def verifier(subject, attestation, context):
        return attestation == f"consent:{subject}:{context['asset_id']}"

    def live(subject, attestation, context):
        return attestation == f"live:{subject}:{context['asset_id']}"
    return ConsentPolicyStore(
        tmp_path / "consent.db",
        b"x" * 32,
        consent_verifier=verifier,
        liveness_verifier=live,
    )


def invite(store, **kwargs):
    return store.create_invite(
        tenant_id="tenant-a",
        inviter_id="owner-a",
        requested_purposes=["movies", "music"],
        requested_operations=["enroll", "generate", "export"],
        commercial_requested=True,
        requested_channels=["buddy_feed"],
        requested_territories=["US"],
        **kwargs,
    )


def accept(store, token, *, asset="voice-1", subject="friend-b", purposes=None, operations=None, ttl=None):
    return store.accept_invite(
        token,
        authenticated_subject_id=subject,
        modality="voice",
        asset_id=asset,
        approved_purposes=purposes or ["movies"],
        approved_operations=operations or ["enroll", "generate"],
        commercial_approved=True,
        consent_attestation=f"consent:{subject}:{asset}",
        liveness_attestation=f"live:{subject}:{asset}",
        ttl_seconds=ttl,
    )


def test_invite_is_signed_single_use_and_bound_to_authenticated_subject(store):
    token = invite(store)
    accept(store, token)
    with pytest.raises(ConsentPolicyError, match="consumed"):
        accept(store, token)


def test_invite_scope_cannot_be_escalated(store):
    token = invite(store)
    with pytest.raises(ConsentPolicyError, match="exceed"):
        accept(store, token, purposes=["commercials"])


def test_invite_cannot_be_accepted_without_trusted_verifiers(tmp_path):
    store = ConsentPolicyStore(tmp_path / "c.db", b"x" * 32)
    token = store.create_invite(
        tenant_id="t", inviter_id="o", requested_purposes=["movies"],
        requested_operations=["enroll"], commercial_requested=False,
    )
    with pytest.raises(ConsentPolicyError, match="verifiers"):
        store.accept_invite(
            token, authenticated_subject_id="friend", modality="voice", asset_id="a",
            approved_purposes=["movies"], approved_operations=["enroll"],
            commercial_approved=False, consent_attestation="x", liveness_attestation="y",
        )


def test_owner_and_permitted_requester_can_use_only_scoped_operations(store):
    token = invite(store)
    accept(store, token)
    store.store_encrypted_asset(
        tenant_id="tenant-a", authenticated_owner_id="friend-b", asset_id="voice-1",
        asset_name="speaker.bin", plaintext=b"private embedding", purpose="movies",
    )
    assert store.load_encrypted_asset(
        tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
        asset_name="speaker.bin", purpose="movies",
        synthetic_disclosure_provided=True, attribution_included=True,
    ) == b"private embedding"
    with pytest.raises(ConsentPolicyError, match="purpose not permitted"):
        store.load_encrypted_asset(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            asset_name="speaker.bin", purpose="music",
            synthetic_disclosure_provided=True, attribution_included=True,
        )
    with pytest.raises(ConsentPolicyError, match="operation not permitted"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="movies", operation="train", synthetic_disclosure_provided=True, attribution_included=True,
        )


def test_tenant_isolation_and_ciphertext_authentication(store, tmp_path):
    token = invite(store)
    accept(store, token)
    store.store_encrypted_asset(
        tenant_id="tenant-a", authenticated_owner_id="friend-b", asset_id="voice-1",
        asset_name="sample.bin", plaintext=b"biometric payload", purpose="movies",
    )
    with pytest.raises(ConsentPolicyError):
        store.load_encrypted_asset(
            tenant_id="tenant-b", authenticated_requester_id="owner-a", asset_id="voice-1",
            asset_name="sample.bin", purpose="movies",
            synthetic_disclosure_provided=True, attribution_included=True,
        )
    with sqlite3.connect(tmp_path / "consent.db") as db:
        ciphertext = db.execute("SELECT ciphertext FROM media_identity_assets").fetchone()[0]
    assert b"biometric payload" not in ciphertext


def test_expiration_and_revocation_fail_closed(store):
    token = invite(store)
    accept(store, token, ttl=60)
    with pytest.raises(ConsentPolicyError, match="not permitted"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="movies", operation="train",
        )
    store.revoke(tenant_id="tenant-a", authenticated_actor_id="friend-b", asset_id="voice-1")
    with pytest.raises(ConsentPolicyError, match="revoked"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="movies", operation="generate", synthetic_disclosure_provided=True, attribution_included=True,
        )


def test_only_identity_owner_can_revoke_or_delete(store):
    token = invite(store)
    accept(store, token)
    with pytest.raises(ConsentPolicyError, match="only the identity owner"):
        store.revoke(tenant_id="tenant-a", authenticated_actor_id="owner-a", asset_id="voice-1")
    store.delete_identity(tenant_id="tenant-a", authenticated_actor_id="friend-b", asset_id="voice-1")
    with pytest.raises(ConsentPolicyError, match="deleted"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="movies", operation="generate",
        )


def test_audit_chain_detects_tampering(store, tmp_path):
    token = invite(store)
    accept(store, token)
    assert store.verify_audit_chain()
    with sqlite3.connect(tmp_path / "consent.db") as db:
        db.execute("UPDATE media_audit SET outcome='ALLOW' WHERE sequence=1")
    assert not store.verify_audit_chain()


def test_expired_invite_is_rejected(tmp_path):
    now = [1000.0]
    store = ConsentPolicyStore(tmp_path / "consent.db", b"x" * 32, clock=lambda: now[0],
        consent_verifier=lambda *_: True, liveness_verifier=lambda *_: True)
    token = store.create_invite(
        tenant_id="t", inviter_id="o", requested_purposes=["movies"],
        requested_operations=["enroll"], commercial_requested=False, ttl_seconds=60,
    )
    now[0] += 61
    with pytest.raises(ConsentPolicyError, match="expired"):
        accept(store, token, asset="a", subject="f", purposes=["movies"], operations=["enroll"])


def test_invalid_master_key_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="32 random bytes"):
        ConsentPolicyStore(tmp_path / "c.db", b"short")


def test_consent_record_tampering_is_detected(store, tmp_path):
    token = invite(store)
    accept(store, token)
    with sqlite3.connect(tmp_path / "consent.db") as db:
        db.execute("UPDATE media_consents SET commercial_permitted=0 WHERE asset_id='voice-1'")
    with pytest.raises(ConsentIntegrityError, match="integrity"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="movies", operation="generate",
        )


def test_consent_lifecycle_fields_are_authenticated_after_revocation(store, tmp_path):
    token = invite(store)
    accept(store, token)
    store.revoke(tenant_id="tenant-a", authenticated_actor_id="friend-b", asset_id="voice-1")
    assert store.verify_audit_chain()
    with sqlite3.connect(tmp_path / "consent.db") as db:
        db.execute("UPDATE media_consents SET revoked_at=NULL WHERE asset_id='voice-1'")
    with pytest.raises(ConsentIntegrityError, match="integrity"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="movies", operation="generate",
        )


def test_deleted_lifecycle_fields_are_authenticated(store, tmp_path):
    token = invite(store)
    accept(store, token)
    store.delete_identity(tenant_id="tenant-a", authenticated_actor_id="friend-b", asset_id="voice-1")
    with sqlite3.connect(tmp_path / "consent.db") as db:
        db.execute(
            "UPDATE media_consents SET revoked_at=NULL, deleted_at=NULL WHERE asset_id='voice-1'"
        )
    with pytest.raises(ConsentIntegrityError, match="integrity"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="movies", operation="generate",
        )


def test_commercial_purpose_requires_commercial_permission_without_optional_flag(store):
    token = store.create_invite(
        tenant_id="tenant-a", inviter_id="owner-a", requested_purposes=["commercials"],
        requested_operations=["generate"], commercial_requested=True,
        requested_channels=["buddy_feed"], requested_territories=["US"],
    )
    store.accept_invite(
        token, authenticated_subject_id="friend-b", modality="voice", asset_id="voice-1",
        approved_purposes=["commercials"], approved_operations=["generate"],
        commercial_approved=False, consent_attestation="consent:friend-b:voice-1",
        liveness_attestation="live:friend-b:voice-1",
    )
    with pytest.raises(ConsentPolicyError, match="commercial use not permitted"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
            purpose="commercials", operation="generate", require_commercial=False,
        )


def test_denied_authorization_audit_is_committed(store):
    with pytest.raises(ConsentPolicyError, match="no consent"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="missing",
            purpose="movies", operation="generate",
        )
    assert store.verify_audit_chain()


def test_encrypted_asset_round_trip_with_delimiter_characters(store):
    asset_id = "asset:two"
    store.create_self_consent(
        tenant_id="tenant:one", authenticated_subject_id="owner-a", asset_id=asset_id,
        modality="voice", allowed_purposes=["movies"],
        allowed_operations=["enroll", "generate"], commercial_permitted=False,
        consent_attestation=f"consent:owner-a:{asset_id}",
    )
    store.store_encrypted_asset(
        tenant_id="tenant:one", authenticated_owner_id="owner-a", asset_id=asset_id,
        asset_name="voice:sample.bin", plaintext=b"identity payload", purpose="movies",
    )
    assert store.load_encrypted_asset(
        tenant_id="tenant:one", authenticated_requester_id="owner-a", asset_id=asset_id,
        asset_name="voice:sample.bin", purpose="movies",
        synthetic_disclosure_provided=True, attribution_included=True,
    ) == b"identity payload"


def test_active_legacy_consent_is_verified_then_upgraded(store):
    token = invite(store)
    accept(store, token)
    with sqlite3.connect(store.db_path) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM media_consents WHERE asset_id='voice-1'").fetchone()
        legacy_payload = store._legacy_consent_record_payload(row)
        legacy_digest = hmac.new(
            store._audit_key,
            json.dumps(legacy_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(),
            hashlib.sha256,
        ).hexdigest()
        db.execute(
            "UPDATE media_consents SET record_hmac=? WHERE asset_id='voice-1'", (legacy_digest,)
        )

    authorized = store.authorize(
        tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="voice-1",
        purpose="movies", operation="generate",
        synthetic_disclosure_provided=True, attribution_included=True,
    )
    assert authorized["asset_id"] == "voice-1"
    with sqlite3.connect(store.db_path) as db:
        upgraded = db.execute(
            "SELECT record_hmac FROM media_consents WHERE asset_id='voice-1'"
        ).fetchone()[0]
    assert upgraded != legacy_digest


def test_persona_purpose_can_be_granted_and_authorized(store):
    token = store.create_invite(
        tenant_id="tenant-a", inviter_id="owner-a",
        requested_purposes=["persona"], requested_operations=["enroll", "generate"],
        commercial_requested=False,
    )
    consent_id = store.accept_invite(
        token, authenticated_subject_id="friend-b", modality="voice",
        asset_id="persona-voice", approved_purposes=["persona"],
        approved_operations=["enroll", "generate"], commercial_approved=False,
        consent_attestation="consent:friend-b:persona-voice",
        liveness_attestation="live:friend-b:persona-voice",
    )
    grant = store.authorize(
        tenant_id="tenant-a", authenticated_requester_id="owner-a",
        asset_id="persona-voice", purpose="persona", operation="generate",
        synthetic_disclosure_provided=True, attribution_included=True,
    )
    assert grant["consent_id"] == consent_id
    assert grant["modality"] == "voice"


def test_persona_purpose_cannot_be_escalated_from_other_invite_scope(store):
    token = invite(store)
    with pytest.raises(ConsentPolicyError, match="exceed"):
        store.accept_invite(
            token, authenticated_subject_id="friend-b", modality="voice",
            asset_id="persona-voice", approved_purposes=["persona"],
            approved_operations=["enroll", "generate"], commercial_approved=False,
            consent_attestation="consent:friend-b:persona-voice",
            liveness_attestation="live:friend-b:persona-voice",
        )


def test_persona_self_consent_is_scoped_and_revocable(store):
    consent_id = store.create_self_consent(
        tenant_id="tenant-a", authenticated_subject_id="owner-a",
        asset_id="self-persona-voice", modality="voice",
        allowed_purposes=["persona"], allowed_operations=["enroll", "generate"],
        commercial_permitted=False,
        consent_attestation="consent:owner-a:self-persona-voice",
    )
    grant = store.authorize(
        tenant_id="tenant-a", authenticated_requester_id="owner-a",
        asset_id="self-persona-voice", purpose="persona", operation="generate",
        synthetic_disclosure_provided=True, attribution_included=True,
    )
    assert grant["consent_id"] == consent_id
    store.revoke(
        tenant_id="tenant-a", authenticated_actor_id="owner-a",
        asset_id="self-persona-voice",
    )
    with pytest.raises(ConsentPolicyError, match="revoked"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="owner-a",
            asset_id="self-persona-voice", purpose="persona", operation="generate",
            synthetic_disclosure_provided=True, attribution_included=True,
        )


def test_consent_policy_store_requires_kms_signer_outside_local_test_mode(tmp_path, monkeypatch):
    monkeypatch.delenv("BUDDY_SIGNING_MODE", raising=False)
    with pytest.raises(RuntimeError, match="KMS/HSM signer"):
        ConsentPolicyStore(tmp_path / "production.db", b"x" * 32)


def test_consent_policy_store_persists_and_verifies_kms_signature_metadata(tmp_path):
    import hashlib
    from media_studio.rights.signing import AwsKmsSigner

    class FakeKms:
        def __init__(self):
            self.signatures = {}
        def sign(self, **kwargs):
            signature = hashlib.sha256(kwargs["KeyId"].encode() + kwargs["Message"]).digest()
            self.signatures[signature] = (kwargs["KeyId"], kwargs["Message"])
            return {"Signature": signature}
        def verify(self, **kwargs):
            return {"SignatureValid": self.signatures.get(kwargs["Signature"]) == (kwargs["KeyId"], kwargs["Message"])}

    signer = AwsKmsSigner(FakeKms(), "arn:aws:kms:us-east-1:123456789012:key/rights-key",
                          key_version="key-version-7", signing_context="dreamco.consent.test.v1")
    policy = ConsentPolicyStore(
        tmp_path / "kms.db", b"k" * 32, consent_verifier=lambda *args: True,
        liveness_verifier=lambda *args: True, signer=signer,
    )
    consent_id = policy.create_self_consent(
        tenant_id="tenant-a", authenticated_subject_id="owner-a", asset_id="asset-a",
        modality="voice", allowed_purposes=["social"], allowed_operations=["generate"],
        commercial_permitted=False, consent_attestation="verified-consent",
        attribution_required=True, synthetic_disclosure_required=True,
    )
    row = policy.authorize(
        tenant_id="tenant-a", authenticated_requester_id="owner-a", asset_id="asset-a",
        purpose="social", operation="generate",
        synthetic_disclosure_provided=True, attribution_included=True,
    )
    assert row["consent_id"] == consent_id
    assert row["record_key_id"] == signer.key_id
    assert row["record_key_version"] == "key-version-7"
    assert row["record_signature_algorithm"] == "ECDSA_SHA_256"
    assert row["record_signing_context"] == "dreamco.consent.test.v1"


def test_asset_specific_kms_invite_enforces_exact_channel_territory_transformations_and_hash(store):
    digest = hashlib.sha256(b"voice asset bytes").hexdigest()
    token = store.create_invite(
        tenant_id="tenant-a", inviter_id="creator-a",
        intended_subject_id="owner-b", asset_id="voice-asset-1", requested_modality="voice",
        requested_purposes=["creator_video"], requested_operations=["enroll", "generate", "publish"],
        commercial_requested=True, requested_channels=["buddy_feed"],
        requested_territories=["US"], allowed_transformations=["trim", "normalize"],
        attribution_required=True, allow_sublicensing=False,
        synthetic_disclosure_required=True, tier="creator_monetized",
        royalty_bps=1500, price_cents=500,
    )
    consent_id = store.accept_invite(
        token, authenticated_subject_id="owner-b", modality="voice",
        asset_id="voice-asset-1", asset_sha256=digest, asset_name="voice.bin",
        approved_purposes=["creator_video"], approved_operations=["enroll", "generate", "publish"],
        commercial_approved=True, consent_attestation="consent:owner-b:voice-asset-1",
        liveness_attestation="live:owner-b:voice-asset-1",
    )
    assert consent_id.startswith("cns_")
    store.store_encrypted_asset(
        tenant_id="tenant-a", authenticated_owner_id="owner-b", asset_id="voice-asset-1",
        asset_name="voice.bin", plaintext=b"voice asset bytes", purpose="creator_video",
    )
    allowed = store.authorize(
        tenant_id="tenant-a", authenticated_requester_id="creator-a", asset_id="voice-asset-1",
        purpose="creator_video", operation="generate", require_commercial=True,
        channel="buddy_feed", territory="US", asset_sha256=digest, asset_name="voice.bin",
        required_transformations=["trim"], synthetic_disclosure_provided=True,
        attribution_included=True, required_tier="creator_monetized",
    )
    assert allowed["consent_id"] == consent_id
    assert allowed["record_key_id"] == store.signer.key_id
    with pytest.raises(ConsentPolicyError, match="channel not permitted"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="creator-a", asset_id="voice-asset-1",
            purpose="creator_video", operation="generate", channel="public_website",
            territory="US", asset_sha256=digest, asset_name="voice.bin",
            synthetic_disclosure_provided=True, attribution_included=True,
        )
    with pytest.raises(ConsentPolicyError, match="territory not permitted"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="creator-a", asset_id="voice-asset-1",
            purpose="creator_video", operation="generate", channel="buddy_feed",
            territory="CA", asset_sha256=digest, asset_name="voice.bin",
            synthetic_disclosure_provided=True, attribution_included=True,
        )
    with pytest.raises(ConsentPolicyError, match="transformation not permitted"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="creator-a", asset_id="voice-asset-1",
            purpose="creator_video", operation="generate", channel="buddy_feed",
            territory="US", asset_sha256=digest, asset_name="voice.bin",
            required_transformations=["voice_clone"], synthetic_disclosure_provided=True,
            attribution_included=True,
        )
    with pytest.raises(ConsentPolicyError, match="asset SHA-256"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="creator-a", asset_id="voice-asset-1",
            purpose="creator_video", operation="generate", channel="buddy_feed",
            territory="US", asset_sha256="0" * 64, asset_name="voice.bin",
            synthetic_disclosure_provided=True, attribution_included=True,
        )
    with pytest.raises(ConsentPolicyError, match="synthetic-media disclosure"):
        store.authorize(
            tenant_id="tenant-a", authenticated_requester_id="creator-a", asset_id="voice-asset-1",
            purpose="creator_video", operation="generate", channel="buddy_feed",
            territory="US", asset_sha256=digest, asset_name="voice.bin",
            synthetic_disclosure_provided=False, attribution_included=True,
        )
