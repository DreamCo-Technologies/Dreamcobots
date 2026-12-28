import unittest

from media_studio.services.storyboard_planner import (
    SCHEMA_VERSION,
    StoryboardBackendUnavailable,
    StoryboardError,
    StoryboardPlanner,
)


def valid_plan():
    return {
        "title": "Launch Film",
        "logline": "A founder introduces a new idea.",
        "script": "Welcome to the future.",
        "lyrics": "An original song for this launch.",
        "scenes": [{
            "scene_id": "scene-1",
            "duration_seconds": 30,
            "location": "Studio",
            "visual_description": "A clean, warmly lit studio.",
            "shots": [{
                "shot_id": "shot-1",
                "duration_seconds": 30,
                "framing": "medium",
                "camera_motion": "slow push-in",
                "visual_action": "The presenter speaks to camera.",
                "dialogue": "Welcome to the future.",
                "audio_cues": ["soft original music"],
                "captions": "Welcome to the future.",
            }],
        }],
        "music_cues": ["original ambient bed"],
        "production_notes": ["Use approved brand assets only."],
    }


class FakeProvider:
    def __init__(self, result=None, error=None):
        self.result = result if result is not None else valid_plan()
        self.error = error
        self.calls = []

    def create_storyboard(self, *, prompt, schema_version, provider_context=None):
        self.calls.append((prompt, schema_version))
        if self.error:
            raise self.error
        return self.result


class StoryboardPlannerTests(unittest.TestCase):
    def test_provider_output_is_validated_and_typed(self):
        provider = FakeProvider()
        result = StoryboardPlanner(provider).plan(
            title="Launch Film", brief="Create a 30 second product intro.",
            production_type="commercial", target_platform="youtube",
            duration_seconds=30, approved_asset_ids=("brand-logo-1",),
        )
        self.assertEqual(result.schema_version, SCHEMA_VERSION)
        self.assertEqual(result.total_duration_seconds, 30)
        self.assertEqual(result.scenes[0].shots[0].shot_id, "shot-1")
        self.assertEqual(result.lyrics, "An original song for this launch.")
        self.assertIn("lyrics", provider.calls[0][0])
        self.assertEqual(provider.calls[0][1], SCHEMA_VERSION)
        self.assertIn("brand-logo-1", provider.calls[0][0])

    def test_missing_provider_fails_closed(self):
        with self.assertRaises(StoryboardBackendUnavailable):
            StoryboardPlanner(None).plan(
                title="x", brief="y", production_type="youtube_video",
                target_platform="youtube", duration_seconds=30,
            )

    def test_provider_exception_is_not_reported_as_success(self):
        with self.assertRaises(StoryboardBackendUnavailable):
            StoryboardPlanner(FakeProvider(error=RuntimeError("offline"))).plan(
                title="x", brief="y", production_type="youtube_video",
                target_platform="youtube", duration_seconds=30,
            )

    def test_non_object_response_rejected(self):
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate([], title="x", duration_seconds=30)

    def test_duplicate_scene_ids_rejected(self):
        raw = valid_plan()
        raw["scenes"].append(raw["scenes"][0])
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate(raw, title="x", duration_seconds=60)

    def test_duplicate_shot_ids_rejected(self):
        raw = valid_plan()
        raw["scenes"][0]["shots"].append(dict(raw["scenes"][0]["shots"][0]))
        raw["scenes"][0]["duration_seconds"] = 60
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate(raw, title="x", duration_seconds=60)

    def test_shot_duration_must_match_scene(self):
        raw = valid_plan()
        raw["scenes"][0]["shots"][0]["duration_seconds"] = 12
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate(raw, title="x", duration_seconds=30)

    def test_scene_duration_must_match_requested_runtime(self):
        raw = valid_plan()
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate(raw, title="x", duration_seconds=120)

    def test_scene_count_is_bounded(self):
        raw = valid_plan()
        raw["scenes"] = raw["scenes"] * 81
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate(raw, title="x", duration_seconds=2430)

    def test_text_limits_are_enforced(self):
        raw = valid_plan()
        raw["scenes"][0]["visual_description"] = "x" * 1501
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate(raw, title="x", duration_seconds=30)

    def test_asset_ids_must_be_explicitly_typed(self):
        with self.assertRaises(StoryboardError):
            StoryboardPlanner(FakeProvider()).plan(
                title="x", brief="y", production_type="youtube_video",
                target_platform="youtube", duration_seconds=30,
                approved_asset_ids=["asset-id"],
            )


    def test_optional_lyrics_are_bounded(self):
        raw = valid_plan()
        raw["lyrics"] = "x" * 12001
        with self.assertRaises(StoryboardError):
            StoryboardPlanner._validate(raw, title="x", duration_seconds=30)


if __name__ == "__main__":
    unittest.main()
