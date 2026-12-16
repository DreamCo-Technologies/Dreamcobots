import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from buddy.datasets.r2_checkpoint_store import R2CheckpointStore, R2CheckpointStoreError


class FakeS3Error(RuntimeError):
    def __init__(self):
        self.response = {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}}


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.fail_manifest_once = False

    def head_object(self, Bucket, Key):
        item = self.objects.get((Bucket, Key))
        if item is None:
            raise FakeS3Error()
        return {"Metadata": item["metadata"]}

    def put_object(self, Bucket, Key, Body, ContentType, Metadata):
        if self.fail_manifest_once and Key.endswith("/manifest.json"):
            self.fail_manifest_once = False
            raise RuntimeError("simulated manifest write failure")
        payload = Body.read() if hasattr(Body, "read") else bytes(Body)
        self.objects[(Bucket, Key)] = {"body": payload, "metadata": dict(Metadata),
                                       "content_type": ContentType}

    def get_object(self, Bucket, Key):
        item = self.objects.get((Bucket, Key))
        if item is None:
            raise FakeS3Error()
        return {"Body": io.BytesIO(item["body"])}


def make_evidence(root):
    (root / "weights").mkdir(parents=True)
    (root / "weights" / "model.safetensors").write_bytes(b"weights")
    result = {
        "schema": "dreamco.model_training_result.v3",
        "job_id": "train-0123456789abcdef",
        "masterbot_id": 7,
        "execution_status": "TRAINED_PENDING_INDEPENDENT_EVALUATION",
        "tested_commit_sha": "a" * 40,
        "checkpoint_sha256": "b" * 64,
        "weights_trained": True,
        "production_promoted": False,
    }
    (root / "training-result.json").write_text(json.dumps(result), encoding="utf-8")
    fragment = {"schema": "dreamco.division_training_evidence_fragment.v1",
                "division": {"masterbot_id": 7}}
    (root / "training-evidence-fragment.json").write_text(json.dumps(fragment), encoding="utf-8")


class R2CheckpointStoreTests(unittest.TestCase):
    def setUp(self):
        self.client = FakeS3()
        self.key = b"unit-test-hmac-secret-material-32-bytes-min"
        self.store = R2CheckpointStore(self.client, "dreamco-checkpoints", self.key)

    def test_upload_and_authenticated_download_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "evidence"
            source.mkdir()
            make_evidence(source)
            uploaded = self.store.upload_evidence(
                source, masterbot_id=7, job_id="train-0123456789abcdef",
                run_id="run-123", tested_commit_sha="a" * 40, checkpoint_sha256="b" * 64,
            )
            self.assertEqual(uploaded["status"], "UPLOADED")
            self.assertFalse(uploaded["mastery_updated"])
            restored = Path(tmp) / "restored"
            downloaded = self.store.download_evidence(
                masterbot_id=7, job_id="train-0123456789abcdef", run_id="run-123",
                destination=restored,
            )
            self.assertEqual(downloaded["status"], "VERIFIED_DOWNLOADED")
            self.assertEqual((restored / "weights" / "model.safetensors").read_bytes(), b"weights")

    def test_rejects_training_result_that_claims_promotion(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "evidence"
            source.mkdir()
            make_evidence(source)
            result_path = source / "training-result.json"
            result = json.loads(result_path.read_text())
            result["production_promoted"] = True
            result_path.write_text(json.dumps(result))
            with self.assertRaisesRegex(R2CheckpointStoreError, "identity_or_pending"):
                self.store.upload_evidence(
                    source, masterbot_id=7, job_id="train-0123456789abcdef",
                    run_id="run-124", tested_commit_sha="a" * 40, checkpoint_sha256="b" * 64,
                )

    def test_rejects_tampered_signed_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "evidence"
            source.mkdir()
            make_evidence(source)
            uploaded = self.store.upload_evidence(
                source, masterbot_id=7, job_id="train-0123456789abcdef",
                run_id="run-125", tested_commit_sha="a" * 40, checkpoint_sha256="b" * 64,
            )
            key = uploaded["uri"].split("/", 3)[-1]
            stored = self.client.objects[("dreamco-checkpoints", key)]
            manifest = json.loads(stored["body"])
            manifest["run_id"] = "other-run"
            stored["body"] = json.dumps(manifest).encode()
            with self.assertRaisesRegex(R2CheckpointStoreError, "authentication_failed"):
                self.store.download_evidence(
                    masterbot_id=7, job_id="train-0123456789abcdef", run_id="run-125",
                    destination=Path(tmp) / "restored",
                )

    def test_rejects_tampered_checkpoint_object(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "evidence"
            source.mkdir()
            make_evidence(source)
            uploaded = self.store.upload_evidence(
                source, masterbot_id=7, job_id="train-0123456789abcdef",
                run_id="run-126", tested_commit_sha="a" * 40, checkpoint_sha256="b" * 64,
            )
            prefix = uploaded["uri"].split("/", 3)[-1].rsplit("/manifest.json", 1)[0]
            object_key = prefix + "/files/weights/model.safetensors"
            self.client.objects[("dreamco-checkpoints", object_key)]["body"] = b"tampered"
            destination = Path(tmp) / "restored"
            with self.assertRaisesRegex(R2CheckpointStoreError, "hash_or_size_mismatch"):
                self.store.download_evidence(
                    masterbot_id=7, job_id="train-0123456789abcdef", run_id="run-126",
                    destination=destination,
                )
            self.assertFalse(destination.exists())


    def test_interrupted_upload_can_resume_only_when_existing_objects_match_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "evidence"
            source.mkdir()
            make_evidence(source)
            self.client.fail_manifest_once = True
            kwargs = dict(masterbot_id=7, job_id="train-0123456789abcdef",
                          run_id="run-resume", tested_commit_sha="a" * 40,
                          checkpoint_sha256="b" * 64)
            with self.assertRaisesRegex(RuntimeError, "manifest write failure"):
                self.store.upload_evidence(source, **kwargs)
            result = self.store.upload_evidence(source, **kwargs)
            self.assertEqual(result["status"], "UPLOADED")
            self.assertEqual(result["file_count"], 3)

    def test_rejects_unsafe_object_identity_and_short_hmac_key(self):
        with self.assertRaisesRegex(R2CheckpointStoreError, "hmac_key"):
            R2CheckpointStore(self.client, "dreamco-checkpoints", b"short")
        with self.assertRaisesRegex(R2CheckpointStoreError, "job_id_invalid"):
            self.store.download_evidence(
                masterbot_id=7, job_id="../escape", run_id="run-127",
                destination=Path(tempfile.mkdtemp()) / "restored",
            )


if __name__ == "__main__":
    unittest.main()
