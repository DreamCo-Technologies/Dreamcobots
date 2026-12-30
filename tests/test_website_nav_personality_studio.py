import unittest
from pathlib import Path


class WebsiteNavPersonalityStudioTests(unittest.TestCase):
    def test_shared_navigation_exposes_personality_and_culture_studio(self):
        root = Path(__file__).resolve().parents[1]
        nav = (root / "website" / "nav.js").read_text(encoding="utf-8")
        self.assertIn("buddy-personality-studio.html", nav)
        self.assertIn("Personality & Culture Studio", nav)
        page = root / "website" / "buddy-personality-studio.html"
        self.assertTrue(page.is_file())


if __name__ == "__main__":
    unittest.main()
