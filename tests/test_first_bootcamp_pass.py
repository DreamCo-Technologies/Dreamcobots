import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from buddy.learning.bootcamp_readiness import (
    Exercise,
    audit,
    classify,
    digest,
    lesson_revision,
)
from buddy.learning.course_track_registry import CourseLesson, load_course_lessons
from buddy.learning.first_bootcamp_pass import FirstPassReceipts, inventory
from buddy.learning.runtime_bridge import _course_is_study_ready


def fixture():
    return CourseLesson(
        1,
        "fixture",
        "unit",
        "Arithmetic",
        "math",
        "Add 2+3",
        "Answer",
        "Exact answer",
        "Unit",
        "",
        "",
        "original_fixture",
        "local",
    )


SOURCE = b"Original unit fixture: add two and three."
EXERCISE = Exercise(
    "unit:fixture",
    lesson_revision(fixture()),
    "unit-fixture",
    digest(SOURCE),
    "Return the integer sum of two and three.",
    5,
)


class FirstPassTests(unittest.TestCase):
    def test_catalog_candidates_never_count_as_attempts(self):
        rows = load_course_lessons()
        candidates = [r for r in rows if r.lesson_id.startswith("candidate-discovery-")]
        self.assertTrue(candidates)
        self.assertFalse(any(_course_is_study_ready(r) for r in candidates))
        self.assertEqual(inventory(rows)["attempts_from_inventory"], 0)
        self.assertEqual(inventory(rows)["executable_first_pass_ready"], 0)

    def test_restart_and_actual_independent_scoring(self):
        calls = []

        def evaluate(lesson, response, evidence, run_id, learner):
            calls.append(evidence)
            return response == str(2 + 3)

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "receipts.sqlite"
            db = sqlite3.connect(path)
            kwargs = {
                "run_id": "unit",
                "learner": "fixture",
                "lesson": fixture(),
                "response": "5",
                "evidence_ref": "original-fixture",
                "authorize": lambda *a: True,
                "exercise": EXERCISE,
                "source_bytes": SOURCE,
                "verify_approval": lambda *a: True,
                "evaluate": evaluate,
            }
            self.assertEqual(
                FirstPassReceipts(db).accept_response(**kwargs), "attempt_passed"
            )
            db.close()
            db = sqlite3.connect(path)
            self.assertEqual(
                FirstPassReceipts(db).accept_response(**kwargs), "attempt_passed"
            )
            self.assertEqual(calls, ["original-fixture"])
            progress = FirstPassReceipts(db).progress(
                "unit", "fixture", [fixture(), fixture()]
            )
            self.assertEqual(progress["verified_attempts"], 1)
            self.assertEqual(progress["first_attempt_pass_rate"], 1)
            self.assertIsNone(progress["mastery_rate"])
            self.assertEqual(
                FirstPassReceipts(db).progress(
                    "unit", "fixture", [replace(fixture(), title="changed")]
                )["verified_attempts"],
                0,
            )
            with self.assertRaises(ValueError):
                FirstPassReceipts(db).accept_response(**{**kwargs, "response": "7"})
            kwargs.update(run_id="wrong-answer", response="7")
            self.assertEqual(
                FirstPassReceipts(db).accept_response(**kwargs), "attempt_failed"
            )
            kwargs.update(run_id="unauthorized", authorize=lambda *a: False)
            self.assertEqual(FirstPassReceipts(db).accept_response(**kwargs), "blocked")
            kwargs.update(
                authorize=lambda *a: True,
                lesson=replace(
                    fixture(),
                    rights_mode="metadata_discovery_only_no_download_no_execution",
                ),
            )
            self.assertEqual(FirstPassReceipts(db).accept_response(**kwargs), "blocked")
            self.assertEqual(len(calls), 2)
            db.close()

    def test_strict_audit_rejects_unverified_and_stale_payloads(self):
        lesson = fixture()
        self.assertEqual(
            classify(lesson, EXERCISE, SOURCE), "independent_approval_required"
        )
        self.assertEqual(
            classify(lesson, EXERCISE, b"spoof", lambda *a: True),
            "source_missing_or_mismatched",
        )
        self.assertEqual(
            classify(
                lesson,
                replace(EXERCISE, expected_integer=True),
                SOURCE,
                lambda *a: True,
            ),
            "invalid_executable_payload",
        )
        self.assertEqual(
            classify(
                replace(lesson, title="Changed"), EXERCISE, SOURCE, lambda *a: True
            ),
            "invalid_executable_payload",
        )
        self.assertEqual(
            classify(lesson, EXERCISE, SOURCE, lambda *a: 1),
            "independent_approval_required",
        )
        self.assertEqual(audit([lesson])["readiness_rate"], 0)
        self.assertIsNone(audit([lesson])["mastery_rate"])
        self.assertEqual(
            audit([lesson], {"unit:fixture": (EXERCISE, SOURCE)}, lambda *a: True)[
                "readiness_rate"
            ],
            1,
        )
        with self.assertRaises(ValueError):
            audit([])
        with self.assertRaises(ValueError):
            audit([lesson, lesson])

    def test_interrupted_evaluation_never_retried(self):
        db = sqlite3.connect(":memory:")

        def fail(*_):
            raise RuntimeError("interrupted")

        kwargs = {
            "run_id": "unit",
            "learner": "fixture",
            "lesson": fixture(),
            "response": "5",
            "evidence_ref": "fixture",
            "authorize": lambda *a: True,
            "exercise": EXERCISE,
            "source_bytes": SOURCE,
            "verify_approval": lambda *a: True,
            "evaluate": fail,
        }
        receipts = FirstPassReceipts(db)
        with self.assertRaises(RuntimeError):
            receipts.accept_response(**kwargs)
        self.assertEqual(receipts.accept_response(**kwargs), "pending_evaluation")
        db.close()
