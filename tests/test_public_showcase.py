"""Public project identity and exact source approval checks."""

import hashlib
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.build_public_showcase import BASE, CATALOG, NS, PUBLIC_DOCS, load_reviewed
from tools.stage_public_pages import stage

ROOT = Path(__file__).resolve().parents[1]


class ShowcaseTests(unittest.TestCase):
    def test_real_artifact_and_navigation(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "artifact"
            stage(ROOT / "website", target)
            pages = [entry["page"] for entry, _ in load_reviewed(PUBLIC_DOCS)] + [
                CATALOG
            ]
            sitemap = ET.parse(target / "sitemap.xml")
            urls = [node.text for node in sitemap.findall(f"{{{NS}}}url/{{{NS}}}loc")]
            self.assertEqual(len(urls), len(set(urls)))
            for page in pages:
                content = (target / page).read_text()
                self.assertIn(BASE + "/" + page, urls)
                self.assertIn(f'rel="canonical" href="{BASE}/{page}"', content)
                self.assertIn("Irean Jordan", content)
                block = re.search(
                    r'<script type="application/ld\+json">(.*?)</script>', content
                )
                schema = json.loads(block.group(1))
                self.assertEqual(schema["@context"], "https://schema.org")
                self.assertNotIn("sameAs", schema["@graph"][0])
                self.assertIn('href="buddy-command-center.html"', content)
                self.assertIn('src="repository-actions.js"', content)
                self.assertNotIn("public_docs/", content)
            self.assertIn(CATALOG, (target / "public-documentation.html").read_text())
            self.assertIn(CATALOG, (target / "buddy.html").read_text())
            catalog = json.loads(
                (target / "data/public-showcase-catalog.json").read_text()
            )
            self.assertFalse(catalog["indexing_verified"])
            self.assertFalse(catalog["production_verified"])
            self.assertEqual(len(catalog["entries"]), 5)
            self.assertTrue(
                all(
                    set(entry) == {"title", "description", "url"}
                    for entry in catalog["entries"]
                )
            )
            self.assertFalse(list(target.rglob("*.md")))

    def test_unapproved_source_and_changed_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "public_docs"
            shutil.copytree(PUBLIC_DOCS, root)
            (root / "unapproved.md").write_text("# Never publish this")
            reviewed = load_reviewed(root)
            self.assertEqual(len(reviewed), 5)
            (root / "overview.md").write_text("# Changed after review")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                load_reviewed(root)

    def test_unsafe_even_if_digest_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "public_docs"
            shutil.copytree(PUBLIC_DOCS, root)
            manifest = root / "approved.json"
            data = json.loads(manifest.read_text())
            entry = data["entries"][0]
            for bad in (
                "# <script>alert(1)</script>",
                "# [unsafe](javascript:alert(1))",
                "# API_KEY = sensitive",
                "# /home/private/file",
            ):
                payload = bad.encode()
                (root / entry["source"]).write_bytes(payload)
                entry["sha256"] = hashlib.sha256(payload).hexdigest()
                manifest.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    load_reviewed(root)
            entry["source"] = "../README.md"
            manifest.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "invalid or duplicate"):
                load_reviewed(root)


if __name__ == "__main__":
    unittest.main()
