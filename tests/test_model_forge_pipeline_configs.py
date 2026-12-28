"""Structural tests for Model Forge pipeline contracts; no training is executed."""
import json
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PIPELINES = ROOT / "config" / "model_forge" / "pipelines"


class ModelForgePipelineConfigTests(unittest.TestCase):
    def load_pipeline(self, name):
        payload = yaml.safe_load((PIPELINES / name).read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "dreamco.model_forge.pipeline.v1")
        self.assertTrue(payload["execution_status"].startswith("CONFIGURATION_ONLY"))
        return payload

    def test_scope_contract_schema_and_example_exist(self):
        schema = json.loads((ROOT / "config/model_forge/scope-evaluation-contract.schema.json").read_text())
        example = yaml.safe_load((ROOT / "examples/model_forge/scope-evaluation-contract.example.yaml").read_text())
        self.assertEqual(schema["properties"]["schema"]["const"], "dreamco.model_forge.scope_evaluation_contract.v1")
        self.assertEqual(example["schema"], "dreamco.model_forge.scope_evaluation_contract.v1")
        self.assertEqual(example["data_rights"]["cross_tenant_use"], False)
        self.assertEqual(example["evaluation"]["private_holdout"]["access"], "evaluation_only")
        self.assertTrue(example["approvals"]["run_ticket_required"])

    def test_scope_pipeline_fails_closed_on_missing_approvals(self):
        payload = self.load_pipeline("01_scope_and_rights.yaml")
        self.assertIn("signed_dataset_manifest_verified", payload["approval_gates"])
        self.assertTrue(all(payload["fail_closed"].values()))
        self.assertEqual(payload["rights_policy"]["unknown_permission"], "BLOCK")

    def test_synthetic_pipeline_keeps_generated_rows_quarantined(self):
        payload = self.load_pipeline("02_synthetic_data_distilabel_magpie.yaml")
        self.assertEqual(payload["toolchain"]["generation_component"], "MagpieGenerator")
        self.assertFalse(payload["outputs"]["candidate_training_eligible"])
        self.assertTrue(payload["guardrails"]["human_privacy_review"])
        self.assertEqual(payload["implementation"]["distilabel_adapter"], "NOT_IMPLEMENTED")

    def test_coding_agent_grpo_has_bounded_and_verifiable_rewards(self):
        payload = self.load_pipeline("03_coding_agent_sft_opd_grpo.yaml")
        recipe = yaml.safe_load((ROOT / "stages/05_model_foundry/recipes/coding_agent_specialist_sft.yaml").read_text())
        registry = json.loads((ROOT / "config/masterbot-65-registry.json").read_text())
        self.assertEqual(recipe["division_id"], 41)
        self.assertEqual(next(row["name"] for row in registry["divisions"] if row["id"] == 41), "DreamCodeLab")
        distill = next(stage for stage in payload["training_ladder"] if stage["stage"] == "trl_on_policy_distillation")["distillation_config"]
        self.assertEqual(distill["beta"], 0.5)
        self.assertEqual(distill["beta_ablation_values"], [0.0, 0.5, 1.0])
        self.assertEqual(distill["vllm_mode"], "server")
        self.assertTrue(payload["existing_research_implementation"]["mutually_exclusive_with_trl_distillation"])
        self.assertEqual(next(stage for stage in payload["training_ladder"] if stage["stage"] == "trl_on_policy_distillation")["distribution_status"], "CURRENT_MAIN_DOCS_REQUIRE_SOURCE_INSTALL")
        config = payload["grpo_config"]
        self.assertEqual(config["beta"], 0.0)
        self.assertIn(0.001, config["beta_ablation_values"])
        self.assertEqual(config["loss_type"], "dr_grpo")
        self.assertFalse(config["scale_rewards"])
        self.assertEqual(config["num_generations"], 4)
        self.assertEqual(config["per_device_train_batch_size"] * config["gradient_accumulation_steps"], config["num_generations"])
        self.assertIn("dr_grpo", config["loss_type_ablation_candidates"])
        self.assertIn("dapo", config["loss_type_ablation_candidates"])
        self.assertEqual(payload["reward_integrity"]["reward_data_split"], "train_only")
        self.assertTrue(payload["reward_integrity"]["private_holdout_never_used_for_reward"])
        self.assertEqual(sum(config["reward_weights"]), 1.0)
        self.assertEqual(payload["reward_integrity"]["primary_reward_source"], "isolated_deterministic_execution")
        self.assertFalse(payload["reward_integrity"]["network_access_in_sandbox"])
        self.assertEqual(config["vllm_mode"], "server")
        self.assertFalse(payload["evaluation"]["holdout_training_access"])

    def test_apple_silicon_profile_is_separate_from_cuda_vllm(self):
        payload = self.load_pipeline("05_inference_acceleration_apple_silicon.yaml")
        self.assertEqual(payload["backend"]["primary_engine"], "mlx_lm")
        self.assertEqual(payload["backend"]["alternate_engine"]["name"], "llama.cpp")
        self.assertTrue(payload["guardrails"]["vllm_cuda_profile_must_not_be_applied"])
        self.assertFalse(payload["guardrails"]["training_or_fine_tuning_authorized"])
        self.assertFalse(payload["benchmark"]["acceptance"]["quality_or_safety_regression_allowed"])

    def test_inference_profile_requires_measured_quality_parity(self):
        payload = self.load_pipeline("04_inference_acceleration_vllm.yaml")
        self.assertTrue(payload["serving"]["enable_prefix_caching"])
        self.assertTrue(payload["serving"]["enable_chunked_prefill"])
        self.assertFalse(payload["serving"]["speculative_decoding"]["enabled"])
        self.assertFalse(payload["benchmark"]["acceptance"]["quality_and_safety_regression_allowed"])
        self.assertIn(2048, payload["serving"]["max_num_batched_tokens_benchmark_sweep"])
        self.assertIn(16384, payload["serving"]["max_num_batched_tokens_benchmark_sweep"])


if __name__ == "__main__":
    unittest.main()
