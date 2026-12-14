from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BuilderBotTaxonomyContractTests(unittest.TestCase):
    def test_schema_requires_operational_and_evidence_fields(self):
        schema = json.loads((ROOT / "schemas/builder_bot_record.schema.json").read_text(encoding="utf-8"))
        required = set(schema["required"])
        self.assertTrue({
            "capability_domain", "lifecycle_stage", "readiness_state", "permission_profile",
            "input_contract_ref", "output_contract_refs", "test_suites", "evidence_refs",
            "failure_families",
        }.issubset(required))
        self.assertEqual(schema["properties"]["lifecycle_stage"]["enum"][-1], "PRODUCTION_READY")

    def test_registry_and_failure_taxonomy_are_canonical_sources(self):
        registry = (ROOT / "buddy_os/registry/bot_registry.yaml").read_text(encoding="utf-8")
        taxonomy = (ROOT / "buddy_os/debugging/failure_taxonomy.yaml").read_text(encoding="utf-8")
        self.assertIn("taxonomy_contract:", registry)
        self.assertIn("require_exact_commit_evidence_for_readiness_transition: true", registry)
        for family in ("branch_management", "bot_agent", "evidence", "traceability", "external_blocker"):
            self.assertIn(f"  {family}:", taxonomy)
        self.assertIn("P0:", taxonomy)
        self.assertIn("PRODUCTION_READY", taxonomy)


if __name__ == "__main__":
    unittest.main()
