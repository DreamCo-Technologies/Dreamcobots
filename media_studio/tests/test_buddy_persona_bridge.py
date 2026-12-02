from __future__ import annotations

import unittest

from dreamco_platform.customization import BuddyProfile, CustomMediaIdentity, PersonalityProfile
from dreamco_platform.customization.persona import AvatarAppearance, CustomBuddyPersona, VoicePreferences
from integrations.buddy_persona_bridge import BuddyPersonaMediaBridge, PersonaMediaError


class FakeVault:
    def __init__(self):
        self.calls = []

    def load_verified_embeddings(self, identity_id, project_id, device="cpu"):
        self.calls.append((identity_id, project_id, device))
        return {"voice_emb": "verified-voice-embedding", "face_emb": "verified-face-embedding"}


def persona():
    media = CustomMediaIdentity(
        source_type="adult_owner",
        subject_reference="id_" + "a" * 32,
        source_reference_sha256="b" * 64,
        consent_receipt_reference="consent:receipt:1",
        adult_confirmed=True,
        voice_use_approved=True,
        likeness_use_approved=True,
    )
    profile = BuddyProfile("owner-1", "Ari", PersonalityProfile({"respect": 1.0}), custom_media_identity=media)
    return CustomBuddyPersona("ari-persona", profile, AvatarAppearance(), VoicePreferences())


class BuddyPersonaMediaBridgeTests(unittest.TestCase):
    def test_voice_embedding_requires_loaded_stage1_and_vault_consent(self):
        vault = FakeVault()
        bridge = BuddyPersonaMediaBridge(vault, "project-1", {
            "stage1_loaded": True, "capabilities": {"voice_waveform_generation": False}
        })
        self.assertEqual(bridge.resolve_voice_embedding(persona()), "verified-voice-embedding")
        self.assertEqual(vault.calls, [("id_" + "a" * 32, "project-1", "cpu")])

    def test_voice_audio_fails_closed_without_waveform_runtime(self):
        bridge = BuddyPersonaMediaBridge(FakeVault(), "project-1", {
            "stage1_loaded": True, "capabilities": {"voice_mel_generation": True, "voice_waveform_generation": False}
        })
        self.assertFalse(bridge.speech_readiness()["ready_to_speak_audio"])
        with self.assertRaisesRegex(PersonaMediaError, "waveform vocoder"):
            bridge.synthesize_voice(persona(), "Hello", object())

    def test_face_generation_fails_closed_without_trained_identity_conditioning(self):
        bridge = BuddyPersonaMediaBridge(FakeVault(), "project-1", {
            "stage2_3_loaded": True, "capabilities": {"face_identity_conditioning": False}
        })
        self.assertFalse(bridge.avatar_readiness()["ready_for_identity_preserving_generation"])
        with self.assertRaisesRegex(PersonaMediaError, "face-identity conditioning"):
            bridge.generate_identity_avatar(persona(), "A friendly portrait", object())

    def test_missing_voice_consent_blocks_embedding_lookup(self):
        p = persona()
        p.profile.custom_media_identity.voice_use_approved = False
        bridge = BuddyPersonaMediaBridge(FakeVault(), "project-1", {"stage1_loaded": True})
        with self.assertRaises(PermissionError):
            bridge.resolve_voice_embedding(p)

    def test_missing_media_identity_blocks_vault_lookup(self):
        profile = BuddyProfile("owner-1", "Ari", PersonalityProfile({"respect": 1.0}))
        p = CustomBuddyPersona("ari-persona", profile)
        bridge = BuddyPersonaMediaBridge(FakeVault(), "project-1", {"stage1_loaded": True})
        with self.assertRaisesRegex(PersonaMediaError, "no enrolled"):
            bridge.resolve_voice_embedding(p)


if __name__ == "__main__":
    unittest.main()
