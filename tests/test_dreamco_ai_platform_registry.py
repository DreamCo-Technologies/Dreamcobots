import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config" / "dreamco-ai-platform-capability-registry.json"

class DreamCoAIPlatformRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_first_party_hub_and_provider_adapters_are_both_defined(self):
        hub = self.data["provider_neutral_hub"]
        self.assertEqual(hub["canonical_owner"], "DreamCo")
        self.assertTrue(hub["api_and_sdk_contract"]["dreamco_first_party_api"])
        ids = {p["id"] for p in self.data["external_provider_adapters"]}
        self.assertIn("hugging_face", ids)
        self.assertIn("custom_openai_compatible", ids)

    def test_requested_engineering_stack_is_present(self):
        ids = {x["id"] for x in self.data["model_engineering_toolchain"]}
        self.assertTrue({"transformers", "trl", "tokenizers", "safetensors", "huggingface_hub_python", "diffusers", "pytorch"}.issubset(ids))

    def test_speed_test_distinguishes_network_and_model_metrics(self):
        metrics = set(self.data["speed_test_program"]["metrics"])
        self.assertIn("network_download_mbps", metrics)
        self.assertIn("api_p50_p95_p99_latency_ms", metrics)
        self.assertIn("generated_tokens_per_second", metrics)
        self.assertIn("training_examples_per_second", metrics)
        self.assertEqual(self.data["speed_test_program"]["status"], "specification_only_no_live_measurements")

    def test_public_surfaces_include_requested_categories(self):
        ids = {x["id"] for x in self.data["customer_and_public_surfaces"]}
        required = {"brand_assets", "careers", "privacy", "press", "terms", "learn", "documentation", "blog", "forums", "service_status", "speed_test", "github", "x_twitter", "linkedin", "discord"}
        self.assertTrue(required.issubset(ids))

    def test_competitive_claims_require_reproducible_evidence(self):
        policy = self.data["competitive_claim_policy"]
        self.assertIn("independent review and published limitations", policy["proof_required"])
        self.assertIn("state_of_the_art", policy["prohibited_claims"])

    def test_credentials_and_training_rights_have_security_gates(self):
        gates = self.data["security_and_trust_gates"]
        self.assertTrue(any("never exposed to browser" in item for item in gates))
        self.assertTrue(any("license" in item and "training" in item for item in gates))

if __name__ == "__main__":
    unittest.main()
