"""Coverage for the shared industry engine, funding register, and specs."""

from __future__ import annotations

import unittest

from buddy.industries import load_industry_pack
from buddy.industries.engine import analyze_record
from buddy.industries.funding import funding_record
from buddy.industries.specs import spec_by_id


class IndustriesEngineFundingSpecsTests(unittest.TestCase):
    def test_pack_engine_funding_and_specs_stay_offline(self):
        spec = spec_by_id("government")
        pack = load_industry_pack("government")
        self.assertEqual(pack["id"], spec["id"])
        self.assertFalse(pack["production_ready"])
        analysis = analyze_record("government", spec["sample_inputs"])
        self.assertFalse(analysis["side_effects"]["external_write"])
        funding = funding_record("government", spec["grants_keyword"])
        self.assertEqual(funding["grants"]["federal"]["status"], "source_linked")
        self.assertEqual(funding["contracts"]["private_rfp"]["status"], "unverified")
        self.assertNotIn("api_key=", str(funding))


if __name__ == "__main__":
    unittest.main()
