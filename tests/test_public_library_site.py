"""The public library site: subjects, volumes, privacy hold-backs and search discovery."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import build_public_library as library
from tools import check_public_privacy as privacy

ROOT = Path(__file__).resolve().parents[1]


class PublicLibrarySiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Volumes are build output, not committed: build them as CI does.
        subprocess.run(
            [sys.executable, str(ROOT / "tools/build_md_library.py")],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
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
        self.assertLessEqual({"CollectionPage", "Organization", "WebSite"}, types)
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


class ReviewFixTests(unittest.TestCase):
    def test_the_internal_index_is_never_published(self):
        self.assertNotIn("docs/LIBRARY_INDEX.md", library.tracked_markdown())

    def test_volume_contents_anchors_work_and_other_html_stays_text(self):
        html, _ = library.render(
            "docs/library/x/volume-01.md",
            '<a id="src-docs-a-md"></a>\n\n## A\n\n<a id="x" onclick="y"></a>\n',
            set(),
        )
        self.assertIn('<a id="src-docs-a-md"></a>', html)
        self.assertNotIn("onclick=", html.replace("onclick=&quot;", ""))
        self.assertIn("&lt;a id=", html)

    def test_reviewed_approvals_release_a_flagged_document(self):
        flagged = json.loads(
            (ROOT / "config/public-library-exclusions.json").read_text()
        )["documents"]
        self.assertTrue(flagged)
        target = flagged[0]
        tmp = Path(tempfile.mkdtemp()) / "approvals.json"
        old = privacy.APPROVALS
        try:
            tmp.write_text(json.dumps({"approved": [{"path": target}]}))
            privacy.APPROVALS = tmp
            data, _ = privacy.run()
            self.assertIn(
                target, data["documents"], "an approval needs a person and a reason"
            )
            tmp.write_text(
                json.dumps(
                    {
                        "approved": [
                            {
                                "path": target,
                                "approved_by": "owner",
                                "reason": "checked",
                            }
                        ]
                    }
                )
            )
            data, _ = privacy.run()
            self.assertNotIn(target, data["documents"])
            self.assertIn(target, data["approved"])
        finally:
            privacy.APPROVALS = old

    def test_withhold_removes_held_documents_from_docs_only(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import withhold_public_docs as withhold

        root = Path(tempfile.mkdtemp())
        (root / "config").mkdir()
        (root / "docs/library/a").mkdir(parents=True)
        (root / "reports").mkdir()
        (root / "docs/LIBRARY_INDEX.md").write_text("index")
        (root / "docs/library/a/volume-01.md").write_text("held")
        (root / "docs/keep.md").write_text("keep")
        (root / "reports/x.md").write_text("outside docs")
        (root / "config/public-library-exclusions.json").write_text(
            json.dumps(
                {
                    "documents": ["reports/x.md"],
                    "volumes": ["docs/library/a/volume-01.md"],
                }
            )
        )
        removed = withhold.withhold(root)
        self.assertEqual(
            sorted(removed), ["docs/LIBRARY_INDEX.md", "docs/library/a/volume-01.md"]
        )
        self.assertTrue((root / "docs/keep.md").exists())
        self.assertTrue((root / "reports/x.md").exists())
        shutil.rmtree(root, ignore_errors=True)
