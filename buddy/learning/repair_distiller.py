"""Provenance-only distillation for repairs that passed isolated repository tests.

Raw failure traces and patches are deliberately never persisted here. They can
contain credentials, personal data, proprietary code, or other sensitive input.
The source PR and immutable SHAs remain the retrieval authority.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def distill_verified_repair(
    *,
    output_path: Path,
    repository: str,
    pr_number: int,
    source_head_sha: str,
    base_sha: str,
    verified_commit_sha: str,
    root_cause_categories: list[str],
    failure_traceback: str,
    verified_patch: str,
    collected_tests: int,
    passed_tests: int,
    skipped_tests: int,
    pytest_exit_code: int,
) -> dict[str, Any]:
    """Append a provenance-only lesson after an explicit non-empty passing test receipt."""
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Repository must be an owner/name slug.")
    if isinstance(pr_number, bool) or not isinstance(pr_number, int) or pr_number < 1:
        raise ValueError("PR number must be a positive integer.")
    for label, sha in (("source head", source_head_sha), ("base", base_sha), ("verified commit", verified_commit_sha)):
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise ValueError(f"{label} SHA must be a full 40-character lowercase Git SHA.")
    if pytest_exit_code != 0:
        raise ValueError("Unsuccessful verification cannot be distilled.")
    if isinstance(collected_tests, bool) or not isinstance(collected_tests, int) or collected_tests < 1:
        raise ValueError("A zero-test collection cannot be distilled.")
    if isinstance(passed_tests, bool) or not isinstance(passed_tests, int):
        raise ValueError("Passed test count must be an integer.")
    if isinstance(skipped_tests, bool) or not isinstance(skipped_tests, int):
        raise ValueError("Skipped test count must be an integer.")
    if passed_tests < 1:
        raise ValueError("At least one test must actually pass before distillation.")
    if skipped_tests < 0:
        raise ValueError("Skipped test count cannot be negative.")
    if not root_cause_categories or any(not isinstance(item, str) or not item.strip() for item in root_cause_categories):
        raise ValueError("At least one non-empty root-cause category is required.")
    if not isinstance(failure_traceback, str) or not failure_traceback.strip() or not isinstance(verified_patch, str) or not verified_patch.strip():
        raise ValueError("Both an observed failure trace and a verified patch are required.")
    trace_sha = _sha256(failure_traceback)
    patch_sha = _sha256(verified_patch)
    identity = (
        f"{repository}:{pr_number}:{source_head_sha}:{base_sha}:"
        f"{verified_commit_sha}:{trace_sha}:{patch_sha}"
    )
    receipt_sha = _sha256(identity)
    record = {
        "schema_version": 2,
        "lesson_id": f"dreamco-pr-heal-{receipt_sha[:20]}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "repository": repository,
            "pr": pr_number,
            "head_sha": source_head_sha,
            "base_sha": base_sha,
            "verified_commit": verified_commit_sha,
            "retrieval": "Retrieve the failure trace from workflow runs for the source PR head SHA; retrieve the verified patch from the immutable verified commit SHA. Do not copy raw content into this lesson.",
        },
        "root_cause_categories": sorted(set(root_cause_categories)),
        "verification": {
            "command": "python -m pytest --collect-only -q && python -m pytest -q --tb=short",
            "collected_tests": collected_tests,
            "passed_tests": passed_tests,
            "skipped_tests": skipped_tests,
            "exit_code": pytest_exit_code,
            "claim": "pytest passed in isolated worktree before lesson append",
        },
        "provenance": {
            "patch_sha256": patch_sha,
            "trace_sha256": trace_sha,
            "receipt_sha256": receipt_sha,
        },
        "data_handling": {
            "raw_failure_trace_persisted": False,
            "raw_patch_persisted": False,
            "reason": "Raw traces and patches may contain secrets, personal data, or proprietary content.",
        },
        "rights_status": "REVIEW_REQUIRED_BEFORE_MODEL_TRAINING",
        "training_status": "VERIFIED_REPAIR_METADATA_NOT_YET_TRAINED",
    }
    if output_path.is_symlink():
        raise ValueError("Refusing to append to a symlinked lesson file.")
    for parent in (output_path.parent, *output_path.parent.parents):
        if parent.is_symlink():
            raise ValueError("Refusing to append through a symlinked lesson directory.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # Make retries idempotent: the same immutable evidence identity is written once.
    if output_path.exists():
        if not output_path.is_file():
            raise ValueError("Lesson output path is not a regular file.")
        for line_number, line in enumerate(output_path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                existing = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Existing lesson file is malformed at line {line_number}.") from exc
            if not isinstance(existing, dict):
                raise ValueError(f"Existing lesson entry at line {line_number} is not an object.")
            if existing.get("lesson_id") == record["lesson_id"]:
                return existing
    with output_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
        stream.flush()
    return record
