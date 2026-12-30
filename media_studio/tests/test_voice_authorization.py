"""Exact Ed25519 grant scope regressions without a voice engine."""

import hashlib
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from media_studio.core.consent_policy import ConsentPolicyError
from media_studio.services.voice_authorization import canonical, verify_voice_grant


class VoiceAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.script = "This is a synthetic original example."
        self.digest = hashlib.sha256(b"original synthetic tone fixture").hexdigest()
        self.scope = {
            "tenant_id": "fixture-tenant",
            "subject_id": "fixture-owner",
            "requester_id": "fixture-owner",
            "session_id": "fixture-session",
            "asset_id": "fixture-voice",
            "asset_name": "reference.wav",
            "consent_id": "fixture-consent",
            "purpose": "movies",
            "reference_sha256": self.digest,
        }
        self.grant = {
            **self.scope,
            "schema": "dreamco.voice_grant.v1",
            "text_sha256": hashlib.sha256(self.script.encode()).hexdigest(),
            "permission_kind": "self",
            "license_review_ref": "synthetic-original",
            "attribution": "Synthetic fixture.",
            "expires_at": 1300,
            "commercial": False,
            "disclosure_required": True,
            "no_impersonation": True,
            "operations": ["generate"],
        }

    def verify(self, **kw):
        grant = kw.pop("grant", self.grant)
        signature = self.key.sign(canonical(grant))
        args = {
            **self.scope,
            "key": self.key.public_key(),
            "operation": "generate",
            "text": self.script,
            "require_commercial": False,
            "now": 1000,
            **kw,
        }
        return verify_voice_grant(grant, signature, **args)

    def test_authorized_grant_exact_digest(self):
        self.assertEqual(
            self.verify(), hashlib.sha256(canonical(self.grant)).hexdigest()
        )

    def test_signed_bad_scope_is_still_denied(self):
        for grant in [
            {**self.grant, "no_impersonation": False},
            {**self.grant, "disclosure_required": False},
            {**self.grant, "expires_at": 99999},
            {**self.grant, "operations": ["share"]},
            {**self.grant, "attribution": ""},
            {**self.grant, "asset_name": "other.wav"},
        ]:
            with self.subTest(grant=grant), self.assertRaises(ConsentPolicyError):
                self.verify(grant=grant)

    def test_wrong_script_session_digest_or_expiry(self):
        for change in [
            {"text": "Unapproved script."},
            {"session_id": "other-session"},
            {"reference_sha256": "0" * 64},
            {"now": 1300},
            {"require_commercial": True},
        ]:
            with self.subTest(change=change), self.assertRaises(ConsentPolicyError):
                self.verify(**change)


if __name__ == "__main__":
    unittest.main()
