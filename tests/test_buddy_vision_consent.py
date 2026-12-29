from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from buddy.vision.consent import CanonicalConsentReceiptVerifier
from buddy.vision.contracts import VisualSession

_DEFAULT_CLAIMS = object()


class CanonicalConsentReceiptVerifierTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
        self.session = VisualSession(
            session_id="session-1",
            tenant_id="tenant-1",
            owner_id="owner-1",
            purpose="visual task assistance",
            modalities=frozenset({"still_image", "live_camera"}),
            consent_receipt_id="receipt-1",
            expires_at=self.now + timedelta(minutes=5),
            status="active",
            capture_indicator_visible=True,
        )
        self.claims = {
            "receipt_id": "receipt-1",
            "tenant_id": "tenant-1",
            "owner_id": "owner-1",
            "purpose": "visual task assistance",
            "modalities": ["still_image", "live_camera", "screen"],
            "expires_at": self.now + timedelta(minutes=10),
            "status": "active",
            "revoked_at": None,
        }

    def verifier(self, claims=_DEFAULT_CLAIMS):
        supplied = self.claims if claims is _DEFAULT_CLAIMS else claims
        seen = []
        verifier = CanonicalConsentReceiptVerifier(
            lambda receipt_id: seen.append(receipt_id) or supplied,
            clock=lambda: self.now,
        )
        return verifier, seen

    def test_accepts_exact_active_receipt_with_session_bound_to_grant(self):
        verifier, seen = self.verifier()
        self.assertTrue(verifier(self.session))
        self.assertEqual(seen, ["receipt-1"])

    def test_rejects_tenant_owner_purpose_and_receipt_mismatch(self):
        for key, value in (
            ("tenant_id", "other-tenant"),
            ("owner_id", "other-owner"),
            ("purpose", "different-purpose"),
            ("receipt_id", "other-receipt"),
        ):
            claims = dict(self.claims)
            claims[key] = value
            with self.subTest(key=key):
                verifier, _ = self.verifier(claims)
                self.assertFalse(verifier(self.session))

    def test_rejects_missing_modality_expired_or_revoked_receipt(self):
        cases = []
        missing_modality = dict(self.claims)
        missing_modality["modalities"] = ["still_image"]
        cases.append(missing_modality)
        expired = dict(self.claims)
        expired["expires_at"] = self.now - timedelta(seconds=1)
        cases.append(expired)
        revoked = dict(self.claims)
        revoked["revoked_at"] = self.now.isoformat()
        cases.append(revoked)
        inactive = dict(self.claims)
        inactive["status"] = "revoked"
        cases.append(inactive)
        for claims in cases:
            with self.subTest(claims=claims):
                verifier, _ = self.verifier(claims)
                self.assertFalse(verifier(self.session))

    def test_session_cannot_outlive_receipt(self):
        claims = dict(self.claims)
        claims["expires_at"] = self.now + timedelta(minutes=2)
        verifier, _ = self.verifier(claims)
        self.assertFalse(verifier(self.session))

    def test_unavailable_authority_naive_or_expired_session_are_rejected(self):
        def unavailable(_receipt_id):
            raise RuntimeError("authority unavailable")

        verifier = CanonicalConsentReceiptVerifier(unavailable, clock=lambda: self.now)
        self.assertFalse(verifier(self.session))
        verifier, _ = self.verifier()
        self.assertFalse(
            verifier(
                replace(
                    self.session,
                    expires_at=self.session.expires_at.replace(tzinfo=None),
                )
            )
        )
        self.assertFalse(
            verifier(replace(self.session, expires_at=self.now - timedelta(seconds=1)))
        )

    def test_missing_or_malformed_claims_fail_closed(self):
        for claims in (None, {}, {**self.claims, "expires_at": "not-a-date"}):
            with self.subTest(claims=claims):
                verifier, _ = self.verifier(claims)
                self.assertFalse(verifier(self.session))


if __name__ == "__main__":
    unittest.main()
