"""Run a bounded batch of explicitly approved PostgreSQL division-training jobs.

This worker never promotes models or updates mastery. It leases jobs from the
existing division-scoped PostgreSQL queue and records immutable training
evidence before completing a queue item.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable

from buddy.datasets.postgres_training_queue import PostgresTrainingQueue, TrainingQueueError
from tools.execute_buddy_training_job import (
    TrainingWorkerError,
    execute_approved_training_job,
)


class QueueWorkerError(RuntimeError):
    """A bounded queue-worker invocation failed closed."""


def _validate_limits(max_jobs: int, max_runtime_seconds: int, masterbot_id: int, worker_id: str) -> None:
    if isinstance(max_jobs, bool) or not isinstance(max_jobs, int) or not 1 <= max_jobs <= 3:
        raise QueueWorkerError("max_jobs_must_be_between_1_and_3")
    if isinstance(max_runtime_seconds, bool) or not isinstance(max_runtime_seconds, int) or not 60 <= max_runtime_seconds <= 21600:
        raise QueueWorkerError("max_runtime_seconds_must_be_between_60_and_21600")
    if isinstance(masterbot_id, bool) or not isinstance(masterbot_id, int) or not 1 <= masterbot_id <= 65:
        raise QueueWorkerError("masterbot_id_must_be_between_1_and_65")
    if not re.fullmatch(r"[A-Za-z0-9._:-]{3,120}", worker_id):
        raise QueueWorkerError("worker_id_invalid")


def run_bounded_training_batch(
    masterbot_id: int,
    worker_id: str,
    *,
    max_jobs: int = 1,
    max_runtime_seconds: int = 21600,
    allow_model_download: bool = False,
    queue: Any | None = None,
    execute_fn: Callable[..., dict[str, Any]] = execute_approved_training_job,
    monotonic: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Lease and execute at most max_jobs; the runtime budget stops additional job starts."""
    _validate_limits(max_jobs, max_runtime_seconds, masterbot_id, worker_id)
    if os.environ.get("DREAMCO_ALLOW_TRAINING_EXECUTION") != "1":
        raise QueueWorkerError("explicit_training_execution_approval_required")
    queue = queue or PostgresTrainingQueue()
    deadline = monotonic() + max_runtime_seconds
    completed: list[dict[str, Any]] = []

    for _ in range(max_jobs):
        if monotonic() >= deadline:
            break
        lease_seconds = 900
        try:
            lease = queue.lease_next(masterbot_id, worker_id, lease_seconds=lease_seconds)
        except TrainingQueueError as exc:
            raise QueueWorkerError(str(exc)) from None
        if lease is None:
            break

        job_id = str(lease.get("job_id", ""))
        manifest = lease.get("manifest")
        approval_ref = str(lease.get("approval_ref", ""))
        if (
            not re.fullmatch(r"train-[a-f0-9]{16}", job_id)
            or not isinstance(manifest, dict)
            or manifest.get("job_id") != job_id
            or manifest.get("masterbot_id") != masterbot_id
            or not approval_ref
            or approval_ref != manifest.get("compute_approval_id")
        ):
            try:
                queue.fail(masterbot_id, job_id, worker_id, "InvalidLeasedManifest")
            except Exception as fail_exc:
                raise QueueWorkerError(
                    f"leased_job_manifest_invalid_and_queue_failure_record_failed:{type(fail_exc).__name__}"
                ) from None
            raise QueueWorkerError("leased_job_manifest_or_approval_invalid")

        stop_heartbeat = threading.Event()
        lease_lost = threading.Event()

        def heartbeat_loop() -> None:
            while not stop_heartbeat.wait(60):
                try:
                    if not queue.heartbeat(masterbot_id, job_id, worker_id, lease_seconds):
                        lease_lost.set()
                        return
                except Exception as exc:  # record the type only; never hide the lease failure
                    lease_lost.set()
                    return

        heartbeat = threading.Thread(target=heartbeat_loop, name=f"heartbeat-{job_id}", daemon=True)
        heartbeat.start()
        try:
            with tempfile.TemporaryDirectory(prefix="dreamco-training-job-") as temp:
                manifest_path = Path(temp) / "approved-job.json"
                manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
                evidence_base = Path(os.environ.get("DREAMCO_TRAINING_EVIDENCE_ROOT", "artifacts/training-evidence")).resolve()
                evidence_root = evidence_base / job_id
                if evidence_root.exists():
                    raise QueueWorkerError("training_evidence_destination_already_exists")
                evidence_base.mkdir(parents=True, exist_ok=True)
                execute_fn(
                    manifest_path,
                    approval_ref,
                    evidence_root,
                    allow_model_download=allow_model_download,
                )
                if lease_lost.is_set():
                    raise QueueWorkerError("training_job_lease_lost_during_execution")
                result_path = evidence_root / "training-result.json"
                if not result_path.is_file():
                    raise QueueWorkerError("training_evidence_result_missing")
                result = json.loads(result_path.read_text(encoding="utf-8"))
                if (
                    result.get("schema") != "dreamco.model_training_result.v3"
                    or result.get("execution_status") != "TRAINED_PENDING_INDEPENDENT_EVALUATION"
                    or result.get("production_promoted") is not False
                    or result.get("job_id") != job_id
                    or result.get("masterbot_id") != masterbot_id
                ):
                    raise QueueWorkerError("training_result_failed_independent_evaluation_boundary")
                if lease_lost.is_set():
                    raise QueueWorkerError("training_job_lease_lost_before_completion")
                queue_result = queue.complete(masterbot_id, job_id, worker_id, result)
                completed.append({
                    "job_id": job_id,
                    "queue_status": queue_result.get("status"),
                    "result_sha256": queue_result.get("result_sha256"),
                    "training_status": "TRAINED_PENDING_INDEPENDENT_EVALUATION",
                    "evidence_root": str(evidence_root),
                    "production_promoted": False,
                })
        except Exception as exc:
            stop_heartbeat.set()
            heartbeat.join(timeout=5)
            if not lease_lost.is_set():
                try:
                    queue.fail(masterbot_id, job_id, worker_id, type(exc).__name__)
                except Exception as fail_exc:
                    raise QueueWorkerError(
                        f"training_job_failed:{type(exc).__name__};queue_failure_record_failed:{type(fail_exc).__name__}"
                    ) from None
            if isinstance(exc, QueueWorkerError):
                raise
            raise QueueWorkerError(f"training_job_failed:{type(exc).__name__}") from None
        finally:
            stop_heartbeat.set()
            heartbeat.join(timeout=5)

    return {
        "schema": "dreamco.training_queue_batch_result.v1",
        "masterbot_id": masterbot_id,
        "worker_id": worker_id,
        "jobs_limit": max_jobs,
        "jobs_completed": len(completed),
        "jobs": completed,
        "mastery_updated": False,
        "production_promoted": False,
        "automatic_chaining_enabled": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--masterbot-id", type=int, required=True, choices=range(1, 66))
    parser.add_argument("--worker-id", required=True)
    parser.add_argument("--max-jobs", type=int, default=1, choices=range(1, 4))
    parser.add_argument("--max-runtime-seconds", type=int, default=21600)
    parser.add_argument("--allow-model-download", action="store_true")
    args = parser.parse_args()
    result = run_bounded_training_batch(
        args.masterbot_id,
        args.worker_id,
        max_jobs=args.max_jobs,
        max_runtime_seconds=args.max_runtime_seconds,
        allow_model_download=args.allow_model_download,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
