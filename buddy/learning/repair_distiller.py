"""Provenance-only distillation for repairs that passed isolated repository tests.

Raw failure traces and patches are deliberately never persisted here. They can
contain credentials, personal data, proprietary code, or other sensitive input.
The source PR and immutable SHAs remain the retrieval authority.
"""
from __future__ import annotations

import hashlib
import json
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
    if pytest_exit_code != 0:
        raise ValueError("Unsuccessful verification cannot be distilled.")
    if collected_tests < 1:
        raise ValueError("A zero-test collection cannot be distilled.")
    if passed_tests < 1:
        raise ValueError("At least one test must actually pass before distillation.")
    if skipped_tests < 0:
        raise ValueError("Skipped test count cannot be negative.")
    if not failure_traceback.strip() or not verified_patch.strip():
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
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
    return record
