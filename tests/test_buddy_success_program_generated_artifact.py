from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BuddySuccessProgramGeneratedArtifactTests(unittest.TestCase):
    def test_public_javascript_payload_matches_canonical_generated_json(self):
        canonical = json.loads((ROOT / "config/generated/buddy_success_program.json").read_text(encoding="utf-8"))
        public_source = (ROOT / "website/data/buddy-success-program.js").read_text(encoding="utf-8")
        prefix = "window.BUDDY_SUCCESS_PROGRAM="
        self.assertTrue(public_source.startswith(prefix))
        payload = public_source[len(prefix):].strip()
        self.assertTrue(payload.endswith(";"))
        public_payload = json.loads(payload[:-1])
        self.assertEqual(public_payload, canonical)

    def test_public_payload_preserves_truth_and_approval_guards(self):
        public_source = (ROOT / "website/data/buddy-success-program.js").read_text(encoding="utf-8")
        payload = json.loads(public_source.split("=", 1)[1].strip()[:-1])
        contract = payload["truth_contract"]
        self.assertFalse(contract["millionaire_outcome_guaranteed"])
        self.assertTrue(contract["paid_actions_require_exact_per_action_approval"])
        self.assertTrue(contract["outreach_and_publishing_require_exact_per_action_approval"])
        self.assertFalse(contract["sensitive_credentials_collected_in_profile"])


if __name__ == "__main__":
    unittest.main()
