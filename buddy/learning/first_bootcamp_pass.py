"""First-pass inventory and host-mediated, evidence-bound attempt receipts.

No model/provider execution is performed here. A trusted host must independently
verify authorization and evaluate a real learner response; curriculum plans and
reference solutions are not attempts. SQLite is private host storage.
"""

import hashlib
import json
import sqlite3
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict

from buddy.learning.bootcamp_readiness import classify, evaluate_integer, key
from buddy.learning.course_track_registry import CourseLesson, load_course_lessons
from buddy.learning.runtime_bridge import _course_is_study_ready


def lesson_revision(lesson: CourseLesson) -> str:
    return hashlib.sha256(
        json.dumps(asdict(lesson), sort_keys=True).encode()
    ).hexdigest()


def inventory(lessons=None):
    rows = list(load_course_lessons() if lessons is None else lessons)
    ready = sum(_course_is_study_ready(row) for row in rows)
    return {
        "catalog_records": len(rows),
        "tracks": len({row.track_id for row in rows}),
        "content_status_counts": dict(
            sorted(Counter(row.content_status for row in rows).items())
        ),
        "study_content_ready": ready,
        "executable_first_pass_ready": 0,
        "attempts_from_inventory": 0,
        "status": "blocked_no_verified_learner_and_evaluator_binding",
        "training_started": False,
    }


class FirstPassReceipts:
    """Exactly-once independent response evaluation; no automatic retry or execution.

    The trusted host supplies both an approval verifier and an evaluator which
    independently validate the revision, learner, evaluator and evidence. An
    interrupted reservation remains unresolved until separately reconciled.
    """

    def __init__(self, db: sqlite3.Connection):
        self.db = db
        db.execute(
            """CREATE TABLE IF NOT EXISTS first_pass_receipts (
            run_id TEXT, learner TEXT, lesson TEXT, revision TEXT, status TEXT,
            response_sha256 TEXT, evidence_ref TEXT,
            PRIMARY KEY (run_id, learner, lesson, revision))"""
        )
        db.commit()

    def progress(self, run_id, learner, lessons):
        """Count only current unique canonical revisions for this learner/run."""
        current = {(key(row), lesson_revision(row)) for row in lessons}
        rows = self.db.execute(
            "SELECT lesson, revision, status FROM first_pass_receipts WHERE run_id=? AND learner=?",
            (run_id, learner),
        )
        counts = Counter(
            status for lesson, revision, status in rows if (lesson, revision) in current
        )
        attempts = counts["attempt_passed"] + counts["attempt_failed"]
        return {
            "catalog_records": len(current),
            "verified_attempts": attempts,
            "passed": counts["attempt_passed"],
            "failed": counts["attempt_failed"],
            "pending": counts["pending_evaluation"],
            "attempt_coverage_rate": attempts / len(current) if current else None,
            "first_attempt_pass_rate": (
                counts["attempt_passed"] / attempts if attempts else None
            ),
            "mastery_rate": None,
        }

    def accept_response(
        self,
        *,
        run_id: str,
        learner: str,
        lesson: CourseLesson,
        response: str,
        evidence_ref: str,
        authorize: Callable[[str, str, str, str, str, str], bool],
        evaluate: Callable[[CourseLesson, str, str, str, str], bool],
        exercise=None,
        source_bytes=None,
        verify_approval=None,
    ) -> str:
        if not all(
            isinstance(v, str) and v.strip() and len(v) <= 256
            for v in (run_id, learner, evidence_ref)
        ):
            raise ValueError("bounded identity and evidence reference required")
        if (
            not isinstance(response, str)
            or not response.strip()
            or len(response.encode()) > 65536
        ):
            raise ValueError("bounded nonempty learner response required")
        revision = lesson_revision(lesson)
        receipt_key = (
            run_id,
            learner,
            f"{lesson.track_id}:{lesson.lesson_id}",
            revision,
        )
        response_hash = hashlib.sha256(response.encode()).hexdigest()
        if (
            classify(lesson, exercise, source_bytes, verify_approval)
            != "executable_ready"
            or authorize(*receipt_key, evidence_ref, response_hash) is not True
        ):
            return "blocked"
        with self.db:
            inserted = self.db.execute(
                "INSERT OR IGNORE INTO first_pass_receipts VALUES (?, ?, ?, ?, 'pending_evaluation', ?, ?)",
                (*receipt_key, response_hash, evidence_ref),
            ).rowcount
        if not inserted:
            # Never silently retry an interrupted evaluator or overwrite the first result.
            existing = self.db.execute(
                "SELECT status, response_sha256, evidence_ref FROM first_pass_receipts WHERE run_id=? AND learner=? AND lesson=? AND revision=?",
                receipt_key,
            ).fetchone()
            if existing[1:] != (response_hash, evidence_ref):
                raise ValueError("conflicting first response receipt")
            return str(existing[0])
        verdict = evaluate(lesson, response, evidence_ref, run_id, learner)
        if type(verdict) is bool:
            verdict = verdict and evaluate_integer(exercise, response)
        if type(verdict) is not bool:
            raise ValueError("independent evaluator must return a boolean")
        status = "attempt_passed" if verdict else "attempt_failed"
        with self.db:
            self.db.execute(
                "UPDATE first_pass_receipts SET status=? WHERE run_id=? AND learner=? AND lesson=? AND revision=? AND status='pending_evaluation'",
                (status, *receipt_key),
            )
        return status


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2, sort_keys=True))
