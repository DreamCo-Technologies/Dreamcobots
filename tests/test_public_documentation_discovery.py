"""Validate crawl discovery without exporting private document metadata."""

import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1] / "website"
BASE = "https://dreamco-technologies.github.io/Dreamcobots"
REPO = "https://github.com/DreamCo-Technologies/Dreamcobots"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag in {"a", "link"}:
            self.hrefs.append(dict(attrs).get("href"))


class PublicDocumentationTests(unittest.TestCase):
    def test_catalog_is_explicit_and_metadata_only(self):
        data = json.loads(
            (ROOT / "data/public-documentation-discovery.json").read_text()
        )
        self.assertFalse(data["indexing_verified"])
        self.assertFalse(data["production_verified"])
        entries = data["entries"]
        self.assertEqual(
            {entry["url"] for entry in entries},
            {
                REPO + "/blob/main/README.md",
                BASE + "/repository-guide.html",
                BASE + "/buddy-capabilities.html",
                BASE + "/production-evidence.html",
            },
        )
        self.assertTrue(
            all(set(entry) == {"kind", "title", "url"} for entry in entries)
        )
        self.assertEqual(len(entries), 4)

    def test_crawl_paths_and_static_links(self):
        sitemap = ElementTree.parse(ROOT / "sitemap.xml")
        urls = [
            node.text
            for node in sitemap.findall(
                "{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
            )
        ]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertIn(BASE + "/public-documentation.html", urls)
        for url in urls:
            self.assertTrue(url.startswith(BASE + "/"))
            self.assertTrue(
                (ROOT / (url.removeprefix(BASE + "/") or "index.html")).is_file()
            )
        self.assertNotIn(BASE + "/documentation-library.html", urls)
        self.assertIn(
            "Sitemap: " + BASE + "/sitemap.xml", (ROOT / "robots.txt").read_text()
        )
        parser = Links()
        parser.feed((ROOT / "public-documentation.html").read_text())
        self.assertIn(BASE + "/public-documentation.html", parser.hrefs)
        self.assertIn("data/public-documentation-discovery.json", parser.hrefs)
        for href in parser.hrefs:
            if href and not urlsplit(href).scheme:
                self.assertTrue((ROOT / href).is_file())


if __name__ == "__main__":
    unittest.main()
