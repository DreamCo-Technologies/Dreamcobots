"""Cover shared nav and SEO generator changes with a focused regression test."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NavSeoSiteTests(unittest.TestCase):
    def test_nav_keeps_merged_orphan_links_and_new_payment_pages(self):
        nav = (ROOT / "website/nav.js").read_text(encoding="utf-8")
        for name in (
            "buddy-live-demos.html",
            "bot-scores.html",
            "three-categories.html",
            "go-live.html",
            "production-checklist.html",
            "fail-closed-routes.html",
            "division-status.html",
            "dreampayments.html",
            "merchant-value.html",
        ):
            self.assertIn(f"href: '{name}'", nav)
            self.assertTrue((ROOT / "website" / name).is_file())

    def test_seo_generator_loads_shared_nav_on_studio_pages(self):
        source = (ROOT / "scripts/build_seo_site.py").read_text(encoding="utf-8")
        self.assertIn('NAV_MOUNT_ID = "nav-placeholder"', source)
        self.assertIn('src="nav.js"', source)
        for name in (
            "hollywood-studio.html",
            "music-studio.html",
            "investors.html",
            "irean-jordan.html",
        ):
            page = (ROOT / "website" / name).read_text(encoding="utf-8")
            self.assertIn('src="nav.js"', page)


if __name__ == "__main__":
    unittest.main()
