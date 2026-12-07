from __future__ import annotations

import json

import pytest

from buddy.media.nl_script_writer import (
    NaturalLanguageBriefError,
    NaturalLanguageScriptWriter,
)
from media_studio.services.creator_pipeline import PRODUCTION_TYPES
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

    def create_storyboard(self, *, prompt, schema_version, provider_context=None):
        self.prompt = prompt
        marker = "Input context JSON follows:\\n"
        if marker not in prompt:
            raise AssertionError("planner prompt is missing its bounded JSON context")
        context = json.loads(prompt.split(marker, 1)[1])
        duration = context["duration_seconds"]
        plan = valid_storyboard()
        plan["scenes"][0]["duration_seconds"] = duration
        plan["scenes"][0]["shots"][0]["duration_seconds"] = duration
        return plan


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

@pytest.mark.parametrize("production_type", sorted(PRODUCTION_TYPES))
def test_every_canonical_production_type_can_be_planned(production_type):
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    result = writer.plan(
        "Create an original production package.",
        production_type=production_type,
    )
    assert result.production_type == production_type


@pytest.mark.parametrize("brief, expected", [
    ("Make a 30-second song.", "music"),
    ("Make a 30-second music video.", "music_video"),
    ("Make a 30-second feature film.", "feature_film"),
    ("Make a 30-second short film.", "short_film"),
    ("Make a 30-second movie trailer.", "trailer"),
    ("Make a 30-second animated short.", "animation"),
    ("Make a 30-second radio spot.", "radio_spot"),
    ("Make a 30-second jingle.", "jingle"),
    ("Make a 30-second sound effect.", "sound_effect"),
    ("Make a 30-second voiceover.", "voiceover"),
    ("Make a 30-second audiobook.", "audiobook"),
    ("Make a 30-second livestream.", "livestream"),
    ("Make a 30-second social ad.", "social_ad"),
    ("Make a 30-second explainer.", "explainer"),
    ("Make a 30-second tutorial.", "tutorial"),
    ("Make a 30-second YouTube video.", "youtube_video"),
    ("Make a 30-second TikTok.", "short_video"),
    ("Make a 30-second country commercial.", "commercial"),
    ("Make a 30-second podcast.", "podcast"),
])
def test_natural_language_classifies_creator_formats(brief, expected):
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    assert writer.plan(brief).production_type == expected


def test_natural_language_accepts_open_ended_music_genres():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    result = writer.plan("Make a 30-second neo-soul song.")
    assert result.production_type == "music"
    assert result.music_genre == "neo-soul"


def test_explicit_custom_music_genre_is_preserved():
    writer = NaturalLanguageScriptWriter(StoryboardPlanner(FakeProvider()))
    result = writer.plan(
        "Make an original song.",
        production_type="music",
        music_genre="ambient folk trap fusion",
    )
    assert result.music_genre == "ambient folk trap fusion"
