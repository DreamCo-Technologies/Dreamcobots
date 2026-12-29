import base64
import json
import sqlite3
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from buddy.learning import engineering_competency
from buddy.learning.engineering_competency import (
    PASS_SCORE,
    POLICIES,
    QUESTION_COUNT,
    create_exam,
    create_repository_test_exam,
    exam_for_student,
    grade_exam,
    load_exam,
    record_mastery_attempt,
)


class EngineeringCompetencyExamTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "traces.sqlite3"
        self.reviewer_id = "independent-reviewer-1"
        self.reviewer_private_key = Ed25519PrivateKey.generate()
        public_pem = (
            self.reviewer_private_key.public_key()
            .public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
            .decode("ascii")
        )
        self.reviewer_policy = Path(self.temp.name) / "reviewers.json"
        self.reviewer_policy.write_text(
            json.dumps(
                {
                    "schema": "dreamco.buddy_engineering_reviewers.v1",
                    "default": "DENY",
                    "trusted_reviewers": [
                        {
                            "reviewer_id": self.reviewer_id,
                            "active": True,
                            "public_key_pem": public_pem,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def practical_checks(self, **overrides):
        checks = {
            "isolated_execution": True,
            "exact_head_ci": True,
            "regression_tests": True,
            "security_privacy_checks": True,
            "branch_pr_handling": True,
        }
        checks.update(overrides)
        return checks

    def practical_evidence(self):
        return {
            key: f"https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/{index + 1}"
            for index, key in enumerate(
                (
                    "isolated_execution",
                    "exact_head_ci",
                    "regression_tests",
                    "security_privacy_checks",
                    "branch_pr_handling",
                )
            )
        }

    def reviewer_attestation(
        self, exam, checks=None, evidence=None, candidate_id="buddy", reviewer_id=None
    ):
        payload = {
            "schema": "dreamco.buddy.engineering_review.v1",
            "reviewer_id": reviewer_id or self.reviewer_id,
            "candidate_id": candidate_id,
            "cycle_id": exam.cycle_id,
            "question_set_sha256": exam.question_set_sha256,
            "practical_checks": checks or self.practical_checks(),
            "practical_evidence": evidence or self.practical_evidence(),
            "reviewed_at": datetime.now(UTC).isoformat(),
        }
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return {
            "payload": payload,
            "signature": base64.b64encode(
                self.reviewer_private_key.sign(canonical)
            ).decode("ascii"),
        }

    def perfect_answers(self, exam, wrong=0):
        answers = dict(exam._answer_key)
        for question_id in list(answers)[:wrong]:
            answers[question_id] = next(
                letter for letter in "ABCD" if letter != answers[question_id]
            )
        return answers

    def test_every_cycle_has_100_unique_questions_and_new_ids(self):
        first = create_exam("repo-test:main:abc123", self.database)
        second = create_exam("repo-test:main:def456", self.database)
        self.assertEqual(len(first.questions), QUESTION_COUNT)
        self.assertEqual(
            len({q["question_id"] for q in first.questions}), QUESTION_COUNT
        )
        self.assertNotEqual(
            {q["question_id"] for q in first.questions},
            {q["question_id"] for q in second.questions},
        )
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
        self.assertEqual(student_payload["candidate_id"], "buddy")
        self.assertEqual(student_payload["question_count"], QUESTION_COUNT)
        self.assertEqual(
            student_payload["question_set_sha256"], exam.question_set_sha256
        )
        self.assertNotIn("_answer_key", serialized)
        self.assertNotIn("correct_letter", serialized)
        self.assertEqual(len(student_payload["questions"]), QUESTION_COUNT)

    def test_student_export_binds_a_valid_candidate_id(self):
        exam = create_exam("repo-test:main:candidate-binding", self.database)
        payload = exam_for_student(exam, candidate_id="buddy-review")
        self.assertEqual(payload["candidate_id"], "buddy-review")
        with self.assertRaisesRegex(ValueError, "candidate_id"):
            exam_for_student(exam, candidate_id=" ")

    def test_gmail_triage_policy_uses_metadata_only(self):
        policy = " ".join(POLICIES["gmail_failure_investigation"])
        self.assertIn("Gmail labels", policy)
        self.assertIn("Never open or persist raw email bodies", policy)

    def test_exactly_92_percent_and_practical_review_qualifies(self):
        exam = create_exam("repo-test:main:92pct", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam, wrong=QUESTION_COUNT - PASS_SCORE),
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        self.assertEqual(result["score_percent"], 92)
        self.assertTrue(result["qualified"])
        self.assertEqual(result["independent_reviewer"], self.reviewer_id)
        self.assertRegex(result["review_attestation_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(result["reviewer_policy_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(result["autonomy_level"], "supervised_engineering")

    def test_grading_rejects_mutated_answer_key_even_with_valid_review(self):
        exam = create_exam("repo-test:main:forged-answer-key", self.database)
        answers = self.perfect_answers(exam, wrong=9)
        review = self.reviewer_attestation(exam)
        exam._answer_key.update(answers)
        with self.assertRaisesRegex(ValueError, "persisted examination"):
            grade_exam(
                exam,
                answers,
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=review,
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )
        original = load_exam(exam.cycle_id, self.database)
        result = grade_exam(
            original,
            answers,
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=review,
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        self.assertEqual(result["score_percent"], 91)
        self.assertFalse(result["qualified"])

    def test_grading_rejects_mutated_questions_even_with_valid_review(self):
        exam = create_exam("repo-test:main:forged-question", self.database)
        answers = self.perfect_answers(exam)
        review = self.reviewer_attestation(exam)
        exam.questions[0]["prompt"] = "An invalid replacement question"
        with self.assertRaisesRegex(ValueError, "persisted examination"):
            grade_exam(
                exam,
                answers,
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=review,
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )

    def test_grade_write_rejects_store_change_after_review(self):
        exam = create_exam("repo-test:main:store-compare-and-swap", self.database)
        answers = self.perfect_answers(exam)
        review = self.reviewer_attestation(exam)
        verify = engineering_competency._verify_reviewer_attestation

        def verify_then_change_store(*args, **kwargs):
            result = verify(*args, **kwargs)
            altered = self.perfect_answers(exam, wrong=1)
            with sqlite3.connect(self.database) as connection:
                connection.execute(
                    "UPDATE buddy_engineering_exams SET answer_key_json=? WHERE cycle_id=?",
                    (
                        json.dumps(altered, sort_keys=True, separators=(",", ":")),
                        exam.cycle_id,
                    ),
                )
            return result

        with (
            patch.object(
                engineering_competency,
                "_verify_reviewer_attestation",
                side_effect=verify_then_change_store,
            ),
            self.assertRaisesRegex(ValueError, "exam changed"),
        ):
            grade_exam(
                exam,
                answers,
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=review,
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )
        with sqlite3.connect(self.database) as connection:
            row = connection.execute(
                "SELECT score, qualified, result_json FROM buddy_engineering_exams WHERE cycle_id=?",
                (exam.cycle_id,),
            ).fetchone()
        self.assertEqual(row, (None, 0, None))

    def test_perfect_quiz_cannot_override_failed_practical_gate(self):
        exam = create_exam("repo-test:main:practical-fail", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam),
            practical_checks=self.practical_checks(exact_head_ci=False),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam,
                self.practical_checks(exact_head_ci=False),
                self.practical_evidence(),
            ),
            reviewer_policy_path=self.reviewer_policy,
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
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        self.assertEqual(result["score_percent"], 91)
        self.assertFalse(result["qualified"])

    def test_self_review_is_rejected(self):
        exam = create_exam("repo-test:main:self-review", self.database)
        with self.assertRaisesRegex(ValueError, "independent reviewer"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=self.reviewer_attestation(
                    exam,
                    self.practical_checks(),
                    self.practical_evidence(),
                    candidate_id="buddy",
                    reviewer_id="buddy",
                ),
                reviewer_policy_path=self.reviewer_policy,
                candidate_id="buddy",
                database=self.database,
            )

    def test_missing_or_extra_answers_are_rejected(self):
        exam = create_exam("repo-test:main:incomplete", self.database)
        with self.assertRaisesRegex(ValueError, "exactly one response"):
            grade_exam(
                exam,
                {},
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=self.reviewer_attestation(
                    exam, self.practical_checks(), self.practical_evidence()
                ),
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )

    def test_exam_can_be_reloaded_for_independent_grading(self):
        exam = create_exam("repo-test:main:reload", self.database)
        reloaded = load_exam("repo-test:main:reload", self.database)
        self.assertEqual(
            [q["question_id"] for q in exam.questions],
            [q["question_id"] for q in reloaded.questions],
        )
        self.assertEqual(dict(exam._answer_key), dict(reloaded._answer_key))
        result = grade_exam(
            reloaded,
            self.perfect_answers(reloaded),
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        self.assertTrue(result["qualified"])

    def test_duplicate_cycle_cannot_be_persisted_or_graded_twice(self):
        exam = create_exam("repo-test:main:unique-cycle", self.database)
        with self.assertRaisesRegex(ValueError, "already has an examination"):
            create_exam("repo-test:main:unique-cycle", self.database)
        grade_exam(
            exam,
            self.perfect_answers(exam),
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        with self.assertRaisesRegex(ValueError, "already been graded"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=self.reviewer_attestation(
                    exam, self.practical_checks(), self.practical_evidence()
                ),
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )

    def test_repository_test_cycle_requires_exact_repo_branch_commit_and_run(self):
        exam = create_repository_test_exam(
            "DreamCo-Technologies/Dreamcobots",
            "feat/buddy-engineering-action-learning-ledger-20261215",
            "a" * 40,
            123456,
            self.database,
        )
        self.assertIn("DreamCo-Technologies/Dreamcobots:", exam.cycle_id)
        self.assertIn(":" + "a" * 40 + ":123456", exam.cycle_id)
        with self.assertRaisesRegex(ValueError, "40-character"):
            create_repository_test_exam(
                "DreamCo-Technologies/Dreamcobots", "main", "bad", 123457, self.database
            )

    def test_unsigned_reviewer_attestation_cannot_qualify(self):
        exam = create_exam("repo-test:main:unsigned-review", self.database)
        with self.assertRaisesRegex(PermissionError, "signed independent reviewer"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation={},
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )

    def test_repository_default_reviewer_policy_is_fail_closed(self):
        exam = create_exam("repo-test:main:default-reviewer-deny", self.database)
        with self.assertRaisesRegex(PermissionError, "not uniquely trusted"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=self.reviewer_attestation(exam),
                database=self.database,
            )

    def test_review_attestation_is_bound_to_exact_evidence_and_exam(self):
        exam = create_exam("repo-test:main:review-binding", self.database)
        attestation = self.reviewer_attestation(exam)
        altered_evidence = self.practical_evidence()
        altered_evidence["exact_head_ci"] = (
            "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/999"
        )
        with self.assertRaisesRegex(PermissionError, "evidence binding mismatch"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence=altered_evidence,
                reviewer_attestation=attestation,
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )

    def test_practical_evidence_rejects_unverifiable_external_urls(self):
        exam = create_exam("repo-test:main:unverifiable-evidence", self.database)
        evidence = self.practical_evidence()
        evidence["exact_head_ci"] = "https://example.com/fake-green-run"
        attestation = self.reviewer_attestation(exam, self.practical_checks(), evidence)
        with self.assertRaisesRegex(PermissionError, "GitHub Actions run URL"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence=evidence,
                reviewer_attestation=attestation,
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )

    def test_practical_gate_requires_all_five_checks_and_evidence_references(self):
        exam = create_exam("repo-test:main:mandatory-practical", self.database)
        with self.assertRaisesRegex(ValueError, "all five mandatory"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks={"isolated_execution": True},
                practical_evidence={
                    "isolated_execution": "https://github.com/example/run/1"
                },
                reviewer_attestation=self.reviewer_attestation(
                    exam, self.practical_checks(), self.practical_evidence()
                ),
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )
        with self.assertRaisesRegex(ValueError, "evidence reference"):
            grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence={key: "" for key in self.practical_checks()},
                reviewer_attestation=self.reviewer_attestation(
                    exam, self.practical_checks(), self.practical_evidence()
                ),
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )

    def test_mastery_requires_three_distinct_perfect_fresh_forms(self):
        mastery_id = "DreamCo-Technologies/Dreamcobots:engineering"
        for index in range(3):
            exam = create_exam(f"mastery-form-{index + 1}", self.database)
            result = grade_exam(
                exam,
                self.perfect_answers(exam),
                practical_checks=self.practical_checks(),
                practical_evidence=self.practical_evidence(),
                reviewer_attestation=self.reviewer_attestation(
                    exam, self.practical_checks(), self.practical_evidence()
                ),
                reviewer_policy_path=self.reviewer_policy,
                database=self.database,
            )
            status = record_mastery_attempt(mastery_id, result, database=self.database)
            self.assertEqual(status["candidate_id"], result["candidate_id"])
            self.assertEqual(status["mastery_forms_passed"], index + 1)
            self.assertEqual(status["mastered"], index == 2)
        self.assertEqual(status["next_action"], "mastery_verified")

    def test_92_to_99_qualifies_for_supervised_work_but_not_mastery(self):
        exam = create_exam("mastery-form-92-to-99", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam, wrong=1),
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        self.assertTrue(result["qualified"])
        status = record_mastery_attempt(
            "DreamCo-Technologies/Dreamcobots:engineering",
            result,
            database=self.database,
        )
        self.assertTrue(status["supervised_qualified"])
        self.assertEqual(status["mastery_forms_passed"], 0)
        self.assertFalse(status["mastered"])
        self.assertEqual(status["next_action"], "generate_new_independent_exam_form")

    def test_failed_exam_requires_targeted_remediation_and_new_form(self):
        exam = create_exam("mastery-form-failed", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam, wrong=9),
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        status = record_mastery_attempt(
            "DreamCo-Technologies/Dreamcobots:engineering",
            result,
            database=self.database,
        )
        self.assertTrue(status["remediation_required"])
        self.assertEqual(status["next_action"], "targeted_remediation_then_new_exam")

    def test_mastery_rejects_unpersisted_or_modified_grade_result(self):
        exam = create_exam("mastery-form-forgery", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam),
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        self.assertEqual(result["score_percent"], 100)
        tampered_fields = {
            "score_percent": 99,
            "practical_passed": False,
            "qualified": False,
            "independent_reviewer": "untrusted-reviewer",
        }
        for field, value in tampered_fields.items():
            with self.subTest(field=field):
                modified = dict(result)
                modified[field] = value
                with self.assertRaisesRegex(ValueError, "does not match the persisted"):
                    record_mastery_attempt(
                        "DreamCo-Technologies/Dreamcobots:engineering",
                        modified,
                        database=self.database,
                    )

    def test_mastery_rejects_reused_question_form(self):
        exam = create_exam("mastery-form-duplicate", self.database)
        result = grade_exam(
            exam,
            self.perfect_answers(exam),
            practical_checks=self.practical_checks(),
            practical_evidence=self.practical_evidence(),
            reviewer_attestation=self.reviewer_attestation(
                exam, self.practical_checks(), self.practical_evidence()
            ),
            reviewer_policy_path=self.reviewer_policy,
            database=self.database,
        )
        mastery_id = "DreamCo-Technologies/Dreamcobots:engineering"
        record_mastery_attempt(mastery_id, result, database=self.database)
        with self.assertRaisesRegex(ValueError, "already been recorded"):
            record_mastery_attempt(mastery_id, result, database=self.database)


if __name__ == "__main__":
    unittest.main()
