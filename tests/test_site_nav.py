import unittest
from pathlib import Path

WEBSITE = Path(__file__).resolve().parents[1] / "website"


class SiteNavTests(unittest.TestCase):
    def test_shared_menu_opens_the_library_and_institute(self):
        menu = (WEBSITE / "nav.js").read_text(encoding="utf-8")
        for page in (
            "documentation-library.html",
            "dreamco-institute.html",
            "industries.html",
            "learn-by-doing.html",
        ):
            self.assertIn(f"href: '{page}'", menu)
            self.assertTrue((WEBSITE / page).is_file())


if __name__ == "__main__":
    unittest.main()
