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

    def test_shared_menu_opens_the_library_and_institute(self):
        menu = (ROOT / "website" / "nav.js").read_text(encoding="utf-8")
        for page in ("documentation-library.html", "dreamco-institute.html"):
            self.assertIn(f"href: '{page}'", menu)
            self.assertTrue((ROOT / "website" / page).is_file())

    def test_every_home_page_link_opens_a_real_file(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        links = [urlsplit(link) for link in re.findall(r'href="([^"#]+)"', home)]
        missing = [
            link.path
            for link in links
            if not link.scheme and not (ROOT / link.path).is_file()
        ]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
