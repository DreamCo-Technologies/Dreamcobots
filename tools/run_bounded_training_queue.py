"""Bounded, lease-safe executor for owner-approved PostgreSQL training jobs."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

from buddy.datasets.postgres_training_queue import PostgresTrainingQueue, TrainingQueueError
from buddy.datasets.transformers_runner import execute_job, TrainingExecutionError
from tools.execute_buddy_training_job import package_training_evidence, TrainingWorkerError


class QueueWorkerError(RuntimeError):
    """A queue job could not safely complete."""


class LeaseHeartbeat:
    def __init__(self, queue, masterbot_id, job_id, worker_id, lease_seconds):
        self.queue, self.masterbot_id = queue, masterbot_id
        self.job_id, self.worker_id, self.lease_seconds = job_id, worker_id, lease_seconds
        self.lost = threading.Event()
        self.stop_event = threading.Event()
        self.thread = None

    def _run(self):
        interval = max(10, self.lease_seconds // 3)
        while not self.stop_event.wait(interval):
            try:
                if not self.queue.heartbeat(self.masterbot_id, self.job_id, self.worker_id, self.lease_seconds):
                    self.lost.set()
                    return
            except Exception:
                self.lost.set()
                return

    def __enter__(self):
        self.thread = threading.Thread(target=self._run, name="dreamco-queue-lease-heartbeat", daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *_args):
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=5)


def run_bounded_queue(masterbot_id: int, worker_id: str, evidence_root: str | Path,
                      *, max_jobs: int = 1, lease_seconds: int = 1800, queue=None) -> dict[str, Any]:
    if isinstance(masterbot_id, bool) or not isinstance(masterbot_id, int) or not 1 <= masterbot_id <= 65:
        raise QueueWorkerError("masterbot_id_must_be_between_1_and_65")
    if not re.fullmatch(r"[A-Za-z0-9._:-]{3,120}", worker_id):
        raise QueueWorkerError("worker_id_invalid")
    if isinstance(max_jobs, bool) or not isinstance(max_jobs, int) or not 1 <= max_jobs <= 3:
        raise QueueWorkerError("max_jobs_must_be_between_1_and_3")
    if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 300 <= lease_seconds <= 7200:
        raise QueueWorkerError("lease_seconds_must_be_between_300_and_7200")
    if os.environ.get("DREAMCO_ALLOW_TRAINING_EXECUTION") != "1":
        raise QueueWorkerError("explicit_training_execution_enable_required")
    if queue is None:
        queue = PostgresTrainingQueue()

    root_arg = Path(evidence_root)
    if root_arg.is_symlink():
        raise QueueWorkerError("evidence_root_must_not_be_a_symlink")
    root = root_arg.resolve()
    root.mkdir(parents=True, exist_ok=True)
    completed = []
    for _ in range(max_jobs):
        leased = queue.lease_next(masterbot_id, worker_id, lease_seconds=lease_seconds)
        if leased is None:
            break
        job_id = str(leased["job_id"])
        if not re.fullmatch(r"train-[a-f0-9]{16}", job_id):
            queue.fail(masterbot_id, job_id, worker_id, "InvalidLeasedJobId")
            raise QueueWorkerError("leased_job_id_invalid")
        approval_id = str(leased["approval_ref"])
        manifest = leased["manifest"]
        if manifest.get("job_id") != job_id or manifest.get("masterbot_id") != masterbot_id:
            queue.fail(masterbot_id, job_id, worker_id, "LeasedManifestIdentityMismatch")
            raise QueueWorkerError("leased_manifest_identity_mismatch")
        if manifest.get("compute_approval_id") != approval_id:
            queue.fail(masterbot_id, job_id, worker_id, "ComputeApprovalReferenceMismatch")
            raise QueueWorkerError("leased_compute_approval_reference_mismatch")

        job_evidence = root / job_id
        if job_evidence.exists():
            queue.fail(masterbot_id, job_id, worker_id, "EvidenceDestinationAlreadyExists")
            raise QueueWorkerError("evidence_destination_already_exists")

        with tempfile.TemporaryDirectory(prefix=f"dreamco-{job_id}-") as temp_dir:
            temp_root = Path(temp_dir)
            manifest_path = temp_root / "job-manifest.json"
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            training_output = temp_root / "training-output"
            with LeaseHeartbeat(queue, masterbot_id, job_id, worker_id, lease_seconds) as heartbeat:
                try:
                    result = execute_job(
                        manifest_path, approval_id, training_output,
                        allow_model_download=os.environ.get("DREAMCO_ALLOW_MODEL_DOWNLOAD") == "1",
                    )
                    if heartbeat.lost.is_set():
                        raise QueueWorkerError("training_lease_heartbeat_lost")
                    package = package_training_evidence(result, job_evidence)
                    if heartbeat.lost.is_set():
                        raise QueueWorkerError("training_lease_heartbeat_lost_before_queue_completion")
                    evidence_result_path = job_evidence / "training-result.json"
                    evidence_bytes = evidence_result_path.read_bytes()
                    evidence_digest = hashlib.sha256(evidence_bytes).hexdigest()
                    if package.get("training_result_sha256") != evidence_digest:
                        raise QueueWorkerError("packaged_training_result_digest_mismatch")
                    durable_result = json.loads(evidence_bytes.decode("utf-8"))
                    queue.complete(masterbot_id, job_id, worker_id, durable_result)
                except Exception as exc:
                    queue.fail(masterbot_id, job_id, worker_id, type(exc).__name__)
                    raise
            completed.append({
                "job_id": job_id, "masterbot_id": masterbot_id, "queue_status": "COMPLETED",
                "training_status": package["status"], "evidence_path": str(job_evidence),
                "production_promoted": False, "independent_evaluation_required": True,
            })

    return {
        "schema": "dreamco.bounded_training_queue_run.v1",
        "masterbot_id": masterbot_id, "worker_id": worker_id, "jobs_limit": max_jobs,
        "jobs_completed": len(completed), "results": completed, "idle": not completed,
        "automatic_chaining_enabled": False, "production_promotion_enabled": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--masterbot-id", type=int, required=True, choices=range(1, 66))
    parser.add_argument("--worker-id", default=f"github-actions-{os.environ.get('GITHUB_RUN_ID', 'local')}")
    parser.add_argument("--evidence-root", default="artifacts/training-evidence/queue-run")
    parser.add_argument("--max-jobs", type=int, default=1, choices=range(1, 4))
    parser.add_argument("--lease-seconds", type=int, default=1800)
    args = parser.parse_args()
    try:
        result = run_bounded_queue(args.masterbot_id, args.worker_id, args.evidence_root,
                                   max_jobs=args.max_jobs, lease_seconds=args.lease_seconds)
    except (QueueWorkerError, TrainingQueueError, TrainingExecutionError, TrainingWorkerError) as exc:
        raise SystemExit(f"BLOCKED: {exc}") from None
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
