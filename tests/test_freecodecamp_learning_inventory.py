from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from buddy.learning.course_track_registry import load_course_lessons
from tools.sync_freecodecamp_learning_inventory import build_payloads


class FreeCodeCampLearningInventoryTests(unittest.TestCase):
    def test_course_queue_counts_match_the_catalog_and_registry(self):
        learning, policy = build_payloads()
        self.assertEqual(
            learning["youtube_video_inventory"]["observed_video_count"],
            learning["youtube_video_inventory"]["expected_entry_count"]
            or learning["youtube_video_inventory"]["observed_video_count"],
        )
        root = Path(__file__).resolve().parents[1]
        registry = json.loads(
            (root / "config/buddy-course-track-registry.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            policy["study_assets"]["course_track_count"], len(registry["tracks"])
        )
        stored_policy = json.loads(
            (root / "config/buddy-continuous-study-policy.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            stored_policy["study_assets"]["course_lesson_count"],
            policy["study_assets"]["course_lesson_count"],
        )
        self.assertGreater(
            policy["study_assets"]["course_lesson_count"],
            learning["youtube_video_inventory"]["observed_video_count"],
        )
        self.assertIn(
            learning["youtube_video_inventory"]["inventory_status"],
            {"complete", "partial"},
        )

    def test_google_systems_engineering_backlog_is_counted_in_course_assets(self):
        _, policy = build_payloads()
        root = Path(__file__).resolve().parents[1]
        registry = json.loads(
            (root / "config/buddy-course-track-registry.json").read_text(
                encoding="utf-8"
            )
        )
        google = next(
            row
            for row in registry["tracks"]
            if row["id"] == "google-systems-engineering"
        )
        self.assertEqual(google["parser"], "google_bootcamp")
        self.assertFalse(google["learner_visible"])
        self.assertEqual(
            policy["study_assets"]["course_track_count"], len(registry["tracks"])
        )
        self.assertEqual(
            policy["study_assets"]["course_lesson_count"],
            len(load_course_lessons(root)),
        )
        self.assertIn(
            "15 DreamCo-authored Google Systems Engineering GCAP module drafts",
            policy["study_assets"]["course_track_rule"],
        )

    def test_biomedical_genomics_track_is_included_in_study_inventory(self):
        _, policy = build_payloads()
        root = Path(__file__).resolve().parents[1]
        registry = json.loads(
            (root / "config/buddy-course-track-registry.json").read_text(
                encoding="utf-8"
            )
        )
        track_ids = {row["id"] for row in registry["tracks"]}
        self.assertIn("biomedical-genomics", track_ids)
        lessons = load_course_lessons(root)
        self.assertEqual(policy["study_assets"]["course_lesson_count"], len(lessons))
        self.assertGreaterEqual(policy["study_assets"]["course_lesson_count"], 4755)

    def test_global_programming_language_planning_inventory_is_not_training_evidence(
        self,
    ):
        _, policy = build_payloads()
        root = Path(__file__).resolve().parents[1]
        registry = json.loads(
            (root / "config/buddy-course-track-registry.json").read_text(
                encoding="utf-8"
            )
        )
        track = next(
            row
            for row in registry["tracks"]
            if row["id"] == "global-programming-languages"
        )
        self.assertFalse(track["learner_visible"])
        self.assertEqual(
            track["training_eligibility"],
            "not_eligible_pending_separate_training_review",
        )
        self.assertIn(
            "draft planning units only", policy["study_assets"]["course_track_rule"]
        )
        self.assertIn(
            "not learner-visible, execution-authorized, mastered, or training-eligible",
            policy["study_assets"]["course_track_rule"],
        )

    def test_partial_inventory_never_claims_complete(self):
        learning, _ = build_payloads()
        if learning["youtube_video_inventory"]["expected_entry_count"] is None:
            self.assertFalse(learning["youtube_video_inventory"]["inventory_complete"])
            self.assertEqual(
                learning["youtube_video_inventory"]["inventory_status"], "partial"
            )

    def test_cli_imports_repository_packages_when_run_from_tools_path(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [
                sys.executable,
                "tools/sync_freecodecamp_learning_inventory.py",
                "--check",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
