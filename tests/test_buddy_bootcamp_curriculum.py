import json,unittest
from pathlib import Path
from tools.build_buddy_bootcamp_curriculum import build_curriculum,validate_curriculum

ROOT=Path(__file__).resolve().parents[1]

class BuddyBootcampCurriculumTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.masterbots=json.loads((ROOT/"config/masterbot-65-registry.json").read_text())
  cls.tasks=json.loads((ROOT/"config/huggingface-task-taxonomy.json").read_text())
  cls.packs=json.loads((ROOT/"config/hf-capability-download-map.json").read_text())
  cls.division_map=json.loads((ROOT/"config/generated/division-huggingface-taxonomy-map.json").read_text())
  cls.serving=json.loads((ROOT/"config/buddy-model-serving-policy.json").read_text())
  cls.source_registry=json.loads((ROOT/"config/dreamco-training-source-registry.json").read_text())
 def build(self):
  return build_curriculum(self.masterbots,self.tasks,self.packs,self.division_map,self.serving,
   {"fixture":"0"*64},self.source_registry)
 def test_curriculum_covers_all_65_divisions_37_tasks_and_10_packs(self):
  payload=self.build();validate_curriculum(payload)
  self.assertEqual(payload["coverage"]["divisions"],65)
  self.assertEqual(payload["coverage"]["task_families"],37)
  self.assertEqual(payload["coverage"]["capability_packs"],10)
  self.assertEqual(payload["coverage"]["division_task_coverage"],65*37)
  self.assertEqual(len(payload["divisions"]),65)
  self.assertEqual(len(payload["core_modules"]),13)
 def test_every_division_gets_every_task_family_and_unique_model_identity(self):
  payload=self.build()
  for division in payload["divisions"]:
   self.assertEqual(len(division["curriculum"]["global_task_families"]),37)
   self.assertTrue(division["model"]["model_name"].startswith("dreamco/"))
   self.assertTrue(division["resources"]["database_schema"].startswith("dreamco_division_"))
  self.assertEqual(len({x["model"]["model_name"] for x in payload["divisions"]}),65)
 def test_shared_platform_roles_are_approved_but_have_no_primary_domain(self):
  payload=self.build()
  shared=[x for x in payload["divisions"] if x["huggingface"]["domain_crosswalk"]["mapping_status"]=="approved_shared_platform_service"]
  primary=[x for x in payload["divisions"] if x["huggingface"]["domain_crosswalk"]["mapping_status"]=="approved_primary_domain_owner"]
  self.assertEqual(len(shared),20)
  self.assertEqual(len(primary),45)
  self.assertTrue(all(x["huggingface"]["domain_crosswalk"]["domain_id"] is None for x in shared))
  self.assertTrue(all(x["huggingface"]["owner_review_required"] is False and x["huggingface"]["owner_approval"] is not None for x in shared))
  self.assertTrue(all(x["huggingface"]["owner_review_required"] is False and x["huggingface"]["owner_approval"] is not None for x in primary))
 def test_curriculum_does_not_claim_training_or_teacher_model_readiness(self):
  payload=self.build()
  self.assertEqual(payload["status"],"CURRICULUM_SPECIFIED_NOT_TRAINED")
  self.assertIn("NOT_A_CLAIM",payload["teacher_model_role"]["status"])
  self.assertTrue(all(x["model"]["status"]=="SPECIFIED_NOT_TRAINED" for x in payload["divisions"]))
 def test_structured_task_metadata_and_nine_source_families_are_preserved(self):
  payload=self.build()
  self.assertEqual(payload["coverage"]["training_source_families"],9)
  tasks={item["task_family"]["id"]:item for item in payload["global_task_families"]}
  self.assertEqual(tasks["image-classification"]["modality"],"image")
  self.assertEqual(tasks["image-classification"]["pipeline_tag"],"image-classification")
  self.assertEqual(tasks["reinforcement-learning"]["family"],"reinforcement_learning")
  self.assertEqual(len(payload["training_resource_catalog"]["source_families"]),9)
  methods={item["method"]:item["implementation_status"] for item in payload["training_resource_catalog"]["training_method_execution"]}
  self.assertEqual(methods["sft"],"CODE_PATH_PRESENT_NOT_EXECUTED")
  self.assertEqual(methods["lora"],"CODE_PATH_PRESENT_NOT_EXECUTED")
  self.assertEqual(methods["teacher_student_distillation"],"NOT_IMPLEMENTED_AND_OUTPUT_RIGHTS_GATED")
  for division in payload["divisions"]:
   self.assertEqual(len(division["resources"]["training_source_family_ids"]),9)
   self.assertFalse(division["resources"]["private_division_data_shared"])
   self.assertFalse(division["resources"]["private_holdouts_shared"])

 def test_missing_training_source_family_is_rejected(self):
  sources=json.loads(json.dumps(self.source_registry))
  sources["source_families"]=[x for x in sources["source_families"] if x["id"]!="teacher_outputs"]
  with self.assertRaisesRegex(ValueError,"all nine unique governed source families"):
   build_curriculum(self.masterbots,self.tasks,self.packs,self.division_map,self.serving,
    {"fixture":"0"*64},sources)

 def test_structured_taxonomy_duplicate_and_missing_ids_are_rejected(self):
  tasks=json.loads(json.dumps(self.tasks))
  tasks["task_families"][1]["id"]=tasks["task_families"][0]["id"]
  with self.assertRaisesRegex(ValueError,"unique Hugging Face task family IDs"):
   build_curriculum(self.masterbots,tasks,self.packs,self.division_map,self.serving,
    {"fixture":"0"*64},self.source_registry)
  tasks=json.loads(json.dumps(self.tasks))
  del tasks["task_families"][0]["id"]
  with self.assertRaisesRegex(ValueError,"stable id"):
   build_curriculum(self.masterbots,tasks,self.packs,self.division_map,self.serving,
    {"fixture":"0"*64},self.source_registry)

 def test_unknown_capability_pack_is_rejected(self):
  division_map=json.loads(json.dumps(self.division_map))
  division_map["routes"][0]["capability_pack_ids"].append("pack.unknown")
  with self.assertRaisesRegex(ValueError,"unknown capability packs"):
   build_curriculum(self.masterbots,self.tasks,self.packs,division_map,self.serving)

if __name__=="__main__": unittest.main()
