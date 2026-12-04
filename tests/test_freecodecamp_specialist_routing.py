"""Rights-aware FreeCodeCamp reference metadata; never canonical course content."""
from pathlib import Path
import json
import unittest

from buddy.learning.course_track_registry import FORBIDDEN_CANONICAL_TRACK_PARSERS, load_course_lessons

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class FreeCodeCampSpecialistRoutingTests(unittest.TestCase):
    def setUp(self):
        self.registry = load("config/buddy-course-track-registry.json")
        self.complete_path = load("config/freecodecamp-complete-learning-path.json")
        self.catalog = load("buddy/bootcamp/sources/freecodecamp/catalog.json")
        self.transcripts = load("config/authorized-transcripts/manifest.json")
        self.lessons = load_course_lessons()

    def test_freecodecamp_is_optional_reference_metadata_not_a_course_dependency(self):
        source = next(
            row for row in self.registry.get("optional_reference_sources", [])
            if row.get("source_name") == "freeCodeCamp"
        )
        self.assertTrue(source["reference_only"])
        self.assertTrue(source["not_part_of_canonical_taxonomy"])
        self.assertTrue(source["not_a_course_track"])
        self.assertTrue(source["not_a_curriculum_dependency"])
        self.assertFalse(source["learner_visible"])
        self.assertFalse(source["training_allowed"])
        self.assertEqual(source["rights_review_required"], "item_level")
        self.assertTrue({
            "freecodecamp",
            "freecodecamp_video_catalog",
            "freecodecamp_specialist_learning_paths",
            "freecodecamp_metadata_triage",
        }.issubset(FORBIDDEN_CANONICAL_TRACK_PARSERS))

    def test_video_categories_are_retained_as_reference_topics_without_importing_video_lessons(self):
        categories = self.complete_path.get("video_learning_tracks", [])
        self.assertEqual(len(categories), 22)
        inventory = self.complete_path["youtube_video_inventory"]
        self.assertTrue(inventory["reference_only"])
        self.assertTrue(inventory["not_part_of_canonical_taxonomy"])
        self.assertTrue(inventory["not_a_course_track"])
        self.assertTrue(inventory["not_a_curriculum_dependency"])
        self.assertFalse(inventory["training_permission"])
        self.assertFalse(inventory["inventory_complete"])
        self.assertEqual(inventory["inventory_status"], "partial")
        self.assertEqual(self.catalog["inventory_status"], "partial")
        self.assertEqual(self.catalog["video_count"], len(self.catalog["videos"]))
        self.assertEqual(self.catalog["inventory"]["observed_entry_count"], len(self.catalog["videos"]))
        self.assertFalse(any(row.source_video_id for row in self.lessons))
        self.assertFalse(any(row.track_id.startswith("freecodecamp") for row in self.lessons))

    def test_transcript_and_training_rights_remain_fail_closed(self):
        self.assertEqual(self.transcripts.get("transcripts"), [])
        rights = self.transcripts["rights_policy"]
        self.assertFalse(rights["automatic_caption_scraping"])
        self.assertFalse(rights["automatic_transcript_download"])
        self.assertFalse(rights["automatic_model_training"])
        self.assertTrue(rights["source_owner_or_rightsholder_permission_required"])
        self.assertTrue(rights["evaluation_permission_is_separate_from_training_permission"])
        blocked = {str(item).casefold() for item in self.complete_path["rights_and_attribution"]["blocked_default"]}
        self.assertTrue(any("caption scraping" in item for item in blocked))
        self.assertTrue(any("transcript downloads" in item for item in blocked))
        self.assertTrue(any("training corpora" in item for item in blocked))


if __name__ == "__main__":
    unittest.main()
