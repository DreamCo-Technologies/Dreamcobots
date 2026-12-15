from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.master_preflight_repair import rewrite_markdown_links


class MarkdownLinkRepairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "docs").mkdir()
        (self.root / "reference").mkdir()
        (self.root / "docs" / "guide.md").write_text("", encoding="utf-8")
        (self.root / "reference" / "PRODUCT_ROADMAP.md").write_text("# Roadmap\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_unique_basename_is_rewritten_to_correct_relative_path(self):
        source = self.root / "docs" / "guide.md"
        text = "[roadmap](../missing/PRODUCT_ROADMAP.md#goals)"
        updated, repairs, unresolved = rewrite_markdown_links(text, source, self.root, apply=True)
        self.assertEqual(updated, "[roadmap](../reference/PRODUCT_ROADMAP.md#goals)")
        self.assertEqual(len(repairs), 1)
        self.assertEqual(unresolved, [])

    def test_ambiguous_basename_is_never_rewritten(self):
        source = self.root / "docs" / "guide.md"
        (self.root / "other").mkdir()
        (self.root / "other" / "PRODUCT_ROADMAP.md").write_text("# Other\n", encoding="utf-8")
        text = "[roadmap](../missing/PRODUCT_ROADMAP.md)"
        updated, repairs, unresolved = rewrite_markdown_links(text, source, self.root, apply=True)
        self.assertEqual(updated, text)
        self.assertEqual(repairs, [])
        self.assertEqual(unresolved, [ "../missing/PRODUCT_ROADMAP.md" ])

    def test_external_and_fragment_only_links_are_untouched(self):
        source = self.root / "docs" / "guide.md"
        text = "[site](https://example.com) [section](#part)"
        updated, repairs, unresolved = rewrite_markdown_links(text, source, self.root, apply=True)
        self.assertEqual(updated, text)
        self.assertEqual(repairs, [])
        self.assertEqual(unresolved, [])


if __name__ == "__main__":
    unittest.main()
