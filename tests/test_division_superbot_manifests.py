"""Source-backed Division Superbot manifest generation tests."""
import unittest

from tools.build_division_superbot_manifests import build_division_manifest, load_domain_profiles, validate_domain_model_registry, ROOT


class DivisionSuperbotManifestTests(unittest.TestCase):
    def setUp(self):
        self.division = {"id": "dreamfinance", "division": "DreamFinance", "cluster": "money"}
        self.canonical = [{
            "slug": "algo-trading",
            "source_path": "App_bots/DreamFinance.json",
            "capabilities": ["Backtesting", "Risk sizing"],
            "toolsNeeded": ["Sandbox harness", "Approval gate"],
            "api": ["Broker API"],
            "benchmarks": [{"label": "Sandbox pass rate", "target": "100%", "current": "unmeasured"}],
            "tasks": [{"id": "test", "title": "Run sandbox checks", "status": "todo"}],
            "targetUsers": "Institutional traders",
            "revenueModel": "SaaS subscription",
            "route": {"primary_domain_owner": "DreamFinance"},
        }]
        self.proposed = [{
            "slug": "supplemental-trader",
            "source_path": "App_bots/Dream3D.json",
            "capabilities": ["Portfolio visualization"],
            "route": {"proposed_domain_owner": "DreamFinance"},
        }]
        self.domain = {
            "purpose": "Support finance workflows with governed evidence.",
            "serves": ["traders", "finance teams"],
            "outcome": "Better risk-adjusted decisions.",
            "boundary": "No trades or transfers without approval.",
            "focusAreas": ["portfolio risk", "backtesting"],
        }
        self.model = {
            "domain_id": "dreamfinance",
            "domain_name": "DreamFinance",
            "model_id": "dreamco/domain/dreamfinance-45038208",
            "model_version": "0.1.0",
            "model_status": "SPECIFIED_NOT_TRAINED",
            "parameter_count_target": 45038208,
            "parameter_count_tolerance": 0,
            "training_scope": "all_model_parameters_full_weight",
            "adapter_only_qualifies": False,
            "masterbot_mapping": {"masterbot_id": 1, "masterbot_name": "DreamFinance", "relationship": "primary"},
            "artifacts": {"root": "artifacts/model-fleet/domains/dreamfinance/v0.1.0"},
            "requirements": ["rights-cleared_domain_dataset_manifest", "independent_full_weight_training_run"],
        }
        self.policy = {
            "status": "PLAN_DEFINED_NOT_EXECUTED",
            "student_size": {"initial_parameter_target": 45038208},
            "tokenizer": {"default_mode": "division_owned_native_byte_fallback", "vocab_size": 512, "fit_split": "train", "shared_across_divisions": False},
            "training": {"strategy": "From-scratch native PyTorch full-weight pretraining, followed by full-weight SFT or continued pretraining.", "qualifying_training_scope": "all_model_parameters_full_weight", "adapter_methods": {"qualifies_as_independent_45m_model": False}},
        }

    def test_declared_capabilities_are_source_linked_and_not_marked_tested(self):
        result = build_division_manifest(self.division, self.canonical, self.proposed, [], self.domain, self.model, self.policy)
        self.assertEqual([row["name"] for row in result["capabilities"]], ["Backtesting", "Risk sizing"])
        self.assertTrue(all(row["source_path"] == "App_bots/DreamFinance.json" for row in result["capabilities"]))
        self.assertTrue(all(row["evidence_status"] == "declared_in_source_profile_not_runtime_verified" for row in result["capabilities"]))

    def test_proposed_owner_capabilities_never_enter_canonical_inventory(self):
        result = build_division_manifest(self.division, self.canonical, self.proposed, [], self.domain, self.model, self.policy)
        self.assertEqual([row["name"] for row in result["proposedCapabilities"]], ["Portfolio visualization"])
        self.assertEqual(result["migration"]["proposedProfilesPendingOwnerReview"], ["supplemental-trader"])
        self.assertEqual(result["status"], "source_mapped_needs_validation")

    def test_tools_connectors_and_benchmarks_are_truthfully_unverified(self):
        result = build_division_manifest(self.division, self.canonical, self.proposed, [], self.domain, self.model, self.policy)
        self.assertTrue(all(row["status"] == "required_not_configured_or_verified" for row in result["tools"]))
        self.assertTrue(all(row["status"] == "candidate_not_connected" for row in result["connectors"]))
        self.assertTrue(all(row["status"] == "declared_target_not_measured" for row in result["benchmarks"]))
        self.assertEqual(result["commercial"]["status"], "source_declared_not_financially_verified")

    def test_missing_operational_contracts_and_connector_gaps_are_explicit(self):
        result = build_division_manifest(self.division, [], [], [], self.domain, None, self.policy)
        areas = {row["area"] for row in result["gaps"]}
        self.assertIn("user_jobs", areas)
        self.assertIn("workflows", areas)
        self.assertIn("ownership", areas)
        self.assertIn("connectors", areas)
        self.assertIn("benchmarks", areas)
        self.assertIn("model_training", areas)
        self.assertEqual(result["status"], "inventory_only_needs_owner_review")
        self.assertEqual(result["capabilities"], [])

    def test_domain_contract_and_model_training_plan_are_attached(self):
        result = build_division_manifest(self.division, self.canonical, [], [], self.domain, self.model, self.policy)
        self.assertEqual(result["mission"], self.domain["purpose"])
        self.assertEqual(result["domainProfile"]["serves"], ["traders", "finance teams"])
        self.assertEqual(result["candidateUserJobAreas"][0]["status"], "hypothesis_not_validated")
        self.assertEqual(result["modelTraining"]["status"], "SPECIFIED_NOT_TRAINED")
        self.assertEqual(result["modelTraining"]["modelId"], "dreamco/domain/dreamfinance-45038208")
        self.assertEqual(result["modelTraining"]["modelVersion"], "0.1.0")
        self.assertEqual(result["modelTraining"]["modelArtifactRoot"], "artifacts/model-fleet/domains/dreamfinance/v0.1.0")
        self.assertEqual(result["modelTraining"]["masterbotMapping"]["masterbot_id"], 1)
        self.assertEqual(result["modelTraining"]["modelManifestSource"], "config/domain-55-training-registry.json")
        self.assertEqual(result["modelTraining"]["parameterTarget"], 45038208)
        self.assertEqual(result["modelTraining"]["tokenizerMode"], "division_owned_native_byte_fallback")
        self.assertEqual(result["modelTraining"]["tokenizerVocabSize"], 512)
        self.assertTrue(result["modelTraining"]["tokenizerDivisionOwned"])
        self.assertEqual(result["modelTraining"]["tokenizerFitSplit"], "train")
        self.assertEqual(result["modelTraining"]["trainingScope"], "all_model_parameters_full_weight")
        self.assertFalse(result["modelTraining"]["adapterOnlyQualifies"])

    def test_domain_contract_parser_covers_all_canonical_division_profiles(self):
        profiles = load_domain_profiles(ROOT / "shared" / "division-production-contract.ts")
        self.assertGreaterEqual(len(profiles), 45)
        self.assertIn("DreamFinance", profiles)
        self.assertTrue(profiles["DreamFinance"]["purpose"])
        self.assertTrue(profiles["DreamFinance"]["focusAreas"])

    def test_duplicate_tool_names_preserve_each_bot_source(self):
        second = dict(self.canonical[0], slug="portfolio-risk", source_path="App_bots/DreamFinance.json")
        second["toolsNeeded"] = ["Sandbox harness"]
        result = build_division_manifest(self.division, self.canonical + [second], [], [], self.domain, self.model, self.policy)
        matching = [row for row in result["tools"] if row["name"] == "Sandbox harness"]
        self.assertEqual({row["source_bot_slug"] for row in matching}, {"algo-trading", "portfolio-risk"})

    def test_explicit_user_jobs_and_workflows_are_preserved_with_provenance(self):
        profile = dict(self.canonical[0], userJobs=[{"job": "Reduce manual reconciliation"}], workflows=[{"id": "weekly-review"}])
        result = build_division_manifest(self.division, [profile], [], [], self.domain, self.model, self.policy)
        self.assertEqual(result["userJobs"][0]["source_bot_slug"], "algo-trading")
        self.assertEqual(result["workflows"][0]["source_path"], "App_bots/DreamFinance.json")


    def test_all_generated_superbots_reference_their_independent_domain_model(self):
        domains = json.loads((ROOT / "config/domain-55-training-registry.json").read_text(encoding="utf-8"))
        by_name = {row["domain_name"]: row for row in domains["domains"]}
        files = sorted((ROOT / "config/divisions").glob("*.json"))
        self.assertEqual(len(files), 45)
        for path in files:
            payload = json.loads(path.read_text(encoding="utf-8"))
            name = payload["identity"]["division"]
            expected = by_name[name]
            model = payload["modelTraining"]
            with self.subTest(division=name):
                self.assertEqual(model["modelId"], expected["model_id"])
                self.assertEqual(model["modelVersion"], expected["model_version"])
                self.assertEqual(model["status"], expected["model_status"])
                self.assertEqual(model["modelArtifactRoot"], expected["artifacts"]["root"])
                self.assertEqual(model["modelManifestSource"], "config/domain-55-training-registry.json")

    def test_domain_registry_and_120_model_fleet_are_consistent(self):
        domain_registry = json.loads((ROOT / "config/domain-55-training-registry.json").read_text(encoding="utf-8"))
        fleet_registry = json.loads((ROOT / "config/model-fleet-120-registry.json").read_text(encoding="utf-8"))
        validate_domain_model_registry(domain_registry, fleet_registry)

if __name__ == "__main__":
    unittest.main()
