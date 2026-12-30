from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from dreamco_platform.customization import (
    BuddyProfile,
    CulturalContext,
    PersonalityProfile,
)
from dreamco_platform.customization.persona import (
    AvatarAppearance,
    CustomBuddyPersona,
    PersonaRegistry,
    VoicePreferences,
)


def make_persona(
    persona_id: str, name: str, owner: str = "owner-1"
) -> CustomBuddyPersona:
    profile = BuddyProfile(
        owner_user_id=owner,
        label=name,
        personality=PersonalityProfile({"warmth": 0.9, "respect": 1.0}),
        cultural_context=CulturalContext(
            self_described_race_ethnicity=("user-described identity",),
            religion_or_worldview="User-defined worldview",
        ),
    )
    return CustomBuddyPersona(
        persona_id=persona_id,
        profile=profile,
        avatar=AvatarAppearance(
            visual_style="3D animated",
            skin_tone="deep brown",
            hair_style="locs",
            clothing="custom blue jacket",
            cultural_attire="user-selected ceremonial clothing",
        ),
        voice=VoicePreferences(
            language="en-US",
            regional_voice_notes="User-selected regional pronunciation; do not imitate a protected group.",
            voice_preset_id=profile.voice_preset_id,
            speaking_rate=1.1,
            pronunciation_guide={"DreamCo": "Dream Co"},
        ),
    )


class CustomBuddyPersonaTests(unittest.TestCase):
    def test_multiple_named_personas_can_have_independent_identity_avatar_and_voice(
        self,
    ):
        registry = PersonaRegistry()
        first = make_persona("buddy-one", "Ari")
        second = make_persona("buddy-two", "Mika")
        registry.add(first)
        registry.add(second)
        profiles = registry.list_for_owner("owner-1")
        self.assertEqual({p["display_name"] for p in profiles}, {"Ari", "Mika"})
        self.assertEqual(
            registry.get("owner-1", "buddy-one").avatar.skin_tone, "deep brown"
        )
        self.assertEqual(registry.get("owner-1", "buddy-two").voice.language, "en-US")

    def test_identity_does_not_derive_avatar_appearance(self):
        persona = make_persona("buddy-one", "Ari")
        payload = persona.to_dict()
        self.assertEqual(
            payload["profile"]["cultural_context"]["self_described_race_ethnicity"],
            ["user-described identity"],
        )
        self.assertEqual(payload["avatar"]["skin_tone"], "deep brown")
        self.assertFalse(payload["avatar"]["identity_to_appearance_inference"])

    def test_voice_preferences_are_passed_to_real_speech_adapter(self):
        persona = make_persona("buddy-one", "Ari")

        class Adapter:
            def __init__(self):
                self.calls = []

            def synthesize(self, text, *, voice):
                self.calls.append((text, voice))
                return {"provider_result": "audio-reference-123"}

        adapter = Adapter()
        result = PersonaRegistry.speak(persona, "Hello, I am Ari.", adapter)
        self.assertEqual(result, {"provider_result": "audio-reference-123"})
        self.assertEqual(adapter.calls[0][1]["language"], "en-US")
        self.assertEqual(
            adapter.calls[0][1]["pronunciation_guide"]["DreamCo"], "Dream Co"
        )

    def test_voice_cloning_is_not_implicitly_authorized(self):
        payload = make_persona("buddy-one", "Ari").to_dict()
        self.assertFalse(payload["voice"]["voice_cloning_authorized"])

    def test_invalid_speech_controls_fail_closed(self):
        persona = make_persona("buddy-one", "Ari")
        bad = CustomBuddyPersona(
            persona_id="buddy-bad",
            profile=persona.profile,
            avatar=persona.avatar,
            voice=VoicePreferences(speaking_rate=4.0),
        )
        with self.assertRaisesRegex(ValueError, "speaking_rate"):
            bad.validate()

    def test_persona_persistence_is_owner_scoped_and_valid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = PersonaRegistry(Path(tmp))
            persona = make_persona("buddy-one", "Ari")
            registry.add(persona)
            path = registry.save("owner-1", "buddy-one")
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["display_name"], "Ari")
            self.assertTrue(path.is_file())

    def test_persona_cannot_be_read_by_another_owner(self):
        registry = PersonaRegistry()
        registry.add(make_persona("buddy-one", "Ari", owner="owner-1"))
        with self.assertRaises(KeyError):
            registry.get("owner-2", "buddy-one")


if __name__ == "__main__":
    unittest.main()
