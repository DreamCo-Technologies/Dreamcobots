import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.run_buddy_training_queue_worker import QueueWorkerError, run_bounded_training_batch


class FakeQueue:
    def __init__(self, manifest, approval_ref="compute-approval-001"):
        self.manifest = manifest
        self.approval_ref = approval_ref
        self.completed = []
        self.failed = []
        self.heartbeats = 0
        self.leases = 0

    def lease_next(self, masterbot_id, worker_id, lease_seconds=900):
        self.leases += 1
        if self.leases > 1:
            return None
        return {
            "job_id": self.manifest["job_id"],
            "manifest": self.manifest,
            "approval_ref": self.approval_ref,
            "worker_id": worker_id,
        }

    def heartbeat(self, *args, **kwargs):
        self.heartbeats += 1
        return True

    def complete(self, masterbot_id, job_id, worker_id, result):
        self.completed.append(result)
        return {"status": "COMPLETED", "result_sha256": "a" * 64}

    def fail(self, masterbot_id, job_id, worker_id, error_type):
        self.failed.append(error_type)
        return {"status": "QUEUED"}


def manifest():
    return {
        "schema": "dreamco.model_training_job.v1",
        "job_id": "train-0123456789abcdef",
        "masterbot_id": 1,
        "compute_approval_id": "compute-approval-001",
    }


class BoundedTrainingQueueWorkerTests(unittest.TestCase):
    def setUp(self):
        # Never write test evidence into the repository's real evidence folder.
        evidence = tempfile.TemporaryDirectory()
        self.addCleanup(evidence.cleanup)
        self.approved_environment = {
            "DREAMCO_ALLOW_TRAINING_EXECUTION": "1",
            "DREAMCO_TRAINING_EVIDENCE_ROOT": evidence.name,
        }

    def test_completes_one_job_without_mastery_or_production_promotion(self):
        queue = FakeQueue(manifest())

        def execute_fn(job_path, approval_id, evidence_root, allow_model_download=False):
            self.assertEqual(json.loads(Path(job_path).read_text())["job_id"], "train-0123456789abcdef")
            self.assertEqual(approval_id, "compute-approval-001")
            evidence_root.mkdir(parents=True)
            result = {
                "schema": "dreamco.model_training_result.v3",
                "job_id": "train-0123456789abcdef",
                "masterbot_id": 1,
                "execution_status": "TRAINED_PENDING_INDEPENDENT_EVALUATION",
                "production_promoted": False,
            }
            (evidence_root / "training-result.json").write_text(json.dumps(result))

        with patch.dict(os.environ, self.approved_environment, clear=True):
            result = run_bounded_training_batch(1, "worker-001", queue=queue, execute_fn=execute_fn)

        self.assertEqual(result["jobs_completed"], 1)
        self.assertTrue(Path(result["jobs"][0]["evidence_root"]).is_dir())
        self.assertFalse(result["mastery_updated"])
        self.assertFalse(result["production_promoted"])
        self.assertFalse(result["automatic_chaining_enabled"])
        self.assertEqual(len(queue.completed), 1)
        self.assertEqual(queue.failed, [])

    def test_invalid_manifest_is_failed_and_never_executed(self):
        bad = manifest()
        bad["compute_approval_id"] = "different-approval"
        queue = FakeQueue(bad)
        called = []

        with patch.dict(os.environ, self.approved_environment, clear=True):
            with self.assertRaisesRegex(QueueWorkerError, "manifest_or_approval_invalid"):
                run_bounded_training_batch(1, "worker-001", queue=queue, execute_fn=lambda *a, **k: called.append(True))

        self.assertEqual(called, [])
        self.assertEqual(queue.failed, ["InvalidLeasedManifest"])

    def test_missing_execution_approval_blocks_queue_access(self):
        queue = FakeQueue(manifest())
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(QueueWorkerError, "explicit_training_execution_approval_required"):
                run_bounded_training_batch(1, "worker-001", queue=queue)
        self.assertEqual(queue.leases, 0)

    def test_rejects_unbounded_batch_limits(self):
        with patch.dict(os.environ, self.approved_environment, clear=True):
            with self.assertRaisesRegex(QueueWorkerError, "max_jobs"):
                run_bounded_training_batch(1, "worker-001", max_jobs=4, queue=FakeQueue(manifest()))

    def test_does_not_complete_result_claiming_promotion_or_evaluation(self):
        queue = FakeQueue(manifest())

        def execute_fn(job_path, approval_id, evidence_root, allow_model_download=False):
            evidence_root.mkdir(parents=True)
            result = {
                "schema": "dreamco.model_training_result.v3",
                "job_id": "train-0123456789abcdef",
                "masterbot_id": 1,
                "execution_status": "COMPLETED",
                "production_promoted": True,
            }
            (evidence_root / "training-result.json").write_text(json.dumps(result))

        with patch.dict(os.environ, self.approved_environment, clear=True):
            with self.assertRaisesRegex(QueueWorkerError, "independent_evaluation_boundary"):
                run_bounded_training_batch(1, "worker-001", queue=queue, execute_fn=execute_fn)

        self.assertEqual(queue.completed, [])
        self.assertEqual(queue.failed, ["QueueWorkerError"])


if __name__ == "__main__":
    unittest.main()
