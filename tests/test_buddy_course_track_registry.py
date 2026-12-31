from __future__ import annotations

import unittest

from buddy.learning.course_track_registry import (
    _rows,
    load_course_lessons,
    plan_next_for_division,
    resources_for_division,
    resources_for_masterbot,
)
from buddy.learning.study_resource_scheduler import Capability


class BuddyCourseTrackRegistryTests(unittest.TestCase):
    def test_all_tracks_are_exposed_as_ordered_course_lessons(self):
        lessons = load_course_lessons()
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]

        def load(path):
            return json.loads((root / path).read_text(encoding="utf-8"))

        tol = load("config/buddy-tolkien-study-track.json")
        tok = load("config/buddy-tokenizer-training-curriculum.json")
        cpu = load("config/buddy-25m-cpu-llm-course.json")
        onet = load("config/buddy-onet-content-model-curriculum.json")
        hf_tasks = load("config/huggingface-task-taxonomy.json")
        fcc = load("config/freecodecamp-complete-learning-path.json")
        hf_full = load("config/buddy-huggingface-full-learning-map.json")
        google = load("registry/google_bootcamp_track.json")
        fcc_catalog = load("buddy/bootcamp/sources/freecodecamp/catalog.json")
        fcc_routing = load("config/freecodecamp-division-routing-overrides.json")
        specialist_video_ids = {
            str(row.get("video_id")) for row in fcc_routing.get("entries", [])
        }
        for video in fcc_catalog["videos"]:
            searchable = (
                f"{video.get('title', '')} {video.get('description', '')}".casefold()
            )
            categories = {
                str(value).casefold() for value in video.get("categories", [])
            }
            if any(
                any(
                    str(term).casefold() in searchable
                    for term in rule.get("match_title_terms", [])
                )
                or bool(
                    categories.intersection(
                        str(value).casefold()
                        for value in rule.get("match_categories", [])
                    )
                )
                for rule in fcc_routing.get("routing_rules", [])
            ):
                specialist_video_ids.add(str(video["video_id"]))
        triage_video_ids = {
            str(video["video_id"])
            for video in fcc_catalog["videos"]
            if {str(value).casefold() for value in video.get("categories", [])}
            == {"other_or_unclassified"}
            and str(video["video_id"]) not in specialist_video_ids
        }
        # The specialist-path parser emits a path for every catalog video
        # outside the explicit unclassified-metadata triage queue, including
        # categories that have not yet matched a dedicated routing rule.
        specialist_path_count = len(fcc_catalog["videos"]) - len(triage_video_ids)
        library_ecosystems = load("config/library_ecosystems.json")
        library_seed_catalog = load("data/buddy-library-seed-catalog.json")
        workforce = load("config/buddy-workforce-entrepreneurship-bootcamp.json")
        benchmark_index = load("config/buddy-benchmark-index.json")
        benchmark_tasks = load("config/buddy-benchmark-task-registry.json")
        robotics = load("config/buddy-robotics-track.json")
        biomed = load("data/bootcamp/biomed_genomics_tracks.json")
        dream_ai_401 = load("courses/dream_ai_401/course.json")
        web_learning = load("config/buddy-web-learning-curriculum.json")
        onet_task_index_path = root / "data/onet/onet-task-index.json"
        onet_task_count = 0
        if onet_task_index_path.is_file():
            onet_task_index = load("data/onet/onet-task-index.json")
            if onet_task_index.get("inventory", {}).get("complete") is True:
                onet_task_count = len(onet_task_index.get("tasks", []))
        language_catalog = load("config/buddy-global-programming-language-catalog.json")
        language_tasks = load("config/buddy-language-task-selection-curriculum.json")
        expected_count = (
            len(language_catalog["languages"])
            + len(language_tasks["task_families"])
            + 1  # the repository cloning and benchmark lab
            + len(tol["curriculum"])
            + len(tol["extended_study_path"])
            + len(tok["lessons"])
            + len(cpu["modules"])
            + len(onet["subject_inventory"])
            + onet_task_count
            + len(hf_tasks["task_families"])
            + len(fcc["official_platform_inventory"]["core_certifications"])
            + len(fcc["official_platform_inventory"]["additional_certifications"])
            + len(fcc["official_platform_inventory"]["curriculum_primitives"])
            + 1
            + len(fcc["study_sequence"])
            + len(fcc["video_learning_tracks"])
            + len(hf_full["official_courses"])
            + len(hf_full["ecosystem_modules"])
            + len(google["modules"])
            + len(fcc_catalog["videos"])
            + specialist_path_count
            + len(triage_video_ids)
            + len(library_ecosystems["ecosystems"])
            + len(library_seed_catalog["candidates"])
            + sum(len(path["subjects"]) for path in workforce["training_paths"])
            + len(benchmark_index["programs"])
            + len(benchmark_tasks["tasks"])
            + 330
            + len(robotics["capabilities"])
            + len(dream_ai_401["modules"])
            + len(biomed["tracks"])
            + 24
            + len(web_learning["modules"])
        )
        self.assertEqual(len(lessons), expected_count)
        fcc_lessons = [
            lesson for lesson in lessons if lesson.track_id == "freecodecamp"
        ]
        self.assertTrue(
            any(
                lesson.lesson_id == "a2-english-for-developers"
                for lesson in fcc_lessons
            )
        )
        self.assertTrue(
            any(
                lesson.lesson_id == "fcc-legacy-curriculum-inventory"
                for lesson in fcc_lessons
            )
        )
        self.assertTrue(
            any(lesson.lesson_id == "fcc-primitive-workshops" for lesson in fcc_lessons)
        )
        self.assertEqual(len({lesson.resource_id for lesson in lessons}), len(lessons))
        self.assertEqual(
            len({(lesson.track_id, lesson.lesson_id) for lesson in lessons}),
            len(lessons),
        )
        expected = {
            "tolkien",
            "tokenizer",
            "cpu-first-llm",
            "onet",
            "hugging-face",
            "freecodecamp",
            "google-systems-engineering",
            "huggingface-full",
            "freecodecamp-video-catalog",
            "freecodecamp-specialist-learning-paths",
            "freecodecamp-metadata-triage",
            "universal-software-libraries",
            "workforce-entrepreneurship",
            "benchmark-guides",
            "dreamco-division-specialist",
            "robotics-embodied",
            "dream-ai-401-distillation",
            "biomedical-genomics",
            "autonomous-money",
            "web-learning-foundations",
            "global-programming-languages",
        }
        self.assertEqual({lesson.track_id for lesson in lessons}, expected)

    def test_autonomous_money_course_is_registered_as_shared_owner_review_backlog(self):
        lessons = [
            lesson
            for lesson in load_course_lessons()
            if lesson.track_id == "autonomous-money"
        ]
        self.assertEqual(len(lessons), 24)
        expected_module_ids = {
            "mon-101",
            "mon-201",
            "mon-301",
            "mon-401",
            "mon-501",
            "mon-601",
        }
        module_ids = ["-".join(lesson.lesson_id.split("-")[:2]) for lesson in lessons]
        self.assertEqual(set(module_ids), expected_module_ids)
        self.assertEqual(
            {
                module_id: module_ids.count(module_id)
                for module_id in expected_module_ids
            },
            {module_id: 4 for module_id in expected_module_ids},
        )
        self.assertTrue(all(not lesson.learner_visible for lesson in lessons))
        self.assertTrue(
            all(lesson.review_status == "review_required" for lesson in lessons)
        )
        self.assertTrue(
            all(
                lesson.training_eligibility
                == "blocked_pending_rights_and_dataset_approval"
                for lesson in lessons
            )
        )
        self.assertTrue(all(not lesson.source_url for lesson in lessons))
        self.assertEqual(
            {lesson.content_status for lesson in lessons},
            {"authored_review_required"},
        )

    def test_dream_ai_401_modules_are_registered_as_owner_review_backlog(self):
        lessons = [
            lesson
            for lesson in load_course_lessons()
            if lesson.track_id == "dream-ai-401-distillation"
        ]
        self.assertEqual(len(lessons), 4)
        self.assertTrue(all(not lesson.learner_visible for lesson in lessons))
        self.assertTrue(
            all(lesson.review_status == "review_required" for lesson in lessons)
        )
        self.assertTrue(
            all(
                lesson.training_eligibility
                == "blocked_pending_rights_and_dataset_approval"
                for lesson in lessons
            )
        )

    def test_external_research_tracks_remain_internal_authoring_only(self):
        external_ids = {
            "onet",
            "hugging-face",
            "freecodecamp",
            "google-systems-engineering",
            "huggingface-full",
            "freecodecamp-video-catalog",
            "freecodecamp-specialist-learning-paths",
            "freecodecamp-metadata-triage",
        }
        lessons = load_course_lessons()
        external_titles = set()
        for lesson in lessons:
            if lesson.track_id in external_ids:
                self.assertFalse(lesson.learner_visible)
                external_titles.add(lesson.title)
        visible_names = {
            resource.name for resource in resources_for_division("CommandCore")
        }
        self.assertFalse(external_titles.intersection(visible_names))

    def test_google_systems_engineering_modules_are_registered_as_owner_review_backlog(
        self,
    ):
        lessons = [
            lesson
            for lesson in load_course_lessons()
            if lesson.track_id == "google-systems-engineering"
        ]
        self.assertEqual(len(lessons), 15)
        self.assertEqual(
            [lesson.lesson_id for lesson in lessons],
            [f"GCAP-{index:03d}" for index in range(1, 16)],
        )
        self.assertTrue(
            all(lesson.content_status == "authoring_backlog" for lesson in lessons)
        )
        self.assertTrue(
            all(lesson.review_status == "review_required" for lesson in lessons)
        )
        self.assertTrue(all(not lesson.learner_visible for lesson in lessons))
        self.assertTrue(all(not lesson.source_url for lesson in lessons))
        self.assertTrue(
            all(
                lesson.training_eligibility
                == "not_eligible_pending_separate_source_rights_and_training_review"
                for lesson in lessons
            )
        )

    def test_every_canonical_division_receives_its_own_internal_curriculum(self):
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        crosswalk = json.loads(
            (root / "config/generated/masterbot-55-domain-crosswalk.json").read_text(
                encoding="utf-8"
            )
        )
        lessons = load_course_lessons()
        for row in crosswalk["domains"]:
            division = row["domain_name"]
            with self.subTest(division=division):
                specialist = [
                    lesson
                    for lesson in lessons
                    if lesson.track_id == "dreamco-division-specialist"
                    and division in lesson.division_targets
                ]
                self.assertEqual(len(specialist), 6)
                resources = resources_for_division(division)
                self.assertTrue(all(resource.url == "" for resource in resources))
                self.assertTrue(
                    all(
                        lesson.learner_visible and not lesson.source_url
                        for lesson in specialist
                    )
                )

    def test_every_masterbot_lane_receives_only_its_approved_internal_queue(self):
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        registry = json.loads(
            (root / "config/masterbot-65-registry.json").read_text(encoding="utf-8")
        )
        lessons = load_course_lessons()
        for row in registry["divisions"]:
            expected = sum(
                lesson.content_status == "authored"
                and lesson.learner_visible
                and not lesson.source_url
                and (
                    not lesson.masterbot_targets
                    or row["name"] in lesson.masterbot_targets
                )
                for lesson in lessons
            )
            with self.subTest(masterbot=row["name"]):
                self.assertEqual(len(resources_for_masterbot(row["name"])), expected)

    def test_onet_worker_requirement_subjects_have_search_aliases(self):
        lessons = [
            lesson for lesson in load_course_lessons() if lesson.track_id == "onet"
        ]
        matches = [
            lesson
            for lesson in lessons
            if "worker requirements" in lesson.capability_tags
        ]
        self.assertTrue(matches)
        self.assertTrue(
            any("education" in lesson.title.casefold() for lesson in matches)
        )
        self.assertTrue(
            any("licensing" in lesson.title.casefold() for lesson in matches)
        )

    def test_freecodecamp_video_categories_are_preserved_in_runtime_lessons(self):
        lessons = load_course_lessons()
        videos = [
            lesson
            for lesson in lessons
            if lesson.track_id == "freecodecamp-video-catalog"
            and lesson.source_video_id
        ]
        self.assertTrue(videos)
        self.assertTrue(all(lesson.video_categories for lesson in videos))
        self.assertTrue(
            any("python_and_automation" in lesson.video_categories for lesson in videos)
        )

    def test_huggingface_full_map_includes_all_official_courses_and_ecosystem_modules(
        self,
    ):
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        data = json.loads(
            (root / "config/buddy-huggingface-full-learning-map.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(len(data["official_courses"]), 12)
        self.assertEqual(len(data["ecosystem_modules"]), 18)
        self.assertEqual(data["task_family_count"], 37)
        self.assertTrue(
            any(c["id"] == "hf-context-course" for c in data["official_courses"])
        )
        deep_rl = next(
            c for c in data["official_courses"] if c["id"] == "hf-deep-rl-course"
        )
        self.assertEqual(deep_rl["status"], "available_low_maintenance")
        self.assertTrue(
            all(not c["training_data_authorized"] for c in data["official_courses"])
        )

    def test_freecodecamp_video_inventory_is_queued_but_truthfully_partial(self):
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        catalog = json.loads(
            (root / "buddy/bootcamp/sources/freecodecamp/catalog.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(catalog["video_count"], len(catalog["videos"]))
        self.assertEqual(
            catalog["inventory"]["observed_entry_count"], len(catalog["videos"])
        )
        expected_complete = (
            catalog["inventory"].get("expected_entry_count") == len(catalog["videos"])
            and catalog["inventory"].get("observed_entry_count")
            == len(catalog["videos"])
            and catalog["inventory"].get("null_entry_count") == 0
            and catalog["inventory"].get("duplicate_video_id_count") == 0
        )
        self.assertEqual(catalog["inventory"]["complete"], expected_complete)
        self.assertEqual(
            catalog["inventory_status"], "complete" if expected_complete else "partial"
        )
        lessons = [
            lesson
            for lesson in load_course_lessons()
            if lesson.track_id == "freecodecamp-video-catalog"
        ]
        self.assertEqual(len(lessons), len(catalog["videos"]))
        self.assertTrue(
            all(
                lesson.rights_mode == "metadata_only_until_item_level_permissions"
                for lesson in lessons
            )
        )
        self.assertTrue(
            all(
                lesson.source_url.startswith("https://www.youtube.com/watch?v=")
                for lesson in lessons
            )
        )
        self.assertTrue(
            all(lesson.content_status == "metadata_only" for lesson in lessons)
        )
        video_titles = {lesson.title for lesson in lessons}
        self.assertFalse(
            any(
                resource.name in video_titles
                for resource in resources_for_division("DreamAIInfra")
            )
        )

    def test_course_scheduler_queues_division_lesson_with_exercises_and_retraining(
        self,
    ):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        plan = plan_next_for_division(
            "DreamAIInfra",
            [
                Capability(
                    "workflow planning",
                    "planning_and_orchestration",
                    score=0.1,
                    failed_benchmarks=2,
                )
            ],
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
        lessons = [
            lesson
            for lesson in load_course_lessons()
            if lesson.track_id == "workforce-entrepreneurship"
        ]
        self.assertGreater(len(lessons), 100)
        self.assertTrue(
            all(lesson.content_status == "authoring_backlog" for lesson in lessons)
        )
        self.assertTrue(all("author" in lesson.objective.lower() for lesson in lessons))
        self.assertFalse(
            any(
                resource.name == lesson.title
                for resource in resources_for_division("DreamAIInfra")
                for lesson in lessons
            )
        )

    def test_onet_subject_and_task_outlines_are_authoring_backlog(self):
        lessons = [
            lesson for lesson in load_course_lessons() if lesson.track_id == "onet"
        ]
        self.assertTrue(lessons)
        self.assertTrue(
            all(lesson.content_status == "authoring_backlog" for lesson in lessons)
        )
        lesson_titles = {lesson.title for lesson in lessons}
        self.assertFalse(
            any(
                resource.name in lesson_titles
                for resource in resources_for_division("DreamAIInfra")
            )
        )

    def test_benchmark_programs_and_tasks_are_internal_authoring_backlog(self):
        lessons = [
            lesson
            for lesson in load_course_lessons()
            if lesson.track_id == "benchmark-guides"
        ]
        self.assertEqual(len(lessons), 13 + 11)
        self.assertTrue(
            all(lesson.content_status == "authoring_backlog" for lesson in lessons)
        )
        self.assertTrue(
            all("benchmark" in lesson.objective.lower() for lesson in lessons)
        )
        self.assertFalse(
            any(
                resource.name == lesson.title
                for resource in resources_for_division("DreamAIInfra")
                for lesson in lessons
            )
        )

    def test_imported_onet_task_index_routes_as_unapproved_authoring_backlog(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index_path = root / "data/onet/onet-task-index.json"
            index_path.parent.mkdir(parents=True)
            index_path.write_text(
                json.dumps(
                    {
                        "schema": "dreamco.onet_task_index.v1",
                        "source": {
                            "official_download_url": "https://www.onetcenter.org/database.html"
                        },
                        "inventory": {"complete": True},
                        "tasks": [
                            {
                                "occupation_code": "15-1252.00",
                                "occupation_title": "Software Developers",
                                "task_id": "12345",
                                "task_statement": "Analyze user needs.",
                                "onet_release": "31.0",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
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
