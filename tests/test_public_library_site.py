"""The public library site: subjects, volumes, privacy hold-backs and search discovery."""

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tools import build_public_library as library
from tools import check_public_privacy as privacy

ROOT = Path(__file__).resolve().parents[1]


class PublicLibrarySiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.tmp.name) / "site"
        shutil.copytree(ROOT / "website", cls.site)
        cls.result = library.build(cls.site)
        cls.sitemap = (cls.site / "library-sitemap.xml").read_text(encoding="utf-8")
        cls.held = json.loads(
            (ROOT / "config/public-library-exclusions.json").read_text()
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_subject_has_an_indexed_page(self):
        index = json.loads((ROOT / "docs/library/index.json").read_text())
        for subject in index["categories"]:
            url = f"library/collections/{subject['id']}.html"
            self.assertTrue((self.site / url).is_file(), url)
            self.assertIn(f"{library.BASE}/{url}", self.sitemap)
        self.assertIn(f"{library.BASE}/library/collections/index.html", self.sitemap)

    def test_volumes_can_be_read_but_are_not_listed_by_search_engines(self):
        volume = next(self.site.glob("library/docs/library/*/volume-*.html"))
        html = volume.read_text(encoding="utf-8")
        self.assertIn('content="noindex,follow"', html)
        self.assertNotIn("/library/docs/library/", self.sitemap)
        self.assertTrue(list(self.site.glob("library/volumes/*/volume-*.md")))

    def test_held_back_documents_and_volumes_are_not_published(self):
        for path in self.held["documents"] + self.held["volumes"]:
            self.assertFalse((self.site / library.page_for(path)).exists(), path)
            self.assertNotIn(library.page_for(path), self.sitemap)
        published = json.loads((self.site / "library/index.json").read_text())
        paths = {row["path"] for row in published["documents"]}
        self.assertFalse(paths & set(self.held["documents"]))
        self.assertFalse([p for p in paths if p.startswith(library.EXCLUDED)])

    def test_working_notes_volume_is_held_back(self):
        self.assertIn(
            "docs/library/agents-and-instructions/volume-01.md", self.held["volumes"]
        )

    def test_exclusions_file_is_up_to_date(self):
        data, _ = privacy.run()
        self.assertEqual(sorted(data["documents"]), sorted(self.held["documents"]))
        self.assertEqual(sorted(data["volumes"]), sorted(self.held["volumes"]))

    def test_pages_carry_search_metadata(self):
        home = (self.site / "library/index.html").read_text(encoding="utf-8")
        data = json.loads(
            re.search(r'application/ld\+json">(.*?)</script>', home, re.DOTALL)[1]
        )
        types = {node["@type"] for node in data["@graph"]}
        self.assertTrue({"CollectionPage", "Organization", "WebSite"} <= types)
        page = (self.site / library.page_for("README.md")).read_text(encoding="utf-8")
        self.assertIn('<meta name="description"', page)
        self.assertIn('rel="canonical"', page)

    def test_llms_txt_lists_the_library(self):
        text = (self.site / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("## Documentation library", text)
        self.assertEqual(text.count("## Documentation library"), 1)

    def test_scanner_catches_secrets_and_personal_details(self):
        text = (
            "key sk_live_"
            + "a" * 24
            + "\ncall 815-555-0000 or 815 204 7766, mail jo@gmail.com, you@example.com"
        )
        kinds = {
            h["kind"]
            for h in privacy.scan("docs/x.md", text)
            if h["level"] == "exclude"
        }
        self.assertEqual(
            kinds, {"Stripe secret or restricted key", "Phone number", "Email address"}
        )


if __name__ == "__main__":
    unittest.main()
