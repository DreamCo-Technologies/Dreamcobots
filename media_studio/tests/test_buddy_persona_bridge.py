from __future__ import annotations

import unittest

from dreamco_platform.customization import (
    BuddyProfile,
    CustomMediaIdentity,
    PersonalityProfile,
)
from dreamco_platform.customization.persona import (
    AvatarAppearance,
    CustomBuddyPersona,
    VoicePreferences,
)
from media_studio.integrations.buddy_persona_bridge import (
    BuddyPersonaMediaBridge,
    PersonaMediaError,
)

IDENTITY_ID = "id_" + "a" * 32


class FakeVault:
    def __init__(self):
        self.calls = []

    def load_verified_embeddings(self, identity_id, project_id, device="cpu"):
        self.calls.append((identity_id, project_id, device))
        return {
            "voice_emb": "verified-voice-embedding",
            "face_emb": "verified-face-embedding",
        }


def make_persona(voice_approved=True):
    media = CustomMediaIdentity(
        source_type="adult_owner",
        subject_reference=IDENTITY_ID,
        source_reference_sha256="b" * 64,
        consent_receipt_reference="consent:receipt:1",
        adult_confirmed=True,
        voice_use_approved=voice_approved,
        likeness_use_approved=True,
    )
    profile = BuddyProfile(
        "owner-1",
        "Ari",
        PersonalityProfile({"respect": 1.0}),
        custom_media_identity=media,
    )
    return CustomBuddyPersona(
        "ari-persona", profile, AvatarAppearance(), VoicePreferences()
    )


class BuddyPersonaMediaBridgeTests(unittest.TestCase):
    def test_voice_embedding_requires_loaded_stage1_and_vault_consent(self):
        vault = FakeVault()
        bridge = BuddyPersonaMediaBridge(
            vault, "project-1", {"stage1_loaded": True}, {IDENTITY_ID}
        )
        self.assertEqual(
            bridge.resolve_voice_embedding(make_persona()), "verified-voice-embedding"
        )
        self.assertEqual(vault.calls, [(IDENTITY_ID, "project-1", "cpu")])

    def test_voice_audio_fails_closed_without_waveform_runtime(self):
        bridge = BuddyPersonaMediaBridge(
            FakeVault(),
            "project-1",
            {
                "stage1_loaded": True,
                "capabilities": {
                    "voice_mel_generation": True,
                    "voice_waveform_generation": False,
                },
            },
            {IDENTITY_ID},
        )
        self.assertFalse(bridge.speech_readiness()["ready_to_speak_audio"])
        with self.assertRaisesRegex(PersonaMediaError, "waveform vocoder"):
            bridge.synthesize_voice(make_persona(), "Hello", object())

    def test_face_generation_fails_closed_without_trained_identity_conditioning(self):
        bridge = BuddyPersonaMediaBridge(
            FakeVault(),
            "project-1",
            {
                "stage2_3_loaded": True,
                "capabilities": {"face_identity_conditioning": False},
            },
            {IDENTITY_ID},
        )
        self.assertFalse(
            bridge.avatar_readiness()["ready_for_identity_preserving_generation"]
        )
        with self.assertRaisesRegex(PersonaMediaError, "face-identity conditioning"):
            bridge.generate_identity_avatar(
                make_persona(), "A friendly portrait", object()
            )

    def test_missing_voice_consent_blocks_embedding_lookup(self):
        bridge = BuddyPersonaMediaBridge(
            FakeVault(), "project-1", {"stage1_loaded": True}, {IDENTITY_ID}
        )
        with self.assertRaises(PermissionError):
            bridge.resolve_voice_embedding(make_persona(voice_approved=False))

    def test_unlisted_identity_is_blocked_before_vault_lookup(self):
        vault = FakeVault()
        bridge = BuddyPersonaMediaBridge(
            vault, "project-1", {"stage1_loaded": True}, {"id_" + "c" * 32}
        )
        with self.assertRaisesRegex(PermissionError, "consent grant"):
            bridge.resolve_voice_embedding(make_persona())
        self.assertEqual(vault.calls, [])

    def test_missing_media_identity_blocks_vault_lookup(self):
        profile = BuddyProfile("owner-1", "Ari", PersonalityProfile({"respect": 1.0}))
        persona = CustomBuddyPersona("ari-persona", profile)
        bridge = BuddyPersonaMediaBridge(
            FakeVault(), "project-1", {"stage1_loaded": True}, {IDENTITY_ID}
        )
        with self.assertRaisesRegex(PersonaMediaError, "no enrolled"):
            bridge.resolve_voice_embedding(persona)

    def test_empty_authorized_identity_set_is_rejected(self):
        with self.assertRaises(PermissionError):
            BuddyPersonaMediaBridge(FakeVault(), "project-1", {}, set())


if __name__ == "__main__":
    unittest.main()
