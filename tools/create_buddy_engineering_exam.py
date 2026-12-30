"""Create a fresh Buddy engineering exam for one exact repository test cycle.

The private answer key remains in the local instructor SQLite ledger. Only the
student question set is written to the export file.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Sequence

from buddy.learning.engineering_competency import (
    create_repository_test_exam,
    default_database_path,
    exam_for_student,
)


def write_student_exam(
    *,
    repository: str,
    branch: str,
    commit_sha: str,
    run_id: int,
    candidate_id: str,
    output: Path,
    database: Path | None = None,
) -> dict[str, object]:
    """Persist the question-only export and keep the answer key in the local DB."""
    exam = create_repository_test_exam(
        repository,
        branch,
        commit_sha,
        run_id,
        database or default_database_path(),
    )
    student_payload = exam_for_student(exam, candidate_id=candidate_id)
    output = output.expanduser()
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    output.write_text(
        json.dumps(student_payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if os.name == "posix":
        os.chmod(output.parent, 0o700)
        os.chmod(output, 0o600)
    return {
        "exam_id": exam.cycle_id,
        "cycle_id": exam.cycle_id,
        "candidate_id": candidate_id,
        "question_count": len(exam.questions),
        "question_set_sha256": exam.question_set_sha256,
        "student_export": str(output.resolve()),
        "answer_key_storage": str((database or default_database_path()).expanduser()),
        "answer_key_exported": False,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, help="owner/repository")
    parser.add_argument("--branch", required=True)
    parser.add_argument("--commit-sha", required=True, help="exact 40-character commit SHA")
    parser.add_argument("--run-id", required=True, type=int, help="GitHub Actions or test-run ID")
    parser.add_argument("--candidate-id", default="buddy")
    parser.add_argument("--database", type=Path, default=None, help="private local instructor ledger")
    parser.add_argument("--output", type=Path, default=None, help="question-only JSON export")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    default_output = (
        Path.home()
        / ".dreamco"
        / "engineering_exams"
        / f"{args.repository.replace('/', '_')}-{args.run_id}.json"
    )
    result = write_student_exam(
        repository=args.repository,
        branch=args.branch,
        commit_sha=args.commit_sha,
        run_id=args.run_id,
        candidate_id=args.candidate_id,
        output=args.output or default_output,
        database=args.database,
    )
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
