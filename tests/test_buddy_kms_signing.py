import base64
import hashlib
import sqlite3

import pytest

from media_studio.rights.signing import AwsKmsSigner, CallbackKmsSigner, LocalHmacSigner, canonical_payload_digest
from media_studio.rights.consent_ledger import MutualConsentVault
from media_studio.rights.identity_adapter import ProductionIdentityAdapter


class FakeKms:
    def __init__(self):
        self.calls = []
        self.signatures = {}

    def sign(self, **kwargs):
        self.calls.append(("sign", kwargs))
        signature = hashlib.sha256(kwargs["KeyId"].encode() + kwargs["Message"]).digest()
        self.signatures[signature] = kwargs["Message"]
        return {"Signature": signature}

    def verify(self, **kwargs):
        self.calls.append(("verify", kwargs))
        return {"SignatureValid": self.signatures.get(kwargs["Signature"]) == kwargs["Message"]}


def test_aws_kms_signs_sha256_digest_and_verifies_with_same_key():
    kms = FakeKms()
    signer = AwsKmsSigner(kms, "alias/buddy-rights")
    digest = canonical_payload_digest({"asset": "a1", "owner": "alice"})
    signature = signer.sign_digest(digest)
    assert signer.verify_digest(digest, signature)
    assert not signer.verify_digest(hashlib.sha256(b"tampered").digest(), signature)
    assert kms.calls[0][1]["MessageType"] == "DIGEST"
    assert kms.calls[0][1]["SigningAlgorithm"] == "ECDSA_SHA_256"


def test_aws_kms_requires_key_and_client():
    with pytest.raises(RuntimeError):
        AwsKmsSigner(FakeKms(), key_id="")
    with pytest.raises(RuntimeError):
        AwsKmsSigner(None, key_id="alias/buddy-rights")


def test_local_hmac_signer_is_explicit_and_rejects_bad_signatures():
    signer = LocalHmacSigner(b"x" * 32)
    digest = hashlib.sha256(b"payload").digest()
    signature = signer.sign_digest(digest)
    assert signer.key_id == "local-test-only"
    assert signer.verify_digest(digest, signature)
    assert not signer.verify_digest(digest, base64.b64encode(b"wrong").decode())


def test_production_identity_adapter_requires_active_kyc_and_liveness():
    class Client:
        def fetch_user_identity(self, uid):
            return {"buddy_uid": uid, "account_status": "ACTIVE",
                    "kyc_verified": True, "liveness_passed": True,
                    "kyc_level": "commercial"}

    adapter = ProductionIdentityAdapter(Client())
    assert adapter("alice")
    assert adapter.require_commercial_account("alice")["kyc_level"] == "commercial"

    class Unverified:
        def fetch_user_identity(self, uid):
            return {"buddy_uid": uid, "account_status": "ACTIVE",
                    "kyc_verified": True, "liveness_passed": False,
                    "kyc_level": "commercial"}

    with pytest.raises(PermissionError):
        ProductionIdentityAdapter(Unverified()).require_commercial_account("alice")


def test_consent_vault_rejects_implicit_local_hmac_in_production_mode(monkeypatch):
    monkeypatch.delenv("BUDDY_SIGNING_MODE", raising=False)
    with pytest.raises(RuntimeError, match="KMS/HSM signer"):
        MutualConsentVault(
            sqlite3.connect(":memory:"), b"x" * 32,
            identity_verifier=lambda uid: True,
            asset_rights_verifier=lambda *args: True,
        )


def test_callback_kms_adapter_supports_gcp_or_hsm_signing():
    signatures = {}
    def sign(key_id, digest):
        value = hashlib.sha256(key_id.encode() + digest).digest()
        signatures[value] = (key_id, digest)
        return value
    def verify(key_id, digest, signature):
        return signatures.get(signature) == (key_id, digest)
    signer = CallbackKmsSigner("projects/dreamco/keys/rights/versions/1", sign, verify)
    digest = canonical_payload_digest({"consent": "accepted"})
    signature = signer.sign_digest(digest)
    assert signer.verify_digest(digest, signature)
    assert not signer.verify_digest(hashlib.sha256(b"changed").digest(), signature)
