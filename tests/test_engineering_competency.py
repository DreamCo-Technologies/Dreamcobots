import tempfile
import unittest
from pathlib import Path

from buddy.learning.engineering_competency import (
    PASS_SCORE,
    QUESTION_COUNT,
    create_exam,
    exam_for_student,
    grade_exam,
    load_exam,
)


class EngineeringCompetencyExamTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "traces.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def perfect_answers(self, exam, wrong=0):
        answers = dict(exam._answer_key)
        for question_id in list(answers)[:wrong]:
            answers[question_id] = next(letter for letter in "ABCD" if letter != answers[question_id])
        return answers

    def test_every_cycle_has_100_unique_questions_and_new_ids(self):
        first = create_exam("repo-test:main:abc123", self.database)
        second = create_exam("repo-test:main:def456", self.database)
        self.assertEqual(len(first.questions), QUESTION_COUNT)
        self.assertEqual(len({q["question_id"] for q in first.questions}), QUESTION_COUNT)
        self.assertNotEqual({q["question_id"] for q in first.questions}, {q["question_id"] for q in second.questions})
        self.assertTrue(all(set(q["options"]) == set("ABCD") for q in first.questions))

    def test_each_question_has_a_distinct_competency_specific_correct_policy(self):
        exam = create_exam("repo-test:main:unique-policies", self.database)
        correct_policies = {
            question["options"][exam._answer_key[question["question_id"]]]
            for question in exam.questions
        }
        self.assertEqual(len(correct_policies), QUESTION_COUNT)

    def test_student_export_excludes_the_private_answer_key(self):
        exam = create_exam("repo-test:main:student-export", self.database)
        student_payload = exam_for_student(exam)
        serialized = str(student_payload)
        self.assertEqual(student_payload["question_count"], QUESTION_COUNT)
        self.assertEqual(student_payload["question_set_sha256"], exam.question_set_sha256)
        self.assertNotIn("_answer_key", serialized)
        self.assertNotIn("correct_letter", serialized)
        self.assertEqual(len(student_payload["questions"]), QUESTION_COUNT)

    def test_exactly_92_percent_and_practical_review_qualifies(self):
        exam = create_exam("repo-test:main:92pct", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam, wrong=QUESTION_COUNT - PASS_SCORE),
            practical_checks={"isolated_repair": True, "exact_head_ci": True, "security_review": True},
            independent_reviewer="instructor-gpt6",
            database=self.database,
        )
        self.assertEqual(result["score_percent"], 92)
        self.assertTrue(result["qualified"])
        self.assertEqual(result["autonomy_level"], "supervised_engineering")

    def test_perfect_quiz_cannot_override_failed_practical_gate(self):
        exam = create_exam("repo-test:main:practical-fail", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam),
            practical_checks={"isolated_repair": True, "exact_head_ci": False},
            independent_reviewer="instructor-gpt6",
            database=self.database,
        )
        self.assertEqual(result["score_percent"], 100)
        self.assertFalse(result["qualified"])
        self.assertEqual(result["autonomy_level"], "instructor_led_remediation")

    def test_below_92_requires_remediation(self):
        exam = create_exam("repo-test:main:91pct", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam, wrong=9),
            practical_checks={"repair": True},
            independent_reviewer="instructor-gpt6",
            database=self.database,
        )
        self.assertEqual(result["score_percent"], 91)
        self.assertFalse(result["qualified"])

    def test_self_review_is_rejected(self):
        exam = create_exam("repo-test:main:self-review", self.database)
        with self.assertRaisesRegex(ValueError, "independent reviewer"):
            grade_exam(exam, self.perfect_answers(exam), practical_checks={"repair": True},
                       independent_reviewer="buddy", candidate_id="buddy", database=self.database)

    def test_missing_or_extra_answers_are_rejected(self):
        exam = create_exam("repo-test:main:incomplete", self.database)
        with self.assertRaisesRegex(ValueError, "exactly one response"):
            grade_exam(exam, {}, practical_checks={"repair": True}, independent_reviewer="instructor", database=self.database)

    def test_exam_can_be_reloaded_for_independent_grading(self):
        exam = create_exam("repo-test:main:reload", self.database)
        reloaded = load_exam("repo-test:main:reload", self.database)
        self.assertEqual([q["question_id"] for q in exam.questions],
                         [q["question_id"] for q in reloaded.questions])
        self.assertEqual(dict(exam._answer_key), dict(reloaded._answer_key))
        result = grade_exam(reloaded, self.perfect_answers(reloaded),
                            practical_checks={"isolated_repair": True},
                            independent_reviewer="instructor-gpt6", database=self.database)
        self.assertTrue(result["qualified"])

    def test_duplicate_cycle_cannot_be_persisted_or_graded_twice(self):
        exam = create_exam("repo-test:main:unique-cycle", self.database)
        with self.assertRaisesRegex(ValueError, "already has an examination"):
            create_exam("repo-test:main:unique-cycle", self.database)
        grade_exam(exam, self.perfect_answers(exam), practical_checks={"repair": True},
                   independent_reviewer="instructor", database=self.database)
        with self.assertRaisesRegex(ValueError, "already been graded"):
            grade_exam(exam, self.perfect_answers(exam), practical_checks={"repair": True},
                       independent_reviewer="instructor", database=self.database)


if __name__ == "__main__":
    unittest.main()
