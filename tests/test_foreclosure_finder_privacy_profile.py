import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ForeclosureFinderPrivacyProfileTests(unittest.TestCase):
    def test_catalog_capabilities_and_system_prompt_are_property_only(self):
        catalog = json.loads((ROOT / "App_bots" / "DreamLoans.json").read_text(encoding="utf-8"))
        profile = next(item for item in catalog["bots"] if item["slug"] == "foreclosure-finder")
        active_text = " ".join([profile["description"], profile["systemPrompt"], *profile["capabilities"]]).lower()
        self.assertNotIn("owner contact data enrichment", active_text)
        self.assertNotIn("skip tracing integration", active_text)
        self.assertIn("never collect, infer, enrich, store, or return owner names", active_text)
        self.assertIn("foreclosure or auction status is property-status evidence", active_text)
        self.assertIn("jurisdiction approval", active_text)
        self.assertEqual(len(profile["capabilities"]), len(set(profile["capabilities"])))

    def test_markdown_profile_matches_catalog_and_keeps_negative_controls(self):
        catalog = json.loads((ROOT / "App_bots" / "DreamLoans.json").read_text(encoding="utf-8"))
        profile = next(item for item in catalog["bots"] if item["slug"] == "foreclosure-finder")
        markdown = (ROOT / "bots" / "foreclosure-finder.md").read_text(encoding="utf-8")
        capability_block = re.search(r"## Capabilities\\n(.*?)(?=\\n## )", markdown, re.S)
        self.assertIsNotNone(capability_block)
        listed = [line[2:].strip() for line in capability_block.group(1).splitlines() if line.startswith("- ")]
        self.assertEqual(listed, profile["capabilities"])
        self.assertIn("does not target people based on personal circumstances", markdown.lower())
        self.assertIn("no owner-contact enrichment, skip tracing, or outreach automation", markdown.lower())
        self.assertNotIn("owner contact data enrichment", markdown.lower())
        self.assertNotIn("skip tracing integration", markdown.lower())


if __name__ == "__main__":
    unittest.main()
