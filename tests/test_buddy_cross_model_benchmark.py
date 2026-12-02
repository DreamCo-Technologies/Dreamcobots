from __future__ import annotations
import json,tempfile,unittest
from pathlib import Path
from buddy.datasets.hub import DatasetHub,DatasetPolicyError
from buddy.datasets.benchmark_jobs import create_benchmark_job
from buddy.datasets.benchmark_runner import validate_benchmark_job,BenchmarkExecutionError
from buddy.datasets.transformers_runner import _split_hash

def register_training_and_holdout(hub:DatasetHub,root:Path):
    training_rows=[
        {"split":"train","masterbot_id":41,"text":"train"},
        {"split":"validation","masterbot_id":41,"text":"validate"},
    ]
    holdout_rows=[
        {"split":"test","masterbot_id":41,"task_id":"benchmark-private-1",
         "prompt":"Explain a safe release.","expected":"Use staged rollout and verified rollback.",
         "metric":"exact_match"},
    ]
    training_file=root/"data.jsonl"
    training_file.write_text("".join(json.dumps(x)+"\n" for x in training_rows),encoding="utf-8")
    holdout_file=root/"holdout.jsonl"
    holdout_file.write_text("".join(json.dumps(x)+"\n" for x in holdout_rows),encoding="utf-8")
    holdout=hub.register_evaluation_holdout({
        "name":"benchmark evaluator-only holdout","owner":"DreamCo",
        "license":"DREAMCO_INTERNAL_OWNED","license_url":"https://example.com/license",
        "source_url":"https://github.com/DreamCo-Technologies/Dreamcobots",
        "rights_status":"VERIFIED","rights_evidence":"review-holdout-1",
        "primary_masterbot_id":41,"data_plane":"evaluation_only_holdout",
        "holdout":True,"training_approved":False,"evaluation_approved":True,
        "privacy_review":"PASSED",
    },holdout_file)
    split_manifest={
        "train_sha256":_split_hash(training_rows,"train"),
        "validation_sha256":_split_hash(training_rows,"validation"),
        "test_sha256":holdout["split_manifest"]["test_sha256"],
    }
    card={
        "name":"bench","owner":"DreamCo","license":"DREAMCO_INTERNAL_OWNED",
        "license_url":"https://example.com/license","source":"dreamco_authored",
        "source_id":"cross-model-benchmark-fixture-v1",
        "source_url":"https://github.com/DreamCo-Technologies/Dreamcobots",
        "data_plane":"dreamco_owned_training","rights_status":"VERIFIED",
        "training_approved":True,"rights_evidence":"review-1","ai_training_allowed":True,
        "content_rights_verified":True,"privacy_review":"PASSED",
        "owner_assignment_verified":True,"contributor_rights_verified":True,
        "owner_approval_id":"owner-review-cross-model-fixture-1",
        "primary_masterbot_id":41,"collaborating_masterbot_ids":[],
        "split_manifest":split_manifest,"private_holdout_dataset_id":holdout["dataset_id"],
    }
    registered=hub.register(card,training_file)
    return registered,holdout

class CrossModelBenchmarkTests(unittest.TestCase):
 def test_job_requires_verified_baseline_and_alternatives(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);hub=DatasetHub(root/"hub")
   registered,holdout=register_training_and_holdout(hub,root)
   models=[{"model_id":"org/base","revision":"1"*40,"license":"apache-2.0","license_url":"https://example.com/license","license_status":"VERIFIED","license_evidence":"review-base","role":"baseline"},
    {"model_id":"org/alt","revision":"2"*40,"license":"mit","license_url":"https://example.com/license","license_status":"VERIFIED","license_evidence":"review-alt","role":"open_weight_alternative"}]
   job=create_benchmark_job(hub,registered["dataset_id"],41,models,"compute-review-1",root/"jobs")
   manifest=json.loads(Path(job["manifest_path"]).read_text())
   obj,holdout_rows=validate_benchmark_job(manifest,"compute-review-1")
   self.assertTrue(obj.is_file())
   self.assertEqual(len(holdout_rows),1)
   self.assertEqual(job["independent_evaluation"]["dataset_id"],holdout["dataset_id"])
   self.assertFalse(job["independent_evaluation"]["training_worker_receives_holdout_path"])
 def test_unverified_model_license_is_blocked(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);hub=DatasetHub(root/"hub")
   registered,_=register_training_and_holdout(hub,root)
   models=[{"model_id":"org/base","revision":"1"*40,"license":"apache-2.0","license_url":"https://example.com/license","license_status":"UNKNOWN","license_evidence":"missing","role":"baseline"},
    {"model_id":"org/alt","revision":"2"*40,"license":"mit","license_url":"https://example.com/license","license_status":"VERIFIED","license_evidence":"review-alt","role":"open_weight_alternative"}]
   with self.assertRaises(DatasetPolicyError):
    create_benchmark_job(hub,registered["dataset_id"],41,models,"compute-review-1",root/"jobs")
 def test_wrong_compute_approval_is_rejected(self):
  with tempfile.TemporaryDirectory() as temp:
   with self.assertRaises(BenchmarkExecutionError):
    validate_benchmark_job({"schema":"dreamco.cross_model_benchmark_job.v1","execution_status":"NOT_EXECUTED","compute_approval_id":"correct"},"wrong")
if __name__=="__main__":unittest.main()
