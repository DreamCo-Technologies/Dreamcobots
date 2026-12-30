"""Orphaned product pages stay linked from the shared nav (under More) and listed in the sitemap."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "website"
SITEMAP_BASE = "https://dreamco-technologies.github.io/Dreamcobots/"
VISIBLE_BAR_LINKS = 9

NAV_AND_SITEMAP_PAGES = [
    "buddy-live-demos.html",
    "bot-scores.html",
    "three-categories.html",
    "go-live.html",
    "production-checklist.html",
    "fail-closed-routes.html",
    "division-status.html",
]
SITEMAP_ONLY_PAGES = ["buddy-bootcamp.html"]


class PagesNavLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        nav = (WEB / "nav.js").read_text(encoding="utf-8")
        cls.hrefs = re.findall(r"\{\s*href:\s*'([^']+\.html)'", nav)
        cls.sitemap = (WEB / "sitemap.xml").read_text(encoding="utf-8")

    def test_every_nav_link_is_an_existing_page(self):
        missing = [h for h in self.hrefs if not (WEB / h).is_file()]
        self.assertEqual(missing, [])

    def test_nav_links_are_unique(self):
        self.assertEqual(len(self.hrefs), len(set(self.hrefs)))

    def test_orphaned_product_pages_are_under_more_in_nav(self):
        for page in NAV_AND_SITEMAP_PAGES:
            with self.subTest(page=page):
                self.assertTrue((WEB / page).is_file())
                self.assertIn(page, self.hrefs)
                self.assertGreaterEqual(self.hrefs.index(page), VISIBLE_BAR_LINKS)

    def test_linked_product_pages_are_in_sitemap(self):
        for page in NAV_AND_SITEMAP_PAGES + SITEMAP_ONLY_PAGES:
            with self.subTest(page=page):
                self.assertIn(f"<loc>{SITEMAP_BASE}{page}</loc>", self.sitemap)


if __name__ == "__main__":
    unittest.main()
