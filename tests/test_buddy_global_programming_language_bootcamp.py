import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from buddy.learning import programming_language_registry as registry
from buddy.learning.course_track_registry import (
    load_course_lessons,
    resources_for_division,
    resources_for_masterbot,
)
from buddy.learning.programming_language_registry import curriculum_rows
from tools.build_buddy_global_language_bootcamp import build, lesson_rows, load_catalog


class GlobalLanguageCatalogTests(unittest.TestCase):
    def test_catalog_has_unique_ids_and_count(self):
        data = load_catalog()
        ids = [row["id"] for row in data["languages"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(data["language_count"], len(ids))
        self.assertGreaterEqual(len(ids), 50)

    def test_every_language_has_ai_robot_human_and_future_summaries(self):
        for row in load_catalog()["languages"]:
            self.assertEqual(
                set(row["capability_summaries"]),
                {
                    "ai",
                    "robotics_and_hardware",
                    "human_professionals",
                    "future_directions",
                },
            )
            for summary in row["capability_summaries"].values():
                self.assertGreaterEqual(len(summary), 20)

    def test_language_profile_lists_are_flat_strings_and_summaries_are_complete(self):
        for row in load_catalog()["languages"]:
            for field in (
                "core_ecosystem",
                "strengths",
                "limitations",
                "division_candidates",
            ):
                self.assertIsInstance(row[field], list)
                self.assertTrue(
                    all(isinstance(item, str) for item in row[field]),
                    (row["id"], field),
                )
            self.assertEqual(
                set(row["capability_summaries"]),
                {
                    "ai",
                    "robotics_and_hardware",
                    "human_professionals",
                    "future_directions",
                },
            )

    def test_markup_and_query_languages_are_not_mislabeled_general_purpose(self):
        data = {row["id"]: row for row in load_catalog()["languages"]}
        self.assertEqual(data["html"]["language_kind"], "markup")
        self.assertEqual(data["css"]["language_kind"], "stylesheet")
        self.assertEqual(data["sql"]["language_kind"], "query")
        self.assertEqual(data["wasm"]["language_kind"], "portable_runtime")

    def test_catalog_never_grants_training_or_mastery(self):
        for row in load_catalog()["languages"]:
            self.assertEqual(
                row["training_eligibility"], "not_authorized_by_catalog_entry"
            )
            self.assertEqual(
                row["capability_evidence_status"],
                "catalog_summary_unverified_for_mastery",
            )

    def test_five_lesson_levels_and_triad(self):
        row = load_catalog()["languages"][0]
        lessons = lesson_rows(row)
        self.assertEqual(
            [x["level"] for x in lessons],
            [
                "foundations",
                "applied_practice",
                "advanced_specialization",
                "mastery_and_transfer",
                "task_fit_and_usefulness",
            ],
        )
        self.assertEqual(
            set(lessons[0]["triad"]),
            {"ai", "robotics_and_hardware", "human_professionals"},
        )

    def test_runtime_lookup_and_search(self):
        self.assertEqual(registry.get_language("Python")["id"], "python")
        self.assertTrue(registry.search_capabilities("GPU inference robotics"))
        self.assertTrue(registry.recommend_languages("native low latency systems"))

    def test_shared_scheduler_rows_include_all_three_execution_lanes(self):
        rows = curriculum_rows()
        self.assertGreater(len(rows), load_catalog()["language_count"])
        self.assertIn(
            "language-repository-cloning-and-benchmark-labs",
            {row["id"] for row in rows},
        )
        self.assertTrue(any(row["id"].startswith("language-task-") for row in rows))
        language_ids = {
            f"language-{language['id']}" for language in load_catalog()["languages"]
        }
        language_rows = [row for row in rows if row["id"] in language_ids]
        self.assertEqual(len(language_rows), load_catalog()["language_count"])
        for row in language_rows:
            self.assertIn("AI execution:", row["objective"])
            self.assertIn("Robotics and hardware:", row["objective"])
            self.assertIn("Human professional work:", row["objective"])
            self.assertEqual(row["content_status"], "authored_review_required")
            self.assertEqual(row["review_status"], "draft_needs_source_review")
            self.assertEqual(
                row["training_eligibility"],
                "not_eligible_pending_separate_training_review",
            )
            self.assertEqual(row["source_url"], "")
        for row in rows:
            self.assertEqual(row["content_status"], "authored_review_required")
            self.assertEqual(row["review_status"], "draft_needs_source_review")
            self.assertEqual(
                row["training_eligibility"],
                "not_eligible_pending_separate_training_review",
            )

    def test_global_language_track_routes_to_all_55_domains(self):
        crosswalk = json.loads(
            Path("config/generated/masterbot-55-domain-crosswalk.json").read_text(
                encoding="utf-8"
            )
        )
        domains = [row["domain_name"] for row in crosswalk["domains"]]
        self.assertEqual(len(domains), 55)
        for domain in domains:
            resources = resources_for_division(domain)
            self.assertFalse(
                any(
                    resource.category == "programming_languages"
                    for resource in resources
                ),
                domain,
            )
        lessons = [
            row
            for row in load_course_lessons()
            if row.track_id == "global-programming-languages"
        ]
        self.assertEqual(len(lessons), 149)
        self.assertTrue(
            all(
                row.delivery == "shared_foundation_all_55_and_65"
                and not row.learner_visible
                and row.content_status == "authored_review_required"
                for row in lessons
            )
        )
        masterbots = json.loads(
            Path("config/masterbot-65-registry.json").read_text(encoding="utf-8")
        )["divisions"]
        self.assertEqual(len(masterbots), 65)
        for row in masterbots:
            self.assertFalse(
                any(
                    resource.category == "programming_languages"
                    for resource in resources_for_masterbot(row["name"])
                )
            )

    def test_repository_selection_is_only_a_hint(self):
        self.assertEqual(
            registry.recommend_repositories("microcontroller_firmware_and_drivers")[0][
                "repository"
            ],
            "DreamCo-Technologies/dreamco-c-embedded",
        )
        self.assertEqual(
            registry.recommend_repositories("mobile_apple_apps")[0]["repository"],
            "DreamCo-Technologies/dreamco-swift-platform",
        )
        self.assertEqual(registry.recommend_repositories("unknown"), [])
        tasks = json.loads(
            Path("config/buddy-language-task-selection-curriculum.json").read_text(
                encoding="utf-8"
            )
        )["task_families"]
        self.assertTrue(all(registry.recommend_repositories(row[0]) for row in tasks))
        self.assertTrue(
            all(
                row["status"] == "ownership_candidate_not_dispatch_authorization"
                for row in registry.recommend_repositories("llm_inference_and_serving")
            )
        )

    def test_builder_rejects_unsafe_filename_and_false_training_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            for field, value in (
                ("id", "../escape"),
                ("training_eligibility", "authorized"),
            ):
                data = load_catalog()
                data["languages"][0][field] = value
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_catalog(path)

    def test_check_is_read_only_and_detects_stale_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            build(output)
            command = [
                sys.executable,
                "tools/build_buddy_global_language_bootcamp.py",
                "--output",
                str(output),
                "--check",
            ]
            baseline = {p.name: p.read_bytes() for p in output.glob("*.json")}
            self.assertEqual(
                subprocess.run(command, capture_output=True, check=False).returncode, 0
            )
            self.assertEqual(
                baseline, {p.name: p.read_bytes() for p in output.glob("*.json")}
            )
            path = output / "python.json"
            path.write_text("stale", encoding="utf-8")
            self.assertNotEqual(
                subprocess.run(command, capture_output=True, check=False).returncode, 0
            )
            self.assertEqual(path.read_text(encoding="utf-8"), "stale")

    def test_builder_emits_queued_courses_not_mastery(self):
        with tempfile.TemporaryDirectory() as tmp:
            index = build(Path(tmp))
            self.assertEqual(index["language_count"], load_catalog()["language_count"])
            self.assertEqual(
                index["language_lesson_count"], index["language_count"] * 5
            )
            self.assertGreaterEqual(index["task_lesson_count"], 20)
            task_course = json.loads((Path(tmp) / "task-selection.json").read_text())
            self.assertGreaterEqual(len(task_course["lessons"]), 20)
            self.assertFalse(task_course["mastery"])
            self.assertEqual(
                index["lesson_count"],
                index["language_lesson_count"] + index["task_lesson_count"],
            )
            self.assertEqual(
                index["status"], "generated_curriculum_not_evidence_of_study_or_mastery"
            )
            sample = json.loads((Path(tmp) / "python.json").read_text())
            self.assertEqual(sample["status"], "queued_not_studied")
            self.assertFalse(sample["mastery"])


if __name__ == "__main__":
    unittest.main()
