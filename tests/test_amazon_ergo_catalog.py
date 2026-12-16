from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.generate_buddy_open_model_lab import validate


ROOT = Path(__file__).resolve().parents[1]


class AmazonErgoCatalogTests(unittest.TestCase):
    def test_ergo_is_catalogued_as_free_open_weights_not_free_hosted_inference(self):
        source = json.loads((ROOT / "config/buddy-open-model-coding-lab.json").read_text(encoding="utf-8"))
        catalog = validate(source)
        ergo = next(item for item in catalog["model_families"] if item["id"] == "amazon-ergo-1.0")
        self.assertEqual(ergo["access"], "open_weight")
        self.assertEqual(ergo["model_id"], "Amazon-FMR/Ergo")
        self.assertTrue(ergo["exact_checkpoint_review_required"])
        self.assertEqual(ergo["checkpoint_variants"][0]["download_size_gb"], 626)
        self.assertIn("24 GB laptop", ergo["hardware_note"])
        hosted = next(item for item in catalog["frontier_references"] if item["id"] == "frontier-amazon-ergo-bedrock")
        self.assertFalse(hosted["free_tier"])
        self.assertTrue(hosted["paid_approval_required"])
        self.assertEqual(hosted["pricing_usd_per_million_tokens"]["global"]["input"], 1.0)
        self.assertEqual(hosted["pricing_usd_per_million_tokens"]["global"]["output"], 3.0)
        self.assertEqual(hosted["adapter_status"], "configuration_required")
        self.assertEqual(catalog["summary"]["live_models_called"], 0)
        public_path = ROOT / "website/data/buddy-open-model-coding-lab.js"
        public_catalog = public_path.read_text(encoding="utf-8")
        self.assertIn("amazon-ergo-1.0", public_catalog)
        self.assertIn("frontier-amazon-ergo-bedrock", public_catalog)


if __name__ == "__main__":
    unittest.main()
