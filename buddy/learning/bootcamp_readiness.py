"""Strict, local-only lesson payload and independently approved execution audit.

A canonical catalog entry is not executable content. A trusted host must bind
reviewed source bytes and a separate approval to a bounded exercise. This
module deliberately does not download, execute code, or train models.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from buddy.learning.course_track_registry import CourseLesson, load_course_lessons
from buddy.learning.runtime_bridge import _course_is_study_ready


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lesson_revision(lesson: CourseLesson) -> str:
    return digest(json.dumps(asdict(lesson), sort_keys=True).encode())


@dataclass(frozen=True)
class Exercise:
    lesson_key: str
    revision: str
    source_id: str
    source_sha256: str
    prompt: str
    expected_integer: int

    def fingerprint(self) -> str:
        return digest(json.dumps(asdict(self), sort_keys=True).encode())


def key(lesson):
    return f"{lesson.track_id}:{lesson.lesson_id}"


def classify(lesson, exercise=None, source_bytes=None, verify_approval=None):
    """No candidate flag, digest alone, or self-declared license confers rights."""
    if not _course_is_study_ready(lesson):
        return "catalog_not_study_eligible"
    if exercise is None:
        return "missing_executable_payload"
    if not isinstance(exercise, Exercise):
        return "invalid_executable_payload"
    if (
        exercise.lesson_key != key(lesson)
        or exercise.revision != lesson_revision(lesson)
        or not isinstance(exercise.source_id, str)
        or not exercise.source_id.strip()
        or len(exercise.source_id) > 256
        or not isinstance(exercise.prompt, str)
        or not 10 <= len(exercise.prompt.strip()) <= 8192
        or type(exercise.expected_integer) is not int
        or abs(exercise.expected_integer) > 10**12
    ):
        return "invalid_executable_payload"
    if (
        not isinstance(source_bytes, bytes)
        or not source_bytes
        or len(source_bytes) > 1024 * 1024
        or exercise.source_sha256 != digest(source_bytes)
    ):
        return "source_missing_or_mismatched"
    if (
        verify_approval is None
        or verify_approval(
            key(lesson),
            exercise.revision,
            exercise.source_id,
            exercise.source_sha256,
            exercise.fingerprint(),
        )
        is not True
    ):
        return "independent_approval_required"
    return "executable_ready"


def evaluate_integer(exercise, response):
    """Exact numeric comparison, including false/true rejection; no model judge."""
    try:
        value = json.loads(response)
    except (TypeError, ValueError):
        return False
    return type(value) is int and value == exercise.expected_integer


def audit(lessons=None, bindings=None, verify_approval=None):
    rows = list(load_course_lessons() if lessons is None else lessons)
    if not rows:
        raise ValueError("empty catalog cannot establish readiness")
    if len({key(row) for row in rows}) != len(rows):
        raise ValueError("duplicate canonical lesson")
    bindings = {} if bindings is None else bindings
    counts = Counter()
    by_division = defaultdict(Counter)
    missing_payload = Counter()
    for row in rows:
        exercise, source = bindings.get(key(row), (None, None))
        state = classify(row, exercise, source, verify_approval)
        counts[state] += 1
        for division in set(row.division_targets) or {"unassigned"}:
            by_division[division][state] += 1
            if exercise is None:
                missing_payload[division] += 1
    ready = counts["executable_ready"]
    return {
        "schema": "dreamco.bootcamp_first_pass_readiness.v1",
        "catalog_records": len(rows),
        "tracks": len({row.track_id for row in rows}),
        "classification_counts": dict(sorted(counts.items())),
        "division_classification_counts": {
            name: dict(sorted(count.items()))
            for name, count in sorted(by_division.items())
        },
        "division_counts_overlap": True,
        "missing_payload_records": sum(
            key(row) not in bindings or bindings[key(row)][0] is None for row in rows
        ),
        "division_missing_payload_counts": dict(sorted(missing_payload.items())),
        "executable_first_pass_ready": ready,
        "readiness_rate": ready / len(rows),
        "attempt_count": None,
        "mastery_rate": None,
        "attempt_evidence_loaded": False,
        "status": (
            "blocked_no_executable_lessons"
            if not ready
            else "content_ready_requires_learner"
        ),
        "training_started": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--require-executable", action="store_true")
    args = parser.parse_args()
    report = audit()
    result = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8")
    else:
        print(result, end="")
    return (
        2
        if args.require_executable and not report["executable_first_pass_ready"]
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
