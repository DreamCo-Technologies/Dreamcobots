"""Regression checks for GitHub Pages sitemap, canonical, and button wiring."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_pages_discovery as discovery
import sync_pages_discovery as sync


class PagesDiscoveryTests(unittest.TestCase):
    def test_sync_check_matches_committed_discovery_files(self):
        self.assertEqual(sync.main(["--check"]), 0)

    def test_sync_generator_keeps_library_fallback_crawlable(self):
        fallback = ROOT / "library/index.html"
        planned = sync.planned_files()[fallback]
        self.assertEqual(planned, fallback.read_text(encoding="utf-8"))
        self.assertNotIn('http-equiv="refresh"', planned)
        self.assertIn('name="robots" content="index,follow"', planned)
        self.assertIn(f'rel="canonical" href="{sync.BASE}/library/"', planned)
        self.assertIn("Irean Jordan", planned)
        for href in re.findall(r'href="([^"#]+)"', planned):
            parsed = urlsplit(href)
            if not parsed.scheme:
                target = (fallback.parent / parsed.path).resolve()
                if target.is_dir():
                    target /= "index.html"
                self.assertTrue(target.is_file(), href)
        # The branch-root sitemap must not advertise generated-only article pages.
        self.assertIn(f"<loc>{sync.BASE}/library/</loc>", sync.LIBRARY_SITEMAP)
        self.assertNotIn("/library/docs/", sync.LIBRARY_SITEMAP)

    def test_live_layout_sitemap_canonicals_and_buttons(self):
        result = discovery.check()
        self.assertEqual(result["sitemap_404"], [])
        self.assertEqual(result["canonical_misses"], [])
        self.assertEqual(result["unhandled_buttons"], [])
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["ok"])

    def test_deploy_workflow_still_expects_site_root_sitemap_urls(self):
        workflow = (ROOT / ".github/workflows/deploy-buddy-pages.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("root / relative", workflow)
        self.assertIn("Sitemap: {base}/sitemap.xml", workflow)
        self.assertIn(
            "if: github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'",
            workflow,
        )
        sitemap = (ROOT / "website/sitemap.xml").read_text(encoding="utf-8")
        self.assertNotIn("/website/", sitemap)
        self.assertIn(
            "https://dreamco-technologies.github.io/Dreamcobots/buddy.html", sitemap
        )

    def test_only_the_private_no_network_page_may_skip_the_shared_menu(self):
        without_menu = [
            page.name
            for page in sorted((ROOT / "website").glob("*.html"))
            if page.name != "404.html" and "nav.js" not in page.read_text("utf-8")
        ]
        self.assertEqual(without_menu, ["buddy-failure-report.html"])
        page = (ROOT / "website/buddy-failure-report.html").read_text("utf-8")
        self.assertIn("connect-src 'none'", page)
        self.assertIn('href="command-center.html"', page)
        self.assertIn("repository-actions.js", page)

    def test_merged_pr_21168_entries_remain_linked(self):
        nav = (ROOT / "website/nav.js").read_text(encoding="utf-8")
        sitemap = (ROOT / "website/sitemap.xml").read_text(encoding="utf-8")
        for name in (
            "buddy-live-demos.html",
            "bot-scores.html",
            "three-categories.html",
            "go-live.html",
            "production-checklist.html",
            "fail-closed-routes.html",
            "division-status.html",
        ):
            self.assertIn(f"href: '{name}'", nav)
            self.assertIn(f"/{name}</loc>", sitemap)
        self.assertIn("/buddy-bootcamp.html</loc>", sitemap)


if __name__ == "__main__":
    unittest.main()
