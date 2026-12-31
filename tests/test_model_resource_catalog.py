from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.generate_buddy_open_model_lab import validate

ROOT = Path(__file__).resolve().parents[1]


class ModelResourceCatalogTests(unittest.TestCase):
    def setUp(self):
        self.source = json.loads(
            (ROOT / "config/buddy-open-model-coding-lab.json").read_text(
                encoding="utf-8"
            )
        )
        self.catalog = validate(self.source)

    def test_ergo_weights_are_free_but_bedrock_is_paid(self):
        ergo = next(
            item
            for item in self.catalog["model_families"]
            if item["id"] == "amazon-ergo-1.0"
        )
        self.assertEqual(ergo["access"], "open_weight")
        self.assertEqual(ergo["model_id"], "Amazon-FMR/Ergo")
        self.assertEqual(ergo["checkpoint_variants"][0]["download_size_gb"], 626)
        self.assertIn("24 GB laptop", ergo["hardware_note"])
        bedrock = next(
            item
            for item in self.catalog["frontier_references"]
            if item["id"] == "frontier-amazon-ergo-bedrock"
        )
        self.assertFalse(bedrock["free_tier"])
        self.assertTrue(bedrock["paid_approval_required"])
        self.assertEqual(
            bedrock["pricing_usd_per_million_tokens"]["global"]["input"], 1.0
        )
        self.assertEqual(
            bedrock["pricing_usd_per_million_tokens"]["global"]["output"], 3.0
        )

    def test_model_artifact_sources_and_inference_providers_are_broad_and_unique(self):
        sources = self.catalog["model_artifact_sources"]
        providers = self.catalog["inference_provider_matrix"]
        self.assertGreaterEqual(len(sources), 20)
        self.assertGreaterEqual(len(providers), 20)
        self.assertEqual(len({item["id"] for item in sources}), len(sources))
        self.assertEqual(
            len({item["connector_id"] for item in providers}), len(providers)
        )
        self.assertIn("huggingface_hub", {item["id"] for item in sources})
        self.assertIn("modelscope", {item["id"] for item in sources})
        self.assertIn("ollama_library", {item["id"] for item in sources})
        self.assertIn("aws_bedrock", {item["id"] for item in sources})
        self.assertIn("anthropic_api", {item["id"] for item in sources})
        self.assertIn("amazon_bedrock", {item["connector_id"] for item in providers})
        self.assertIn("openai", {item["connector_id"] for item in providers})

    def test_local_model_adapter_status_matches_router_without_live_connection(self):
        local = next(
            item
            for item in self.catalog["inference_provider_matrix"]
            if item["connector_id"] == "local_open_model"
        )
        self.assertEqual(local["implementation_status"], "adapter_implemented")
        self.assertEqual(
            local["connection_truth"], "adapter_implemented_credentials_unverified"
        )
        self.assertEqual(local["configuration_status"], "configuration_required")
        self.assertFalse(local["paid_calls_automatic"])
        stale = json.loads(json.dumps(self.source))
        next(
            item
            for item in stale["inference_provider_matrix"]
            if item["connector_id"] == "local_open_model"
        )["implementation_status"] = "contract_only"
        with self.assertRaisesRegex(
            ValueError, "provider matrix is stale against router"
        ):
            validate(stale)

    def test_catalog_never_assumes_every_model_is_free_or_auto_connects(self):
        self.assertGreaterEqual(len(self.catalog["capability_taxonomy"]), 20)
        self.assertGreaterEqual(len(self.catalog["weight_access_classes"]), 6)
        policy = self.catalog["model_inventory_policy"]
        self.assertFalse(policy["automatic_download"])
        self.assertFalse(policy["automatic_paid_inference"])
        self.assertEqual(policy["unknown_license_action"], "blocked")
        self.assertEqual(self.catalog["summary"]["live_models_called"], 0)

    def test_discovery_scans_multiple_ai_task_families_and_keeps_catalog_ui_honest(
        self,
    ):
        scanner = (ROOT / "tools/scan_open_source_ai_ecosystem.py").read_text(
            encoding="utf-8"
        )
        html = (ROOT / "website/open-model-lab.html").read_text(encoding="utf-8")
        page = (ROOT / "website/open-model-lab.js").read_text(encoding="utf-8")
        self.assertIn("MODEL_TASK_TAGS", scanner)
        self.assertIn("automatic-speech-recognition", scanner)
        self.assertIn("visual-question-answering", scanner)
        self.assertIn("model-artifact-source-grid", html)
        self.assertIn("model-inference-provider-grid", html)
        self.assertIn("renderResourceInventory();", page)
        self.assertIn("A catalog entry is not an authenticated connection", html)

    def test_generated_open_model_lab_artifacts_match_the_validated_source(self):
        generated = ROOT / "config/generated/buddy_open_model_coding_lab.json"
        public = ROOT / "website/data/buddy-open-model-coding-lab.js"
        expected_json = json.dumps(self.catalog, indent=2, ensure_ascii=True) + "\n"
        expected_public = (
            "window.BUDDY_OPEN_MODEL_CODING_LAB = "
            + json.dumps(self.catalog, separators=(",", ":"), ensure_ascii=True)
            + ";\n"
        )
        self.assertEqual(expected_json, generated.read_text(encoding="utf-8"))
        self.assertEqual(expected_public, public.read_text(encoding="utf-8"))

    def test_model_hub_targets_cover_sources_without_claiming_all_are_connected(self):
        targets = json.loads(
            (ROOT / "config/model-hub-scan-targets.json").read_text(encoding="utf-8")
        )
        self.assertFalse(targets["automatic_download"])
        self.assertFalse(targets["automatic_execution"])
        self.assertGreaterEqual(len(targets["hubs"]), 20)
        statuses = {item["integration_status"] for item in targets["hubs"]}
        self.assertIn("contract_only", statuses)
        self.assertIn("not_connected", statuses)
        self.assertIn(
            "retired_upstream", {item["status"] for item in targets["retired_sources"]}
        )


if __name__ == "__main__":
    unittest.main()
