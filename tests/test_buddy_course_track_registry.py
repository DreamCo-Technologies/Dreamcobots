from __future__ import annotations

import unittest

from buddy.learning.course_track_registry import (
    load_course_lessons,
    plan_next_for_division,
    resources_for_division,
    resources_for_masterbot,
    _rows,
)
from buddy.learning.study_resource_scheduler import Capability


class BuddyCourseTrackRegistryTests(unittest.TestCase):
    def test_only_dreamco_governed_tracks_are_exposed_as_course_lessons(self):
        lessons = load_course_lessons()
        from pathlib import Path
        import json
        root = Path(__file__).resolve().parents[1]
        def load(path):
            return json.loads((root / path).read_text(encoding="utf-8"))
        tol = load("config/buddy-tolkien-study-track.json")
        tok = load("config/buddy-tokenizer-training-curriculum.json")
        cpu = load("config/buddy-25m-cpu-llm-course.json")
        onet = load("config/buddy-onet-content-model-curriculum.json")
        google = load("registry/google_bootcamp_track.json")
        library_ecosystems = load("config/library_ecosystems.json")
        library_seed_catalog = load("data/buddy-library-seed-catalog.json")
        workforce = load("config/buddy-workforce-entrepreneurship-bootcamp.json")
        benchmark_index = load("config/buddy-benchmark-index.json")
        benchmark_tasks = load("config/buddy-benchmark-task-registry.json")
        robotics = load("config/buddy-robotics-track.json")
        division_specialist_count = sum(lesson.track_id == "dreamco-division-specialist" for lesson in lessons)
        from buddy.learning.universal_library_registry import load_approved_guides
        approved_library_guide_count = len(load_approved_guides(root))
        onet_task_index_path = root / "data/onet/onet-task-index.json"
        onet_task_count = 0
        if onet_task_index_path.is_file():
            onet_task_index = load("data/onet/onet-task-index.json")
            if onet_task_index.get("inventory", {}).get("complete") is True:
                onet_task_count = len(onet_task_index.get("tasks", []))
        expected_count = (
            len(tol["curriculum"]) + len(tol["extended_study_path"])
            + len(tok["lessons"]) + len(cpu["modules"])
            + len(onet["subject_inventory"]) + onet_task_count
            + len(google["modules"])
            + len(library_ecosystems["ecosystems"])
            + len(library_seed_catalog["candidates"]) + approved_library_guide_count
            + sum(len(path["subjects"]) for path in workforce["training_paths"])
            + len(benchmark_index["programs"]) + len(benchmark_tasks["tasks"])
            + division_specialist_count + len(robotics["capabilities"])
        )
        self.assertEqual(len(lessons), expected_count)
        expected = {
            "tolkien", "tokenizer", "cpu-first-llm", "onet",
            "google-systems-engineering", "universal-software-libraries",
            "workforce-entrepreneurship", "benchmark-guides",
            "dreamco-division-specialist", "robotics-embodied",
        }
        self.assertEqual({lesson.track_id for lesson in lessons}, expected)
        self.assertEqual(len({lesson.resource_id for lesson in lessons}), len(lessons))
        self.assertEqual(len({(lesson.track_id, lesson.lesson_id) for lesson in lessons}), len(lessons))

    def test_google_systems_engineering_modules_are_registered_as_owner_review_backlog(self):
        lessons = [
            lesson for lesson in load_course_lessons()
            if lesson.track_id == "google-systems-engineering"
        ]
        self.assertEqual(len(lessons), 15)
        self.assertEqual([lesson.lesson_id for lesson in lessons],
                         [f"GCAP-{index:03d}" for index in range(1, 16)])
        self.assertTrue(all(lesson.content_status == "authoring_backlog" for lesson in lessons))
        self.assertTrue(all(lesson.review_status == "review_required" for lesson in lessons))
        self.assertTrue(all(not lesson.learner_visible for lesson in lessons))
        self.assertTrue(all(not lesson.source_url for lesson in lessons))
        self.assertTrue(all(
            lesson.training_eligibility ==
            "not_eligible_pending_separate_source_rights_and_training_review"
            for lesson in lessons
        ))

    def test_every_canonical_division_receives_its_own_internal_curriculum(self):
        from pathlib import Path
        import json
        root = Path(__file__).resolve().parents[1]
        crosswalk = json.loads((root / "config/generated/masterbot-55-domain-crosswalk.json").read_text(encoding="utf-8"))
        lessons = load_course_lessons()
        for row in crosswalk["domains"]:
            division = row["domain_name"]
            with self.subTest(division=division):
                specialist = [
                    lesson for lesson in lessons
                    if lesson.track_id == "dreamco-division-specialist"
                    and division in lesson.division_targets
                ]
                self.assertEqual(len(specialist), 6)
                resources = resources_for_division(division)
                self.assertTrue(all(resource.url == "" for resource in resources))
                self.assertTrue(all(
                    lesson.learner_visible and not lesson.source_url
                    for lesson in specialist
                ))

    def test_every_masterbot_lane_receives_only_its_approved_internal_queue(self):
        from pathlib import Path
        import json
        root = Path(__file__).resolve().parents[1]
        registry = json.loads((root / "config/masterbot-65-registry.json").read_text(encoding="utf-8"))
        lessons = load_course_lessons()
        for row in registry["divisions"]:
            expected = sum(
                lesson.content_status == "authored"
                and lesson.learner_visible
                and not lesson.source_url
                and (not lesson.masterbot_targets or row["name"] in lesson.masterbot_targets)
                for lesson in lessons
            )
            with self.subTest(masterbot=row["name"]):
                self.assertEqual(len(resources_for_masterbot(row["name"])), expected)


    def test_onet_worker_requirement_subjects_have_search_aliases(self):
        lessons = [lesson for lesson in load_course_lessons() if lesson.track_id == "onet"]
        matches = [lesson for lesson in lessons if "worker requirements" in lesson.capability_tags]
        self.assertTrue(matches)
        self.assertTrue(any("education" in lesson.title.casefold() for lesson in matches))
        self.assertTrue(any("licensing" in lesson.title.casefold() for lesson in matches))


    def test_external_source_catalogs_are_optional_references_not_course_tracks(self):
        from pathlib import Path
        import json
        root = Path(__file__).resolve().parents[1]
        registry = json.loads((root / "config/buddy-course-track-registry.json").read_text(encoding="utf-8"))
        references = registry.get("optional_reference_sources", [])
        self.assertEqual({row["source_name"] for row in references}, {"Hugging Face", "freeCodeCamp"})
        self.assertTrue(all(row.get("reference_only") is True for row in references))
        self.assertTrue(all(row.get("not_part_of_canonical_taxonomy") is True for row in references))
        self.assertTrue(all(row.get("not_a_course_track") is True for row in references))
        self.assertTrue(all(row.get("not_a_curriculum_dependency") is True for row in references))
        self.assertTrue(all(row.get("learner_visible") is False for row in references))
        self.assertTrue(all(row.get("training_allowed") is False for row in references))
        self.assertTrue(all("category" not in row and "parser" not in row for row in references))
        external_ids = {
            "hugging-face", "freecodecamp", "huggingface-full",
            "freecodecamp-video-catalog", "freecodecamp-specialist-learning-paths",
            "freecodecamp-metadata-triage",
        }
        self.assertFalse(external_ids.intersection({track["id"] for track in registry["tracks"]}))
        self.assertFalse(external_ids.intersection({lesson.track_id for lesson in load_course_lessons()}))

    def test_course_scheduler_queues_division_lesson_with_exercises_and_retraining(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        plan = plan_next_for_division(
            "DreamAIInfra",
            [Capability("workflow planning", "planning_and_orchestration", score=0.1, failed_benchmarks=2)],
            root,
        )
        self.assertIsNotNone(plan)
        self.assertEqual(plan["track_id"], "dreamco-division-specialist")
        self.assertEqual(plan["completion_status"], "queued_for_owner_review")
        self.assertEqual(plan["review_status"], "draft_needs_owner_review")
        self.assertEqual(plan["training_eligibility"], "internal_sandbox_practice_only")
        self.assertTrue(plan["exercise_ids"])
        self.assertTrue(plan["project_ids"])
        self.assertTrue(plan["assessment_ids"])
        self.assertTrue(plan["retraining_policy_id"])
        self.assertFalse(plan["mastery_awarded"])
        self.assertFalse(plan["model_weight_training_authorized"])
        self.assertFalse(plan["paid_compute_authorized"])
        self.assertTrue(plan["assessment"])
        self.assertTrue(plan["benchmark"])


    def test_workforce_paths_are_visible_as_authoring_backlog_not_study_material(self):
        lessons = [lesson for lesson in load_course_lessons() if lesson.track_id == "workforce-entrepreneurship"]
        self.assertGreater(len(lessons), 100)
        self.assertTrue(all(lesson.content_status == "authoring_backlog" for lesson in lessons))
        self.assertTrue(all("author" in lesson.objective.lower() for lesson in lessons))
        self.assertFalse(any(
            resource.name == lesson.title
            for resource in resources_for_division("DreamAIInfra")
            for lesson in lessons
        ))



    def test_onet_subject_and_task_outlines_are_authoring_backlog(self):
        lessons = [lesson for lesson in load_course_lessons() if lesson.track_id == "onet"]
        self.assertTrue(lessons)
        self.assertTrue(all(lesson.content_status == "authoring_backlog" for lesson in lessons))
        lesson_titles = {lesson.title for lesson in lessons}
        self.assertFalse(any(resource.name in lesson_titles
                             for resource in resources_for_division("DreamAIInfra")))

    def test_benchmark_programs_and_tasks_are_internal_authoring_backlog(self):
        lessons = [lesson for lesson in load_course_lessons() if lesson.track_id == "benchmark-guides"]
        self.assertEqual(len(lessons), 13 + 11)
        self.assertTrue(all(lesson.content_status == "authoring_backlog" for lesson in lessons))
        self.assertTrue(all("benchmark" in lesson.objective.lower() for lesson in lessons))
        self.assertFalse(any(resource.name == lesson.title
                             for resource in resources_for_division("DreamAIInfra")
                             for lesson in lessons))

    def test_imported_onet_task_index_routes_as_unapproved_authoring_backlog(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index_path = root / "data/onet/onet-task-index.json"
            index_path.parent.mkdir(parents=True)
            index_path.write_text(json.dumps({
                "schema": "dreamco.onet_task_index.v1",
                "source": {"official_download_url": "https://www.onetcenter.org/database.html"},
                "inventory": {"complete": True},
                "tasks": [{
                    "occupation_code": "15-1252.00",
                    "occupation_title": "Software Developers",
                    "task_id": "12345",
                    "task_statement": "Analyze user needs.",
                    "onet_release": "31.0",
                }],
            }), encoding="utf-8")
            track = {
                "parser": "onet",
                "task_index_path": "data/onet/onet-task-index.json",
                "source_url": "https://www.onetcenter.org/database.html",
                "guide": "docs/BUDDY_AI_COLLEGE_TRAINING_STANDARD.md",
                "rights": "official_taxonomy_attribution_and_release_pin",
            }
            rows = _rows(track, {"subject_inventory": []}, root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["content_status"], "authoring_backlog")
            self.assertEqual(rows[0]["review_status"], "draft_needs_owner_review")
            self.assertEqual(
                rows[0]["training_eligibility"],
                "not_eligible_pending_separate_training_review",
            )
            self.assertIn("Analyze user needs.", rows[0]["title"])

    def test_unknown_division_is_rejected(self):
        with self.assertRaises(ValueError):
            resources_for_division("not-a-canonical-division")


if __name__ == "__main__":
    unittest.main()
