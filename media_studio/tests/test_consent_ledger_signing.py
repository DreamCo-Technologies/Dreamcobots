from __future__ import annotations

import hashlib
import sqlite3

from media_studio.core.consent_policy import ConsentIntegrityError, ConsentPolicyStore
from media_studio.rights.consent_ledger import ConsentPolicyRightsAdapter
from media_studio.rights.signing import AwsKmsSigner, LocalHmacSigner


class FakeKms:
    def __init__(self):
        self.signatures = {}

    def sign(self, **kwargs):
        signature = hashlib.sha256(kwargs["KeyId"].encode() + kwargs["Message"]).digest()
        self.signatures[signature] = (kwargs["KeyId"], kwargs["Message"])
        return {"Signature": signature}

    def verify(self, **kwargs):
        expected = self.signatures.get(kwargs["Signature"])
        return {"SignatureValid": expected == (kwargs["KeyId"], kwargs["Message"])}


def build_store(tmp_path, signer):
    return ConsentPolicyStore(
        tmp_path / "consent.db",
        b"k" * 32,
        consent_verifier=lambda subject, attestation, context: attestation == f"consent:{subject}:{context['asset_id']}",
        signer=signer,
    )


def grant_asset(store):
    payload = b"voice-sample"
    digest = hashlib.sha256(payload).hexdigest()
    store.create_self_consent(
        tenant_id="tenant-a",
        authenticated_subject_id="owner-a",
        asset_id="voice-1",
        modality="voice",
        allowed_purposes=["creator_video"],
        allowed_operations=["enroll", "generate", "publish"],
        commercial_permitted=False,
        consent_attestation="consent:owner-a:voice-1",
        allowed_channels=["buddy_feed"],
        allowed_territories=["US"],
        attribution_required=False,
        synthetic_disclosure_required=False,
        asset_sha256=digest,
        asset_name="voice.bin",
        tier="peer_shared",
    )
    store.store_encrypted_asset(
        tenant_id="tenant-a",
        authenticated_owner_id="owner-a",
        asset_id="voice-1",
        asset_name="voice.bin",
        plaintext=payload,
        purpose="creator_video",
    )
    return digest


def test_consent_policy_store_signs_and_verifies_records_with_kms(tmp_path):
    kms = FakeKms()
    signer = AwsKmsSigner(kms, "alias/buddy-rights")
    store = build_store(tmp_path, signer)
    digest = grant_asset(store)

    decision = ConsentPolicyRightsAdapter(store).assert_generation_authorized(
        tenant_id="tenant-a",
        requester_buddy_uid="owner-a",
        asset_id="voice-1",
        asset_name="voice.bin",
        required_tier="peer_shared",
        purpose="creator_video",
        channel="buddy_feed",
        territory="US",
        asset_sha256=digest,
        synthetic_disclosure_provided=True,
        attribution_included=True,
        operation="generate",
    )
    assert decision["authorized"] is True
    assert decision["consent_id"]
    assert decision["rights_decision_id"].startswith("media-audit:")
    assert signer.key_id == "alias/buddy-rights"


def test_tampered_kms_signed_consent_record_is_rejected(tmp_path):
    kms = FakeKms()
    store = build_store(tmp_path, AwsKmsSigner(kms, "alias/buddy-rights"))
    grant_asset(store)
    with sqlite3.connect(tmp_path / "consent.db") as db:
        db.execute("UPDATE media_consents SET record_hmac='tampered' WHERE asset_id='voice-1'")
    try:
        store.authorize(
            tenant_id="tenant-a",
            authenticated_requester_id="owner-a",
            asset_id="voice-1",
            purpose="creator_video",
            operation="generate",
            synthetic_disclosure_provided=True,
            attribution_included=True,
        )
    except ConsentIntegrityError:
        return
    raise AssertionError("tampered KMS-signed consent record was accepted")


def test_local_hmac_signer_is_explicitly_test_only(tmp_path):
    signer = LocalHmacSigner(b"t" * 32)
    assert signer.algorithm == "HMAC-SHA256-TEST-ONLY"
    assert signer.key_id == "local-test-only"
    store = build_store(tmp_path, signer)
    grant_asset(store)
    assert store.verify_audit_chain()
