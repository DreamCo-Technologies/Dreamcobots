from __future__ import annotations

import unittest

from dreamco_platform.customization import (
    BuddyProfile,
    CulturalContext,
    PersonalityProfile,
)
from dreamco_platform.customization.persona import (
    AvatarAppearance,
    CustomBuddyPersona,
    VoicePreferences,
)


class CustomizationProfilePersonaTests(unittest.TestCase):
    def test_customization_profile_preserves_user_authored_open_worldview(self):
        context = CulturalContext(
            self_described_race_ethnicity=("mixed and self-described",),
            religion_or_worldview="A worldview not in any starter list",
            languages=("English", "Yoruba"),
        )
        profile = BuddyProfile(
            "owner-1",
            "Ari",
            PersonalityProfile({"warmth": 0.8}),
            cultural_context=context,
        )
        payload = profile.to_public_dict()
        self.assertEqual(
            payload["cultural_context"]["religion_or_worldview"],
            "A worldview not in any starter list",
        )
        self.assertFalse(payload["cultural_context"]["identity_inference"])

    def test_customization_profile_rejects_disabled_no_assumption_guard(self):
        with self.assertRaises(ValueError):
            CulturalContext(avoid_assumptions=False).validate()

    def test_custom_avatar_appearance_is_independent_from_identity_label(self):
        profile = BuddyProfile(
            "owner-1",
            "Mika",
            PersonalityProfile({"warmth": 0.4}),
            cultural_context=CulturalContext(
                self_described_race_ethnicity=("user-defined",)
            ),
        )
        persona = CustomBuddyPersona(
            "mika-main",
            profile,
            AvatarAppearance(skin_tone="#70452f", hair_style="braids"),
            VoicePreferences(voice_preset_id=profile.voice_preset_id, language="en-US"),
        )
        data = persona.to_dict()
        self.assertEqual(data["avatar"]["skin_tone"], "#70452f")
        self.assertFalse(data["avatar"]["identity_to_appearance_inference"])
        self.assertEqual(data["voice"]["language"], "en-US")


if __name__ == "__main__":
    unittest.main()
