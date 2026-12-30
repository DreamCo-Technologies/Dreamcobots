from __future__ import annotations

import hashlib
import io
import math
import struct
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from media_studio.core.consent_policy import ConsentPolicyError, ConsentPolicyStore
from media_studio.engines.moss_tts_nano import (
    MossTTSNanoEngine,
    VoiceEngineError,
    require_offline_namespace,
)
from media_studio.rights.signing import LocalHmacSigner
from media_studio.services.consented_voice_clone import ConsentedVoiceClone
from media_studio.services.voice_authorization import canonical


def synthetic_tone(amplitude=4000):
    frames = b"".join(
        struct.pack("<h", int(amplitude * math.sin(2 * math.pi * 220 * i / 16000)))
        for i in range(32000)
    )
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(frames)
    return output.getvalue()


class FixtureEngine:
    model_id = "test-only-original-nonvoice-tone"
    calls = 0

    def synthesize(self, *, text, reference_audio):
        self.calls += 1
        return synthetic_tone(5000)


class ConsentBoundVoiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        self.key = Ed25519PrivateKey.generate()
        self.engine = FixtureEngine()
        self.reference = synthetic_tone()
        self.store = ConsentPolicyStore(
            self.path / "private.db",
            b"x" * 32,
            signer=LocalHmacSigner(b"z" * 32),
            consent_verifier=lambda subject, token, context: (
                subject == "fixture-owner"
                and token == "fixture-consent"
                and context["asset_id"] == "fixture-voice"
            ),
        )
        self.consent_id = self.store.create_self_consent(
            tenant_id="fixture-tenant",
            authenticated_subject_id="fixture-owner",
            asset_id="fixture-voice",
            modality="voice",
            allowed_purposes=["movies"],
            allowed_operations=["enroll", "generate"],
            commercial_permitted=False,
            consent_attestation="fixture-consent",
            ttl_seconds=3600,
            asset_sha256=hashlib.sha256(self.reference).hexdigest(),
            asset_name="reference.wav",
        )
        self.voice = ConsentedVoiceClone(
            self.store, self.engine, grant_key=self.key.public_key()
        )
        self.base = {
            "tenant_id": "fixture-tenant",
            "session_id": "fixture-session",
            "voice_asset_id": "fixture-voice",
            "purpose": "movies",
        }
        self.text = "An original synthetic test tone, not a voice."
        self.grant = {
            "schema": "dreamco.voice_grant.v1",
            "tenant_id": "fixture-tenant",
            "subject_id": "fixture-owner",
            "requester_id": "fixture-owner",
            "session_id": "fixture-session",
            "asset_id": "fixture-voice",
            "asset_name": "reference.wav",
            "consent_id": self.consent_id,
            "purpose": "movies",
            "reference_sha256": hashlib.sha256(self.reference).hexdigest(),
            "text_sha256": hashlib.sha256(self.text.encode()).hexdigest(),
            "permission_kind": "self",
            "license_review_ref": "original-synthetic-tone",
            "attribution": "Original synthetic tone fixture.",
            "expires_at": time.time() + 300,
            "commercial": False,
            "disclosure_required": True,
            "no_impersonation": True,
            "operations": ["enroll", "generate"],
        }

    def tearDown(self):
        self.tmp.cleanup()

    def signature(self, document=None):
        return self.key.sign(canonical(self.grant if document is None else document))

    def enroll(self, **overrides):
        args = {
            **self.base,
            "authenticated_owner_id": "fixture-owner",
            "reference_audio": self.reference,
            "grant": self.grant,
            "grant_signature": self.signature(),
            **overrides,
        }
        return self.voice.enroll_reference(**args)

    def synthesize(self, **overrides):
        args = {
            **self.base,
            "authenticated_requester_id": "fixture-owner",
            "text": self.text,
            "grant": self.grant,
            "grant_signature": self.signature(),
            **overrides,
        }
        return self.voice.synthesize(**args)

    def test_actual_encryption_signed_scope_and_disclosure(self):
        self.enroll()
        result = self.synthesize()
        self.assertEqual(self.engine.calls, 1)
        self.assertFalse(result.neural_clone_verified)
        self.assertFalse(result.production_ready)
        self.assertIn(b"AI-generated synthetic voice", result.speech.audio)
        self.assertIn(b"Original synthetic tone fixture.", result.speech.audio)
        self.assertEqual(
            hashlib.sha256(result.speech.audio).hexdigest(), result.speech.sha256
        )
        self.assertEqual(
            result.reference_sha256, hashlib.sha256(self.reference).hexdigest()
        )
        with wave.open(io.BytesIO(result.speech.audio), "rb") as wav:
            self.assertEqual(wav.getnframes(), 32000)
        with self.store._connect() as db:
            stored = db.execute(
                "SELECT ciphertext FROM media_identity_assets"
            ).fetchone()["ciphertext"]
        self.assertNotIn(self.reference, stored)
        self.assertEqual((self.path / "private.db").stat().st_mode & 0o777, 0o600)
        self.assertTrue(self.store.verify_audit_chain())

    def test_wrong_session_exact_text_and_tampered_grant(self):
        self.enroll()
        for args in (
            {"session_id": "wrong"},
            {"text": "Different script."},
            {"grant": {**self.grant, "license_review_ref": "tampered"}},
        ):
            with self.assertRaises(ConsentPolicyError):
                self.synthesize(**args)
        self.assertEqual(self.engine.calls, 0)

    def test_reference_grant_and_expiry(self):
        with self.assertRaises(ConsentPolicyError):
            self.enroll(reference_audio=synthetic_tone(6000))
        expired = {**self.grant, "expires_at": time.time() - 1}
        with self.assertRaises(ConsentPolicyError):
            self.enroll(grant=expired, grant_signature=self.signature(expired))
        self.assertEqual(self.engine.calls, 0)

    def test_untrusted_key_revoked_and_commercial(self):
        self.enroll()
        other = Ed25519PrivateKey.generate().sign(canonical(self.grant))
        with self.assertRaises(ConsentPolicyError):
            self.synthesize(grant_signature=other)
        with self.assertRaises(ConsentPolicyError):
            self.synthesize(require_commercial=True)
        self.store.revoke(
            tenant_id="fixture-tenant",
            authenticated_actor_id="fixture-owner",
            asset_id="fixture-voice",
        )
        with self.assertRaises(ConsentPolicyError):
            self.synthesize()
        self.assertEqual(self.engine.calls, 0)

    def test_revocation_during_generation_discards_output(self):
        self.enroll()

        def revoke(**_kwargs):
            self.store.revoke(
                tenant_id="fixture-tenant",
                authenticated_actor_id="fixture-owner",
                asset_id="fixture-voice",
            )
            return synthetic_tone(5000)

        self.engine.synthesize = revoke
        with self.assertRaises(ConsentPolicyError):
            self.synthesize()

    def test_real_namespace_check_fails_closed_when_no_proof(self):
        with (
            patch("os.readlink", side_effect=PermissionError()),
            self.assertRaisesRegex(VoiceEngineError, "isolation"),
        ):
            require_offline_namespace()

    def test_no_moss_runtime_claimed(self):
        with (
            patch("shutil.which", return_value=None),
            self.assertRaisesRegex(VoiceEngineError, "not installed"),
        ):
            MossTTSNanoEngine(models_root=self.path)


if __name__ == "__main__":
    unittest.main()
