import hashlib
import json
import unittest
from datetime import UTC, datetime

from buddy.learning.course_track_registry import load_course_lessons
from buddy.learning.web_learning_curriculum import (
    export_jsonl,
    grade_example,
    modules,
    public_summary,
    review_training_candidate,
)


def fixture_receipt():
    return {
        "schema": "dreamco.authorized_web_review.v1",
        "provider": "reddit",
        "source_id": "synthetic",
        "source_revision": "1",
        "source_sha256": "a" * 64,
        "rights_manifest_sha256": "b" * 64,
        "review_sha256": "c" * 64,
        "rights": {
            "rights_reviewed": True,
            "training_consent": True,
            "permitted_uses": ["local_review", "training_candidate"],
            "expires_at": "2030-01-01T00:00:00+00:00",
        },
        "split": "train",
        "facts": ["fictional reviewed facts"],
        "steps": ["fictional reviewed steps"],
        "rationale": "original synthetic rationale",
        "training_candidate_eligible": True,
        "production_ready": False,
        "raw_content_exported": False,
        "independently_verified": False,
        "overlap": {"shared_fivegrams": 0, "ownership_proof": False},
    }


def seal(payload):
    payload = dict(payload)
    payload.pop("receipt_sha256", None)
    payload["receipt_sha256"] = hashlib.sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("ascii")
    ).hexdigest()
    return payload


class WebLearningCurriculumTests(unittest.TestCase):
    def test_deterministic_export_and_scheduler_status(self):
        lines = [json.loads(line) for line in export_jsonl().splitlines()]
        self.assertEqual(len(lines), 3)
        self.assertEqual(export_jsonl(), export_jsonl())
        self.assertTrue(all(not row["training_eligible"] for row in lines))
        self.assertEqual(len({row["module_sha256"] for row in lines}), 3)
        lessons = [
            x for x in load_course_lessons() if x.track_id == "web-learning-foundations"
        ]
        self.assertEqual(len(lessons), 3)
        self.assertTrue(
            all(
                not x.learner_visible and x.review_status == "review_required"
                for x in lessons
            )
        )
        self.assertTrue(
            all(
                x.training_eligibility == "blocked_pending_rights_and_dataset_approval"
                for x in lessons
            )
        )

    def test_synthetic_examples_score_but_never_award_mastery(self):
        for module in modules():
            for example in module["examples"]:
                grade = grade_example(module["id"], example["id"], example["expected"])
                self.assertTrue(grade["fixture_passed"])
                self.assertFalse(grade["mastery_awarded"])
                self.assertFalse(grade["training_started"])
        self.assertFalse(
            grade_example(
                "WEB-102", "debug-practice", ["normalize_units", "guard_empty"]
            )["fixture_passed"]
        )
        self.assertFalse(
            grade_example(
                "WEB-103",
                "procedure-practice",
                ["validate_input", "select_fixture", "build_report", "verify_report"],
            )["fixture_passed"]
        )
        self.assertFalse(
            grade_example(
                "WEB-101", "facts-practice", [["Nacre Lab", "operates", "Vault-A"]]
            )["fixture_passed"]
        )
        with self.assertRaises(ValueError):
            grade_example("WEB-103", "procedure-practice", ["repeat", "repeat"])

    def test_public_projection_has_no_source_or_scores(self):
        self.assertTrue(
            all(
                r["verified_mastery"] is None and r["authorized_external_rows"] is None
                for r in public_summary()
            )
        )
        self.assertNotIn("expected", json.dumps(public_summary()))
        self.assertNotIn("fictional", json.dumps(public_summary()).lower())

    def test_review_preflight_requires_independent_host_trust(self):
        now = datetime(2026, 12, 28, tzinfo=UTC)
        payload = seal(fixture_receipt())
        self.assertFalse(
            review_training_candidate("WEB-102", payload, now=now)[
                "training_candidate_accepted"
            ]
        )
        result = review_training_candidate(
            "WEB-102", payload, now=now, trusted_review_verifier=lambda _: True
        )
        self.assertTrue(result["training_candidate_accepted"])
        self.assertFalse(result["optimizer_authorized"])
        self.assertFalse(result["training_started"])
        self.assertNotIn("fictional", json.dumps(result))
        self.assertFalse(
            review_training_candidate(
                "WEB-101", payload, now=now, trusted_review_verifier=lambda _: True
            )["training_candidate_accepted"]
        )

    def test_actual_source_producer_receipts_bind_expected_module(self):
        from tests import test_authorized_web_ingestion as ingestion_tests

        helper = ingestion_tests.WebIngestionTests()
        helper.setUp()
        try:
            cases = (
                ("WEB-101", "wikipedia", "json", None),
                ("WEB-102", "reddit", "json", None),
                (
                    "WEB-103",
                    "youtube",
                    "vtt",
                    "WEBVTT\n\n00:00.000 --> 00:10.000\n" + ingestion_tests.SOURCE,
                ),
            )
            for module_id, provider, fmt, raw in cases:
                with self.subTest(module=module_id):
                    helper.source(provider, fmt, raw)
                    receipt = helper.run_review()
                    blocked = review_training_candidate(
                        module_id, receipt, now=helper.now
                    )
                    self.assertFalse(blocked["training_candidate_accepted"])
                    result = review_training_candidate(
                        module_id,
                        receipt,
                        now=helper.now,
                        trusted_review_verifier=lambda received, receipt=receipt: (
                            received == receipt
                        ),
                    )
                    self.assertTrue(result["training_candidate_accepted"])
                    self.assertFalse(result["optimizer_authorized"])
        finally:
            helper.tearDown()

    def test_tamper_holdout_expiry_and_permission_are_blocked(self):
        now = datetime(2026, 12, 28, tzinfo=UTC)
        payload = seal(fixture_receipt())
        self.assertFalse(
            review_training_candidate(
                "WEB-102",
                {**payload, "facts": ["tampered"]},
                now=now,
                trusted_review_verifier=lambda _: True,
            )["training_candidate_accepted"]
        )
        for change in (
            {"split": "holdout"},
            {"production_ready": True},
            {"raw_content_exported": True},
            {
                "rights": {
                    **payload["rights"],
                    "expires_at": "2020-01-01T00:00:00+00:00",
                }
            },
            {"rights": {**payload["rights"], "training_consent": False}},
        ):
            with self.subTest(change=change):
                self.assertFalse(
                    review_training_candidate(
                        "WEB-102",
                        seal({**payload, **change}),
                        now=now,
                        trusted_review_verifier=lambda _: True,
                    )["training_candidate_accepted"]
                )


if __name__ == "__main__":
    unittest.main()
