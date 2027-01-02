import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from tools import build_public_library as library

ROOT = Path(__file__).resolve().parents[1]


class PublicLibraryTests(unittest.TestCase):
    def test_reader_documents_are_included_and_working_notes_are_not(self):
        names = library.tracked_markdown()
        self.assertIn("README.md", names)
        self.assertGreater(sum(name.startswith("bots/") for name in names), 1000)
        self.assertFalse([name for name in names if name.startswith(library.EXCLUDED)])

    def test_links_point_to_pages_site_files_or_source(self):
        pages = {"docs/a.md", "docs/b c.md"}
        targets: set[str] = set()
        self.assertEqual(
            library.rewrite("b%20c.md#part", "docs/a.md", pages, targets),
            f"{library.BASE}/library/docs/b%20c.html#part",
        )
        self.assertEqual(targets, {"docs/b c.md"})
        self.assertEqual(
            library.rewrite("../website/buddy.html", "docs/a.md", pages, targets),
            f"{library.BASE}/buddy.html",
        )
        self.assertEqual(
            library.rewrite("../tools/x.py", "docs/a.md", pages, targets),
            f"{library.SOURCE}/tools/x.py",
        )
        self.assertEqual(library.rewrite("#here", "docs/a.md", pages, targets), "#here")

    def test_documents_cannot_add_scripts_or_unsafe_links(self):
        html, _ = library.render(
            "docs/a.md",
            "# Hi\n\n<script>alert(1)</script>\n\n[x](javascript:alert(1))",
            {"docs/a.md"},
        )
        self.assertNotIn("<script", html)
        self.assertNotIn('href="javascript', html)
        page = library.shell("library/a.html", "</script><b>", "x", "")
        self.assertEqual(page.count("</script>"), 1)

    def test_repeated_headings_get_different_anchors(self):
        html, _ = library.render("a.md", "## Same\n\n## Same", {"a.md"})
        self.assertEqual(re.findall(r'<h2 id="([^"]+)"', html), ["same", "same-1"])

    def test_robots_lists_the_library_sitemap(self):
        robots = (ROOT / "website" / "robots.txt").read_text(encoding="utf-8")
        self.assertIn(f"Sitemap: {library.BASE}/library-sitemap.xml", robots)

    def test_every_home_page_link_opens_a_real_file(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        links = [urlsplit(link) for link in re.findall(r'href="([^"#]+)"', home)]
        missing = [
            link.path
            for link in links
            if not link.scheme
            and not (
                ROOT
                / (link.path + "index.html" if link.path.endswith("/") else link.path)
            ).is_file()
        ]
        self.assertEqual(missing, [])


class PublicSearchVisibilityTests(unittest.TestCase):
    def test_private_markdown_is_not_index_eligible(self):
        self.assertTrue(library.public_index_eligible("docs/guide.md", "# Guide"))
        for path, text in (
            ("docs/private/report.md", "# Hidden"),
            ("docs/AGENTS.md", "# Working notes"),
            ("docs/guide.md", "---\npublic: false\n---\n# Hidden"),
            ("docs/guide.md", "---\nproprietary: 'true'\n---\n# Hidden"),
            ("docs/guide.md", "---\nrobots: noindex, nofollow\n---\n# Hidden"),
        ):
            self.assertFalse(library.public_index_eligible(path, text))

    def test_identical_headings_get_distinct_search_titles(self):
        titles = library.disambiguate_titles(
            {
                "docs/a.md": "Local AI",
                "docs/b.md": "Local AI",
                "docs/c.md": "Guide",
                "docs/d.md": "Unique",
            },
            {"Guide"},
        )
        self.assertEqual(len(set(titles.values())), 4)
        self.assertEqual(titles["docs/d.md"], "Unique")
        self.assertIn("docs/a", titles["docs/a.md"])

    def test_canonical_url_matches_structured_data_and_encodes_path(self):
        import json

        page = library.shell("library/a b.html", "Local AI", "Description", "")
        canonical = f"{library.BASE}/library/a%20b.html"
        self.assertIn(f'rel="canonical" href="{canonical}"', page)
        self.assertIn(f'property="og:url" content="{canonical}"', page)
        graph = json.loads(re.search(r'application/ld\+json">(.*?)</script>', page)[1])
        self.assertEqual(graph["url"], canonical)
        self.assertEqual(graph["publisher"]["founder"]["name"], "Irean Jordan")

    def test_generated_library_uses_current_content_and_does_not_mirror_holds(self):
        import json
        import tempfile
        from unittest.mock import patch

        category = {"key": "other-review", "name": "Docs", "description": "Guides"}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            site = root / "site"
            site.mkdir()
            (site / "sitemap.xml").write_text("<urlset/>")
            (root / "website").mkdir()
            names = ["docs/a b.md", "docs/c.md", "docs/private.md", "docs/optout.md"]
            for name, value in zip(
                names,
                [
                    "# Local AI guide\n\nUseful public content.",
                    "# Local AI guide\n\nUseful public content.",
                    "# Private contents",
                    "---\npublic: false\n---\n# Withheld contents",
                ],
                strict=True,
            ):
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(value)
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"documents": [], "categories": [category]}))
            programs = root / "programs.json"
            programs.write_text('{"programs":[]}')
            with (
                patch.multiple(
                    library,
                    ROOT=root,
                    CATALOG=catalog,
                    PROGRAMS=programs,
                    LIBRARY_INDEX=root / "index.json",
                    EXCLUSIONS=root / "exclusions.json",
                ),
                patch.object(library, "tracked_markdown", return_value=names),
            ):
                result = library.build(site)
            self.assertEqual(result["documents"], 2)
            self.assertEqual(result["withheld"], 2)
            self.assertEqual(result["duplicate_aliases"], 1)
            sitemap = (site / "library-sitemap.xml").read_text()
            self.assertIn(f"{library.BASE}/library/", sitemap)
            self.assertIn("a%20b.html", sitemap)
            self.assertNotIn("c.html", sitemap)
            self.assertNotIn("private", sitemap)
            self.assertNotIn("optout", sitemap)
            self.assertFalse((site / "library/docs/private.html").exists())
            self.assertFalse((site / "library/docs/optout.html").exists())
            self.assertIn("a%20b.html", (site / "library/docs/c.html").read_text())

    def test_held_source_never_appears_in_volume_or_jekyll_stage(self):
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            docs = root / "docs"
            volume = docs / "library/subject/volume-01.md"
            volume.parent.mkdir(parents=True)
            visible = docs / "guide.md"
            visible.write_text("# Public guide")
            held_file = docs / "restricted note.md"
            held_file.write_text("---\npublic: false\n---\n# Unpublished material")
            held_mdx = docs / "hidden.mdx"
            held_mdx.write_text("---\nprivate: true\n---\n# Unpublished MDX")
            volume.write_text(
                '---\nsources:\n  - "docs/guide.md"\n  - "docs/restricted note.md"\n---\nUnpublished material'
            )
            names = [
                file.relative_to(root).as_posix()
                for file in (visible, held_file, volume)
            ]
            with (
                patch.multiple(library, ROOT=root, EXCLUSIONS=root / "exclusions.json"),
                patch.object(library, "tracked_markdown", return_value=names),
            ):
                selected, held = library.select_public()
                self.assertEqual(list(selected), ["docs/guide.md"])
                self.assertTrue(set(names[1:]) <= held)
                stage = root / "staging"
                library.stage_docs(stage)
                self.assertTrue((stage / "guide.md").exists())
                self.assertFalse((stage / "restricted note.md").exists())
                self.assertFalse((stage / "hidden.mdx").exists())
                self.assertFalse((stage / "library").exists())
                self.assertTrue(
                    held_file.exists() and volume.exists() and held_mdx.exists()
                )
                site = root / "site"
                site.mkdir()
                library.verify_held_artifact(site)
                (site / "restricted note.html").write_text("unpublished")
                with self.assertRaises(SystemExit):
                    library.verify_held_artifact(site)
                (site / "restricted note.html").unlink()
                (site / "hidden.html").write_text("unpublished")
                with self.assertRaises(SystemExit):
                    library.verify_held_artifact(site)

    def test_held_links_are_not_rewritten_as_public_source_links(self):
        body, _ = library.render(
            "docs/guide.md",
            "[unpublished](restricted%20note.md) [explicit](https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/docs/restricted%20note.md)",
            {"docs/guide.md"},
            {"docs/restricted note.md"},
        )
        self.assertEqual(body.count('href="#withheld-document"'), 2)
        self.assertNotIn("restricted%20note.md", body)

    def test_root_fallback_is_real_indexable_content_not_redirect(self):
        fallback = (ROOT / "library/index.html").read_text()
        self.assertNotIn('http-equiv="refresh"', fallback)
        self.assertIn(
            'rel="canonical" href="https://dreamco-technologies.github.io/Dreamcobots/library/"',
            fallback,
        )
        self.assertIn("Irean Jordan", fallback)
        self.assertIn("KNOWLEDGE_DISCOVERY_STANDARD.md", fallback)
        home = (ROOT / "index.html").read_text()
        self.assertIn("Irean Jordan", home)
        self.assertIn('href="library/"', home)


if __name__ == "__main__":
    unittest.main()
