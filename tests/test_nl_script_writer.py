from __future__ import annotations

import pytest

from buddy.media.nl_script_writer import (
    NaturalLanguageBriefError,
    NaturalLanguageScriptWriter,
)
from media_studio.services.storyboard_planner import (
    StoryboardBackendUnavailable,
    StoryboardPlanner,
)


def valid_storyboard():
    return {
        "title": "Country Commercial",
        "logline": "A warm, original local brand story.",
        "script": "Made with care, made to last.",
        "lyrics": "Under wide skies, we make it right.",
        "scenes": [{
            "scene_id": "scene-1",
            "duration_seconds": 30,
            "location": "Open country road",
            "visual_description": "Golden-hour fields and a pickup truck.",
            "shots": [{
                "shot_id": "shot-1",
                "duration_seconds": 30,
                "framing": "wide",
                "camera_motion": "slow tracking",
                "visual_action": "A truck travels along a country road.",
                "dialogue": "Made with care, made to last.",
                "audio_cues": ["original country guitar"],
                "captions": "Made with care, made to last.",
            }],
        }],
        "music_cues": ["original country guitar"],
        "production_notes": ["Use only selected and rights-cleared assets."],
    }


class FakeProvider:
    def __init__(self):
        self.prompt = None

    def create_storyboard(self, *, prompt, schema_version):
        self.prompt = prompt
        return valid_storyboard()


def test_one_sentence_becomes_valid_storyboard_and_original_lyrics():
    provider = FakeProvider()
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(provider))
    result = writer.plan("Make a 30-second country commercial with an original song.")

    assert result.duration_seconds == 30
    assert result.production_type == "commercial"
    assert result.music_genre == "country"
    assert result.storyboard.lyrics == "Under wide skies, we make it right."
    assert result.to_dict()["status"] == "planned_not_rendered"
    assert "lyrics" in provider.prompt


def test_identity_is_never_inferred_from_a_person_name_in_the_prompt():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    result = writer.plan("Make a 30-second commercial using my brother's voice.")

    assert result.trusted_asset_ids == ()
    assert result.to_dict()["cast_bindings"] == []


def test_only_trusted_asset_ids_are_forwarded_as_cast_bindings():
    provider = FakeProvider()
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(provider))
    result = writer.plan(
        "Make a 30-second country commercial.",
        trusted_asset_ids=("consented-voice-asset-7",),
    )

    assert result.trusted_asset_ids == ("consented-voice-asset-7",)
    assert "consented-voice-asset-7" in provider.prompt
    assert result.to_dict()["cast_bindings"][0]["authorization"] == "must_be_reverified_before_render"


def test_explicit_duration_overrides_duration_in_sentence():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    result = writer.plan("Make a 30-second commercial.", duration_seconds=45)
    assert result.duration_seconds == 45


@pytest.mark.parametrize("brief", ["", "   ", None])
def test_empty_brief_is_rejected(brief):
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    with pytest.raises(NaturalLanguageBriefError):
        writer.plan(brief)


def test_missing_provider_fails_closed():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(None))
    with pytest.raises(StoryboardBackendUnavailable):
        writer.plan("Make a 30-second commercial.")


def test_invalid_runtime_is_rejected():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    with pytest.raises(NaturalLanguageBriefError):
        writer.plan("Make a commercial.", duration_seconds=0)



def test_short_ad_phrase_is_classified_as_commercial():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    result = writer.plan("Make a 30-second ad with an original country jingle.")
    assert result.production_type == "commercial"


def test_duration_parser_handles_supported_spacing_without_unbounded_whitespace_regex():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    assert writer.plan("Make a 30-second commercial.").duration_seconds == 30
    assert writer.plan("Make a 45 seconds commercial.").duration_seconds == 45
    assert writer.plan("Make a 60 - second commercial.").duration_seconds == 60


def test_duration_parser_does_not_treat_excessive_whitespace_as_a_duration_token():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    brief = "Make a 30" + (" " * 10000) + "seconds commercial."
    assert writer.plan(brief).duration_seconds == writer.DEFAULT_DURATION_SECONDS
