import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ForeclosureFinderPrivacyTests(unittest.TestCase):
    def test_source_profile_uses_property_only_capabilities(self):
        source = json.loads((ROOT / "App_bots" / "DreamLoans.json").read_text(encoding="utf-8"))
        bot = next(row for row in source["bots"] if row["slug"] == "foreclosure-finder")
        combined = " ".join([bot["description"], *bot["capabilities"]]).lower()
        self.assertNotIn("owner contact data enrichment", combined)
        self.assertNotIn("skip tracing", combined)
        self.assertIn("property-level", bot["description"].lower())
        self.assertIn("authorized", combined)

    def test_division_projection_matches_property_only_capabilities(self):
        catalog = json.loads((ROOT / "config" / "divisions" / "dreamloans.json").read_text(encoding="utf-8"))
        rows = [row for row in catalog["capabilities"] if row.get("source_bot_slug") == "foreclosure-finder"]
        names = {row["name"].lower() for row in rows}
        self.assertEqual(len(rows), 8)
        self.assertNotIn("owner contact data enrichment", names)
        self.assertNotIn("skip tracing integration", names)
        self.assertTrue(all("authorized" in name or "property" in name or "parcel" in name or "source" in name or "equity" in name or "auction" in name or "reo" in name for name in names))

    def test_markdown_profile_explains_prohibited_personal_targeting(self):
        profile = (ROOT / "bots" / "foreclosure-finder.md").read_text(encoding="utf-8").lower()
        for phrase in ("divorce", "death", "probate", "illness", "financial hardship"):
            self.assertIn(phrase, profile)
        self.assertIn("no owner-contact enrichment", profile)
        self.assertIn("no owner-contact enrichment, skip tracing, or outreach automation", profile)


if __name__ == "__main__":
    unittest.main()
