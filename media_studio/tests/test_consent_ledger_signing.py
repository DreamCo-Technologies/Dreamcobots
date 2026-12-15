import hashlib
import sqlite3
import time
import pytest

from media_studio.rights.consent_ledger import LicenseTerms, MutualConsentVault
from media_studio.rights.signing import AwsKmsSigner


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


def test_consent_vault_uses_kms_for_asset_and_license_signatures(monkeypatch):
    monkeypatch.setenv("COMMERCIAL_LICENSING_ENABLED", "true")
    kms = FakeKms()
    signer = AwsKmsSigner(kms, "alias/buddy-rights")
    vault = MutualConsentVault(
        sqlite3.connect(":memory:"),
        identity_verifier=lambda uid: uid in {"owner", "recipient"},
        asset_rights_verifier=lambda owner, digest, provenance, synthetic: provenance.get("rights") == "verified",
        signer=signer,
        commercial_identity_verifier=lambda uid: uid in {"owner", "recipient"},
    )
    digest = hashlib.sha256(b"voice-sample").hexdigest()
    asset_id = vault.register_asset(
        "owner", "voice", digest, provenance={"rights": "verified", "source": "owner_attested"}
    )
    offer = vault.send_or_sell_license(
        asset_id=asset_id, owner_buddy_uid="owner", grantee_buddy_uid="recipient",
        terms=LicenseTerms(
            tier="creator_monetized", purposes=("creator_video",),
            channels=("buddy_feed",), territory="WORLDWIDE",
            expires_at=time.time() + 3600, royalty_bps=1500,
        ),
    )
    assert offer.signing_key_id == "alias/buddy-rights"
    vault.accept_license(offer.license_id, "recipient")
    result = vault.assert_generation_authorized(
        requester_buddy_uid="recipient", asset_id=asset_id,
        required_tier="creator_monetized", purpose="creator_video",
        channel="buddy_feed", territory="US", asset_sha256=digest,
    )
    assert result["authorized"] is True
    assert result["certificate_hash"] == offer.signature


def test_consent_vault_rejects_tampered_asset_signature():
    kms = FakeKms()
    vault = MutualConsentVault(
        sqlite3.connect(":memory:"),
        identity_verifier=lambda uid: uid == "owner",
        asset_rights_verifier=lambda *args: True,
        signer=AwsKmsSigner(kms, "alias/buddy-rights"),
        commercial_identity_verifier=lambda uid: uid == "owner",
    )
    digest = hashlib.sha256(b"voice").hexdigest()
    asset_id = vault.register_asset("owner", "voice", digest, provenance={"rights": "verified"})
    vault.conn.execute(
        "UPDATE buddy_rights_assets SET asset_signature=? WHERE asset_id=?",
        ("tampered", asset_id),
    )
    vault.conn.commit()
    try:
        vault.assert_generation_authorized(
            requester_buddy_uid="owner", asset_id=asset_id,
            required_tier="peer_shared", purpose="creator_video",
            channel="buddy_feed", territory="US", asset_sha256=digest,
        )
    except PermissionError as exc:
        assert "asset registration signature" in str(exc)
    else:
        raise AssertionError("tampered asset registration was accepted")
