"""Provenance-backed distillation for repairs that passed isolated repository tests."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SECRET_PATTERNS = (
    re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[A-Za-z0-9._~+/=-]+"),
    re.compile(r"(?i)((?:api[_-]?key|token|password|secret)\s*[=:]\s*)[^\s,;]+"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
)


def _redact(value: str) -> str:
    for pattern in _SECRET_PATTERNS:
        value = pattern.sub(r"\1[REDACTED]" if pattern.groups else "[REDACTED]", value)
    return value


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
    pytest_exit_code: int,
) -> dict[str, Any]:
    """Append one lesson only after an explicit non-empty, successful pytest receipt."""
    if pytest_exit_code != 0:
        raise ValueError("Unsuccessful verification cannot be distilled.")
    if collected_tests < 1:
        raise ValueError("A zero-test collection cannot be distilled.")
    if not failure_traceback.strip() or not verified_patch.strip():
        raise ValueError("Both an observed failure trace and a verified patch are required.")
    trace = _redact(failure_traceback)
    patch = _redact(verified_patch)
    if "[REDACTED]" in patch or "[REDACTED]" in trace:
        raise ValueError("Potential secret detected; lesson requires manual sanitization.")
    if len(patch) > 16000:
        raise ValueError("Patch exceeds the 16 KB lesson limit; split it before distillation.")
    trace = trace[-8000:]
    patch_sha = hashlib.sha256(patch.encode("utf-8")).hexdigest()
    trace_sha = hashlib.sha256(trace.encode("utf-8")).hexdigest()
    identity = f"{repository}:{pr_number}:{source_head_sha}:{base_sha}:{verified_commit_sha}:{patch_sha}"
    receipt_sha = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    record = {
        "schema_version": 1,
        "lesson_id": f"dreamco-pr-heal-{receipt_sha[:20]}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "repository": repository,
            "pr": pr_number,
            "head_sha": source_head_sha,
            "base_sha": base_sha,
            "verified_commit": verified_commit_sha,
        },
        "root_cause_categories": sorted(set(root_cause_categories)),
        "failure_traceback": trace,
        "verified_patch": patch,
        "verification": {
            "command": "python -m pytest --collect-only -q && python -m pytest -q --tb=short",
            "collected_tests": collected_tests,
            "exit_code": pytest_exit_code,
            "claim": "pytest passed in isolated worktree before lesson append",
        },
        "provenance": {
            "patch_sha256": patch_sha,
            "trace_sha256": trace_sha,
            "receipt_sha256": receipt_sha,
        },
        "rights_status": "REVIEW_REQUIRED_BEFORE_MODEL_TRAINING",
        "training_status": "VERIFIED_REPAIR_CANDIDATE_NOT_YET_TRAINED",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
    return record
