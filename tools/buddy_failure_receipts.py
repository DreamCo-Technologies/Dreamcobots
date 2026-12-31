"""Bounded, local-first failure observation receipt ledger; never an execution grant."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "dreamco.failure_recovery_receipts.v1"
MAX_RECEIPTS = 1000
MAX_BYTES = 2 * 1024 * 1024
REPOSITORY = "DreamCo-Technologies/Dreamcobots"
ACCEPTED = {"failure", "timed_out", "action_required"}
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
NUMBER = re.compile(r"[1-9][0-9]{0,19}")
ROW_FIELDS = {
    "receipt_id",
    "repository",
    "run_id",
    "head_sha",
    "job_id",
    "conclusion",
    "root_candidate_id",
    "observation_state",
    "repair_verified",
    "training_eligible",
}


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _numeric(value: Any) -> str:
    result = str(value or "")
    if not NUMBER.fullmatch(result):
        raise ValueError("Expected positive numeric metadata identity")
    return result


def _identity(repository: str, run_id: str, head_sha: str, job_id: str) -> str:
    return _sha(f"{repository}|{run_id}|{head_sha}|{job_id}")


def empty_ledger() -> dict[str, Any]:
    return {"schema": SCHEMA, "receipts": []}


def validate_ledger(value: Any) -> dict[str, Any]:
    """Validate bounded shape and exact identities; local state is not authenticated."""
    if not isinstance(value, dict) or set(value) != {"schema", "receipts"}:
        raise ValueError("Invalid receipt ledger shape")
    rows = value.get("receipts")
    if (
        value.get("schema") != SCHEMA
        or not isinstance(rows, list)
        or len(rows) > MAX_RECEIPTS
    ):
        raise ValueError("Invalid receipt schema or capacity")
    seen = set()
    jobs_seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != ROW_FIELDS:
            raise ValueError("Unexpected receipt fields")
        if (
            row["repository"] != REPOSITORY
            or not isinstance(row["head_sha"], str)
            or not SHA.fullmatch(row["head_sha"])
            or row["conclusion"] not in ACCEPTED
            or row["repair_verified"] is not False
            or row["training_eligible"] is not False
        ):
            raise ValueError(
                "Invalid observation identity or prohibited evidence claim"
            )
        run_id, job_id = _numeric(row["run_id"]), _numeric(row["job_id"])
        identity = _identity(REPOSITORY, run_id, row["head_sha"], job_id)
        if (
            row["receipt_id"] != identity
            or identity in seen
            or (run_id, job_id) in jobs_seen
        ):
            raise ValueError("Duplicate or inconsistent observation identity")
        seen.add(identity)
        jobs_seen.add((run_id, job_id))
        group = row["root_candidate_id"]
        state = row["observation_state"]
        if state == "UNCONFIRMED_SIGNATURE_CANDIDATE":
            if not isinstance(group, str) or not re.fullmatch(
                r"rc-[0-9a-f]{20}", group
            ):
                raise ValueError("Invalid candidate signature group")
        elif state != "NEEDS_TRUSTED_LOG" or group is not None:
            raise ValueError("Unknown observation state")
    return value


def reconcile(
    ledger: dict[str, Any], run: dict[str, Any], *, exact_fetch_performed: bool = False
) -> dict[str, Any]:
    """Idempotently record observations; only this invocation's fetch may suggest grouping."""
    validate_ledger(ledger)
    run_id = _numeric(run.get("id") or run.get("databaseId"))
    head = run.get("headSha")
    if (
        run.get("repository") != REPOSITORY
        or not isinstance(head, str)
        or not SHA.fullmatch(head)
        or run.get("url") != f"https://github.com/{REPOSITORY}/actions/runs/{run_id}"
        or run.get("conclusion") not in ACCEPTED
    ):
        raise ValueError("Run does not have exact canonical failed-run identity")
    jobs = run.get("jobs")
    if not isinstance(jobs, list) or len(jobs) > 100:
        raise ValueError("Invalid or oversized job inventory")
    result = {row["receipt_id"]: dict(row) for row in ledger["receipts"]}
    for job in jobs:
        if job.get("conclusion") not in ACCEPTED:
            continue
        job_id = _numeric(job.get("databaseId") or job.get("id"))
        identity = _identity(REPOSITORY, run_id, head, job_id)
        digest = job.get("sanitized_error_signature")
        group = None
        if (
            exact_fetch_performed
            and job.get("log_fetch_status") == "EXACT_JOB_LOG_DIGEST"
            and isinstance(digest, str)
            and DIGEST.fullmatch(digest)
        ):
            group = "rc-" + _sha(f"{REPOSITORY.lower()}|{digest}")[:20]
        row = {
            "receipt_id": identity,
            "repository": REPOSITORY,
            "run_id": run_id,
            "head_sha": head,
            "job_id": job_id,
            "conclusion": job["conclusion"],
            "root_candidate_id": group,
            "observation_state": (
                "UNCONFIRMED_SIGNATURE_CANDIDATE" if group else "NEEDS_TRUSTED_LOG"
            ),
            "repair_verified": False,
            "training_eligible": False,
        }
        prior = result.get(identity)
        if prior:
            if prior["conclusion"] != row["conclusion"]:
                raise ValueError("Conflicting exact job conclusion")
            if (
                prior["root_candidate_id"]
                and group
                and prior["root_candidate_id"] != group
            ):
                raise ValueError("Conflicting candidate digest for same job")
            if prior["root_candidate_id"]:
                continue
        result[identity] = row
    updated = {
        "schema": SCHEMA,
        "receipts": sorted(result.values(), key=lambda row: row["receipt_id"]),
    }
    return validate_ledger(updated)


def load_ledger(path: Path) -> dict[str, Any]:
    if not path.exists():
        return empty_ledger()
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Receipt ledger exceeds size bound")
    return validate_ledger(json.loads(raw))


def save_ledger(path: Path, ledger: dict[str, Any]) -> None:
    """Atomic replace on a single-writer local workspace; never silently evict records."""
    validate_ledger(ledger)
    raw = (json.dumps(ledger, sort_keys=True, indent=2) + "\n").encode()
    if len(raw) > MAX_BYTES:
        raise ValueError("Receipt ledger exceeds size bound")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".failure-receipts-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
