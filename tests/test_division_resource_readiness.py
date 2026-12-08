import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.build_division_resource_readiness_map import build

class DivisionResourceReadinessTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.registry=json.loads((ROOT/"config/masterbot-65-registry.json").read_text())
  cls.taxonomy=json.loads((ROOT/"config/generated/division-huggingface-taxonomy-map.json").read_text())
  cls.crosswalk=json.loads((ROOT/"config/generated/masterbot-55-domain-crosswalk.json").read_text())
  cls.packs=json.loads((ROOT/"config/hf-capability-download-map.json").read_text())
  cls.router=json.loads((ROOT/"config/buddy-model-router.json").read_text())
  cls.domain_models=json.loads((ROOT/"config/domain-55-training-registry.json").read_text())
 @classmethod
 def payload(cls):
  return build(cls.registry,cls.taxonomy,cls.crosswalk,cls.packs,cls.router,cls.domain_models,{"fixture":"0"*40})
 def test_every_masterbot_has_complete_unique_resource_bundle(self):
  result=self.payload();routes=result["routes"]
  self.assertEqual(len(routes),65)
  self.assertEqual(len({r["resource_bundle_id"] for r in routes}),65)
  self.assertEqual({r["masterbot_id"] for r in routes},{b["id"] for b in self.registry["divisions"]})
  required={"logical_database_namespace","dataset_discovery_lane_id","domain_mapping"}
  for route in routes:
   self.assertTrue(required.issubset(route))
   self.assertEqual(route["readiness_status"],"requirements_defined_not_provisioned")
   self.assertTrue(route["logical_database_namespace"])
   self.assertTrue(route["dataset_discovery_lane_id"])
   self.assertFalse(route["dataset_training_approved"])

 def test_shared_platform_masterbots_are_not_marked_as_unresolved_domain_owners(self):
  routes=self.payload()["routes"]
  platform=[x for x in routes if 46<=x["masterbot_id"]<=65]
  core=[x for x in routes if 1<=x["masterbot_id"]<=45]
  self.assertEqual(len(platform),20)
  self.assertTrue(all(x["domain_mapping"]["mapping_status"]=="shared_platform_service_no_primary_domain" for x in platform))
  self.assertTrue(all(x["domain_mapping"]["shared_platform_service"] is True and x["domain_mapping"]["unresolved"] is False and x["domain_mapping"]["owner_review_required"] is False and x["domain_mapping"]["domain_id"] is None for x in platform))
  self.assertTrue(all(x["domain_mapping"]["shared_platform_service"] is False and x["domain_mapping"]["owner_review_required"] is False for x in core))

 def test_all_55_domain_models_have_independent_resource_bundles(self):
  result=self.payload()
  domains=result["domain_routes"]
  self.assertEqual(len(domains),55)
  self.assertEqual(len({x["domain_id"] for x in domains}),55)
  self.assertEqual(len({x["domain_model_id"] for x in domains}),55)
  self.assertEqual(len({x["resource_bundle_id"] for x in domains}),55)
  self.assertEqual(len({x["domain_model_artifact_root"] for x in domains}),55)
  masterbot_bundles={x["resource_bundle_id"] for x in result["routes"]}
  self.assertFalse(masterbot_bundles & {x["resource_bundle_id"] for x in domains})
  primary=[x for x in domains if x["mapping_status"]=="approved_exact_name_match"]
  collaborators=[x for x in domains if x["mapping_status"]=="approved_collaborator_mapping"]
  self.assertEqual(len(primary),45)
  self.assertEqual(len(collaborators),10)
  self.assertTrue(all(x["route_type"]=="independent_domain_model_with_primary_masterbot_link" and x["primary_masterbot_id"] is not None for x in primary))
  self.assertTrue(all(x["route_type"]=="independent_domain_model_with_collaborator_masterbot_link" and x["primary_masterbot_id"] is None and len(x["collaborator_masterbot_ids"])==1 for x in collaborators))
  self.assertTrue(all(x["owner_review_required"] is False and x["dataset_training_approved"] is False for x in domains))
  self.assertTrue(all(x["domain_model_status"]=="SPECIFIED_NOT_TRAINED" and x["domain_model_checkpoint_exists"] is False for x in domains))
 def test_teacher_models_are_candidates_not_certified_or_approved(self):
  result=self.payload()
  self.assertGreaterEqual(len(result["machine_learning_practices"]),20)
  self.assertEqual(set(result["resource_templates"]),{"database","datasets","teacher_models","reverse_engineering","distillation","model_routing","compute","evaluation","operations"})
  seed_catalog=result["resource_templates"]["teacher_models"]["seed_models_by_capability_pack"]
  for route in result["routes"]:
   self.assertTrue(set(route["capability_pack_ids"]).issubset(seed_catalog))
 def test_distillation_and_reverse_engineering_have_rights_gates(self):
  templates=self.payload()["resource_templates"]
  self.assertIn("teacher/provider terms",templates["distillation"]["required_lineage"][2])
  self.assertTrue(any("authentication" in x for x in templates["reverse_engineering"]["prohibited"]))
  self.assertTrue(any("copying protected" in x for x in templates["reverse_engineering"]["prohibited"]))
 def test_shared_platform_services_are_not_counted_as_unresolved_domain_mappings(self):
  result=self.payload();review=result["owner_review"]
  self.assertEqual(result["counts"]["unresolved_masterbot_mappings"],0)
  self.assertEqual(result["counts"]["approved_primary_domain_mappings"],45)
  self.assertEqual(result["counts"]["approved_collaborator_domain_mappings"],10)
  self.assertEqual(result["counts"]["independent_training_targets"],120)
  self.assertEqual(result["counts"]["unresolved_domain_profiles"],0)
  self.assertEqual(result["counts"]["shared_platform_masterbots"],20)
  self.assertEqual(len(review["masterbot_domain_decisions"]),0)
  self.assertEqual(len(review["approved_primary_domain_mappings"]),45)
  self.assertEqual(len(review["approved_collaborator_domain_mappings"]),10)
  self.assertEqual(review["unassigned_domain_profiles"],[])
  self.assertEqual([x["masterbot_id"] for x in review["shared_platform_services"]],list(range(46,66)))
  self.assertTrue(all(x["primary_domain_id"] is None and x["decision"]=="SHARED_PLATFORM_SERVICE_NO_PRIMARY_DOMAIN" for x in review["shared_platform_services"]))
 def test_45_primary_and_10_collaborator_links_are_owner_approved(self):
  review=self.payload()["owner_review"]
  self.assertEqual(len(review["approved_primary_domain_mappings"]),45)
  self.assertEqual(len(review["approved_collaborator_domain_mappings"]),10)
  self.assertEqual(review["unassigned_domain_profiles"],[])
 def test_independent_45m_full_weight_model_strategy_is_canonical(self):
  result=self.payload();strategy=result["resource_contract"]["model_strategy"]
  self.assertIn("65 canonical MasterBots and 55 separate domain-model targets (120 independent training targets total)",strategy)
  self.assertIn("45,000,000-parameter full-weight model",strategy)
  self.assertIn("No shared trainable weights",strategy)
  self.assertIn("adapter-only substitutes count toward neither the 65 MasterBot targets nor the 55 domain-model targets",strategy)
  self.assertTrue(any("LoRA/QLoRA are auxiliary experiments only" in x for x in result["machine_learning_practices"]))
 def test_no_training_or_provider_is_marked_live_by_resource_blueprint(self):
  result=self.payload()
  self.assertEqual(result["status"],"requirements_defined_not_provisioned")
  self.assertIn("contract_only",{x["implementation_status"] for x in self.router["connectors"]})
  self.assertTrue(all(not r["dataset_training_approved"] for r in result["routes"]))

if __name__=="__main__":unittest.main()
