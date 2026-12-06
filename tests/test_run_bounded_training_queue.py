import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.run_bounded_training_queue import QueueWorkerError, run_bounded_queue


class FakeQueue:
    def __init__(self, manifest):
        self.manifest = manifest
        self.leased = False
        self.completed = []
        self.failed = []
        self.heartbeats = []

    def lease_next(self, masterbot_id, worker_id, lease_seconds):
        if self.leased:
            return None
        self.leased = True
        return {"job_id": self.manifest["job_id"], "approval_ref": self.manifest["compute_approval_id"],
                "manifest": self.manifest}

    def heartbeat(self, *args):
        self.heartbeats.append(args)
        return True

    def complete(self, *args):
        self.completed.append(args)
        return {"status": "COMPLETED"}

    def fail(self, *args):
        self.failed.append(args)
        return {"status": "QUEUED"}


def approved_manifest():
    return {"schema": "dreamco.model_training_job.v1", "job_id": "train-0123456789abcdef",
            "masterbot_id": 7, "compute_approval_id": "approval-123456",
            "execution_status": "NOT_EXECUTED"}


class BoundedQueueWorkerTests(unittest.TestCase):
    def test_requires_explicit_training_enable(self):
        queue = FakeQueue(approved_manifest())
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(QueueWorkerError, "explicit_training_execution_enable"):
                run_bounded_queue(7, "worker-01", tempfile.mkdtemp(), queue=queue)
        self.assertFalse(queue.leased)

    def test_enforces_small_finite_job_budget(self):
        queue = FakeQueue(approved_manifest())
        with patch.dict(os.environ, {"DREAMCO_ALLOW_TRAINING_EXECUTION": "1"}):
            with self.assertRaisesRegex(QueueWorkerError, "max_jobs"):
                run_bounded_queue(7, "worker-01", tempfile.mkdtemp(), max_jobs=99, queue=queue)
        self.assertFalse(queue.leased)

    def test_rejects_mismatched_leased_manifest_and_fails_lease(self):
        manifest = approved_manifest()
        manifest["masterbot_id"] = 8
        queue = FakeQueue(manifest)
        with patch.dict(os.environ, {"DREAMCO_ALLOW_TRAINING_EXECUTION": "1"}):
            with self.assertRaisesRegex(QueueWorkerError, "identity_mismatch"):
                run_bounded_queue(7, "worker-01", tempfile.mkdtemp(), queue=queue)
        self.assertEqual(queue.failed[0][3], "LeasedManifestIdentityMismatch")
        self.assertFalse(queue.completed)


    def test_rejects_noncanonical_leased_job_id_before_using_it_as_a_path(self):
        manifest = approved_manifest()
        queue = FakeQueue(manifest)
        original = queue.lease_next
        def unsafe_lease(*args, **kwargs):
            leased = original(*args, **kwargs)
            leased["job_id"] = "../outside"
            return leased
        queue.lease_next = unsafe_lease
        with patch.dict(os.environ, {"DREAMCO_ALLOW_TRAINING_EXECUTION": "1"}):
            with self.assertRaisesRegex(QueueWorkerError, "leased_job_id_invalid"):
                run_bounded_queue(7, "worker-01", tempfile.mkdtemp(), queue=queue)
        self.assertEqual(queue.failed[0][3], "InvalidLeasedJobId")

    def test_idle_queue_returns_without_claiming_work(self):
        class EmptyQueue(FakeQueue):
            def lease_next(self, *_args, **_kwargs):
                return None
        queue = EmptyQueue(approved_manifest())
        with patch.dict(os.environ, {"DREAMCO_ALLOW_TRAINING_EXECUTION": "1"}):
            result = run_bounded_queue(7, "worker-01", tempfile.mkdtemp(), queue=queue)
        self.assertTrue(result["idle"])
        self.assertEqual(result["jobs_completed"], 0)
        self.assertFalse(result["automatic_chaining_enabled"])


    def test_success_completes_queue_with_original_runner_result(self):
        manifest = approved_manifest()
        queue = FakeQueue(manifest)
        raw_result = {"schema": "dreamco.model_training_result.v3", "job_id": manifest["job_id"],
                      "masterbot_id": 7, "execution_status": "TRAINED_PENDING_INDEPENDENT_EVALUATION",
                      "weights_trained": True, "production_promoted": False}
        def fake_package(_result, evidence_root):
            evidence_root.mkdir(parents=True)
            durable = dict(raw_result)
            durable["artifact_paths"] = {"weights": "checkpoints/division-007/weights",
                                         "checkpoints": "checkpoints/division-007/training-checkpoints",
                                         "tokenizer": "checkpoints/division-007/tokenizer"}
            payload = json.dumps(durable, sort_keys=True).encode("utf-8")
            (evidence_root / "training-result.json").write_bytes(payload)
            return {"status": "TRAINED_PENDING_BENCHMARK_AND_REVIEW",
                    "training_result_sha256": hashlib.sha256(payload).hexdigest()}
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(os.environ, {"DREAMCO_ALLOW_TRAINING_EXECUTION": "1"}), \
             patch("tools.run_bounded_training_queue.execute_job", return_value=raw_result), \
             patch("tools.run_bounded_training_queue.package_training_evidence", side_effect=fake_package):
            result = run_bounded_queue(7, "worker-01", Path(tmp) / "evidence", queue=queue)
        self.assertEqual(result["jobs_completed"], 1)
        self.assertFalse(result["production_promotion_enabled"])
        stored_result = queue.completed[0][3]
        self.assertEqual(stored_result["artifact_paths"]["weights"], "checkpoints/division-007/weights")
        self.assertNotEqual(stored_result["artifact_paths"], raw_result.get("artifact_paths"))
        self.assertFalse(queue.failed)

    def test_training_exception_releases_job_through_queue_failure_path(self):
        manifest = approved_manifest()
        queue = FakeQueue(manifest)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(os.environ, {"DREAMCO_ALLOW_TRAINING_EXECUTION": "1"}), \
             patch("tools.run_bounded_training_queue.execute_job", side_effect=RuntimeError("training failed")):
            with self.assertRaisesRegex(RuntimeError, "training failed"):
                run_bounded_queue(7, "worker-01", Path(tmp) / "evidence", queue=queue)
        self.assertEqual(queue.failed[0][3], "RuntimeError")
        self.assertFalse(queue.completed)


if __name__ == "__main__":
    unittest.main()
