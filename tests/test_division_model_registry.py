import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import buddy.models.division_model_registry as registry_module
from buddy.models.division_model_registry import load_division_model_registry,validate_division_model_registry,get_division_model_identity
from buddy.datasets.training_jobs import create_training_job

class FakeHub:
 def __init__(self,home,card,holdout=None):
  self.home=Path(home);self.cards={card["dataset_id"]:card}
  if holdout: self.cards[holdout["dataset_id"]]=holdout
 def get(self,dataset_id): return self.cards.get(dataset_id)

class DivisionModelRegistryTests(unittest.TestCase):
 def test_all_65_divisions_have_independent_model_identities(self):
  payload=load_division_model_registry()
  self.assertEqual(payload["canonical_division_count"],65)
  self.assertTrue(all(x["target_parameter_count"]==45000000 for x in payload["divisions"]))
  self.assertTrue(all(x["trainable_weight_scope"]=="all_model_parameters" for x in payload["divisions"]))
  self.assertTrue(all(x["adapter_only_qualifies"] is False for x in payload["divisions"]))
  self.assertEqual(len(payload["divisions"]),65)
  self.assertEqual(len({x["model_name"] for x in payload["divisions"]}),65)
  self.assertEqual(len({x["artifacts"]["weights_path"] for x in payload["divisions"]}),65)
  self.assertEqual(len({x["artifacts"]["checkpoints_path"] for x in payload["divisions"]}),65)
  self.assertEqual(len({x["tokenizer"]["artifact_path"] for x in payload["divisions"]}),65)
 def test_resource_routes_must_cover_exact_canonical_ids(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   registry={"canonical_count":65,"divisions":[{"id":i,"name":f"Division {i}"} for i in range(1,66)]}
   routes={"routes":[{"masterbot_id":i,"resource_bundle_id":f"bundle-{i}"} for i in range(1,65)] + [{"masterbot_id":66,"resource_bundle_id":"bundle-66"}]}
   registry_path=root/"registry.json";routes_path=root/"routes.json"
   registry_path.write_text(json.dumps(registry),encoding="utf-8")
   routes_path.write_text(json.dumps(routes),encoding="utf-8")
   with patch.object(registry_module,"REGISTRY_PATH",registry_path), patch.object(registry_module,"RESOURCE_MAP_PATH",routes_path):
    with self.assertRaisesRegex(ValueError,"exactly MasterBot IDs 1..65"):
     registry_module.load_division_model_registry()

 def test_identity_contains_versioned_artifacts_and_runtime_gate(self):
  model=get_division_model_identity(1)
  self.assertEqual(model["model_name"],"dreamco/dreamfinance-mini")
  self.assertEqual(model["model_version"],"0.1.0")
  self.assertIn("checkpoints",model["artifacts"]["checkpoints_path"])
  self.assertFalse(model["runtime_policy"]["production_serving_enabled"])
  self.assertEqual(model["model_status"],"SPECIFIED_NOT_TRAINED")
 def test_validator_rejects_shared_weights_directory(self):
  payload=load_division_model_registry()
  payload["divisions"][1]["artifacts"]["weights_path"]=payload["divisions"][0]["artifacts"]["weights_path"]
  with self.assertRaisesRegex(ValueError,"weights_path"): validate_division_model_registry(payload)
 def test_validator_rejects_fabricated_training_state(self):
  payload=load_division_model_registry()
  payload["divisions"][0]["model_status"]="TRAINED"
  with self.assertRaisesRegex(ValueError,"fabricate"): validate_division_model_registry(payload)
 def test_training_job_carries_isolated_model_identity_and_database_namespace(self):
  card={"dataset_id":"fixture.dataset","version":1,"content_sha256":"a"*64,
   "object_path":"objects/fixture.jsonl","split_manifest":{"train_sha256":"1"*64,
   "validation_sha256":"2"*64,"test_sha256":"3"*64},"training_approved":True,
   "rights_status":"VERIFIED","holdout":False,"data_plane":"licensed_training",
   "primary_masterbot_id":1,"collaborating_masterbot_ids":[]}
  with tempfile.TemporaryDirectory() as tmp:
   hub=FakeHub(Path(tmp)/"hub",card)
   job=create_training_job(hub,"fixture.dataset",1,"owner/approved-base-model","b"*40,
    compute_approval_id="compute-approval-1",model_license="Apache-2.0",
    model_license_url="https://example.org/license",model_license_status="VERIFIED",
    model_license_evidence="model-rights-review-1",output_dir=Path(tmp)/"jobs")
   self.assertEqual(job["division_model"]["model_name"],"dreamco/dreamfinance-mini")
   self.assertEqual(job["division_model"]["database_schema"],"dreamco_division_001")
   self.assertEqual(job["division_model"]["model_version"],"0.1.0")
   self.assertEqual(job["division_model"]["target_parameter_count"],45000000)
   self.assertEqual(job["division_model"]["trainable_weight_scope"],"all_model_parameters")
   self.assertFalse(job["division_model"]["adapter_only_qualifies"])
   self.assertTrue(job["reproducibility"]["measured_parameter_count_required"])
   self.assertTrue(job["reproducibility"]["checkpoint_hashes_required"])
 def test_training_job_binds_separate_evaluator_only_holdout_without_exposing_path(self):
  card={"dataset_id":"fixture.dataset","version":1,"content_sha256":"a"*64,
   "object_path":"objects/training.jsonl","split_manifest":{"train_sha256":"1"*64,
   "validation_sha256":"2"*64,"test_sha256":"3"*64},"training_approved":True,
   "rights_status":"VERIFIED","holdout":False,"data_plane":"licensed_training",
   "primary_masterbot_id":1,"collaborating_masterbot_ids":[],
   "private_holdout_dataset_id":"fixture.holdout"}
  holdout={"dataset_id":"fixture.holdout","version":1,"content_sha256":"d"*64,
   "object_path":"objects/private-holdout.jsonl","split_manifest":{"test_sha256":"3"*64},
   "training_approved":False,"evaluation_approved":True,"rights_status":"VERIFIED",
   "holdout":True,"data_plane":"evaluation_only_holdout","primary_masterbot_id":1,
   "privacy_review":"PASSED","rights_evidence":"holdout-rights-review-1"}
  with tempfile.TemporaryDirectory() as tmp:
   job=create_training_job(FakeHub(Path(tmp)/"hub",card,holdout),"fixture.dataset",1,
    "owner/approved-base-model","b"*40,compute_approval_id="compute-approval-1",
    model_license="Apache-2.0",model_license_url="https://example.org/license",
    model_license_status="VERIFIED",model_license_evidence="model-rights-review-1",
    output_dir=Path(tmp)/"jobs")
   ref=job["independent_evaluation"]
   self.assertEqual(ref["status"],"REGISTERED_SEPARATE_HOLDOUT_PENDING_SIGNED_EVALUATION_AUTHORIZATION")
   self.assertEqual(ref["dataset_id"],"fixture.holdout")
   self.assertFalse(ref["training_worker_receives_holdout_path"])
   self.assertNotIn("object_path",ref)

 def test_training_job_requires_compute_approval(self):
  card={"dataset_id":"fixture.dataset","version":1,"content_sha256":"a"*64,
   "object_path":"objects/fixture.jsonl","split_manifest":{"train_sha256":"1"*64,
   "validation_sha256":"2"*64,"test_sha256":"3"*64},"training_approved":True,
   "rights_status":"VERIFIED","holdout":False,"data_plane":"licensed_training",
   "primary_masterbot_id":1,"collaborating_masterbot_ids":[]}
  with tempfile.TemporaryDirectory() as tmp:
   with self.assertRaisesRegex(Exception,"compute budget approval"):
    create_training_job(FakeHub(Path(tmp)/"hub",card),"fixture.dataset",1,
     "owner/base","b"*40,model_license="Apache-2.0",
     model_license_url="https://example.org/license",model_license_status="VERIFIED",
     model_license_evidence="review",output_dir=Path(tmp)/"jobs")

 def test_training_job_rejects_adapter_only_lora(self):
  card={"dataset_id":"fixture.dataset","version":1,"content_sha256":"a"*64,
   "object_path":"objects/fixture.jsonl","split_manifest":{"train_sha256":"1"*64,
   "validation_sha256":"2"*64,"test_sha256":"3"*64},"training_approved":True,
   "rights_status":"VERIFIED","holdout":False,"data_plane":"licensed_training",
   "primary_masterbot_id":1,"collaborating_masterbot_ids":[]}
  with tempfile.TemporaryDirectory() as tmp:
   with self.assertRaisesRegex(Exception,"all model weights"):
    create_training_job(FakeHub(Path(tmp)/"hub",card),"fixture.dataset",1,
     "owner/approved-base-model","b"*40,compute_approval_id="compute-approval-1",
     model_license="Apache-2.0",model_license_url="https://example.org/license",
     model_license_status="VERIFIED",model_license_evidence="review",training_method="lora",
     output_dir=Path(tmp)/"jobs")

if __name__=="__main__": unittest.main()
