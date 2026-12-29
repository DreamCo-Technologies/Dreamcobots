"""Exercise the exact static deployment projection, not a live release."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.stage_public_pages import stage

ROOT = Path(__file__).resolve().parents[1]


class PublicPagesStagingTests(unittest.TestCase):
    def test_real_artifact_is_public_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "site"
            stage(ROOT / "website", target)
            for name in (
                "index.html",
                "public-documentation.html",
                "documentation-library.html",
                "buddy-command-center.html",
                "sitemap.xml",
                "robots.txt",
                ".nojekyll",
            ):
                self.assertTrue((target / name).is_file(), name)
            self.assertFalse(list(target.rglob("*.md")))
            self.assertEqual(
                (target / "service-worker.js").read_text().count("-public-docs-v1"), 2
            )
            for name in (
                "markdown-audit.html",
                "markdown-gap-audit.html",
                "documentation-library.html",
            ):
                content = (target / name).read_text()
                self.assertIn("authorized checkout", content)
                self.assertNotIn("data-doc=", content)
                self.assertIn('src="repository-actions.js"', content)
                self.assertIn('href="public-documentation.html"', content)
            data = json.loads(
                (target / "data/markdown-requirements-audit.json").read_text()
            )
            self.assertFalse(data["inventory_available"])
            self.assertEqual(data["items"], [])
            original = json.loads(
                (ROOT / "website/data/markdown-requirements-audit.json").read_text()
            )
            self.assertEqual(data["source_snapshot_counts"], original["counts"])
            data = json.loads(
                (target / "data/markdown-implementation-gap-audit.json").read_text()
            )
            self.assertFalse(data["inventory_available"])
            self.assertEqual(data["documents"], [])
            search = (target / "data/markdown-documentation-search.js").read_text()
            compact = json.loads(
                search.removeprefix("window.DREAMCO_MARKDOWN_DOCUMENTATION_DATA=")
                .strip()
                .removesuffix(";")
            )
            self.assertEqual([row["e"] for row in compact["documents"]], ["README.md"])
            browser = json.loads(
                (target / "data/command-center/repository-browser.json").read_text()
            )
            self.assertEqual(browser["summary"]["files"], len(browser["items"]))
            self.assertTrue(
                all(
                    row["path"] == "README.md" or row["path"].startswith("website/")
                    for row in browser["items"]
                )
            )
            self.assertIn("public-documentation.html", (target / "nav.js").read_text())
            self.assertNotIn(
                "data-doc=", (target / "documentation-library.html").read_text()
            )
            self.assertIn(
                "data-doc=", (ROOT / "website/documentation-library.html").read_text()
            )

    def test_unreviewed_paths_and_excerpts_do_not_enter_artifact(self):
        marker = "synthetic-private-fixture"
        hidden = "docs/" + marker + ".md"
        entry = {"path": hidden, "excerpt": marker}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "website"
            shutil.copytree(ROOT / "website", source)
            for filename, field in (
                ("data/markdown-requirements-audit.json", "items"),
                ("data/markdown-implementation-gap-audit.json", "documents"),
                ("data/pages-connection-index.json", "files"),
                ("data/command-center/repository-browser.json", "items"),
                ("data/command-center/documentation-status.json", "items"),
            ):
                path = source / filename
                data = json.loads(path.read_text())
                data[field].append(entry)
                path.write_text(json.dumps(data))
            path = source / "data/master-directive-status.json"
            data = json.loads(path.read_text())
            data["unified_plan"]["sources"].append(entry)
            path.write_text(json.dumps(data))
            path = source / "data/repository-connections.json"
            data = json.loads(path.read_text())
            data["repositories"][0]["files"].append(entry)
            path.write_text(json.dumps(data))
            (source / "documentation-library.html").write_text(marker)
            (source / "data/markdown-documentation-search.js").write_text(marker)
            target = root / "artifact"
            stage(source, target)
            for path in target.rglob("*"):
                if path.is_file() and path.suffix in {
                    ".html",
                    ".js",
                    ".json",
                    ".txt",
                    ".xml",
                }:
                    self.assertNotIn(marker, path.read_text(), str(path))
            self.assertIn(marker, (source / "documentation-library.html").read_text())
            # A mistakenly copied private engineering report is rejected, not published.
            engineering = source / "data/engineering-scan-catalog.json"
            valid = engineering.read_text()
            leaked = json.loads(valid)
            leaked["entries"][0]["source_evidence"] = [entry]
            engineering.write_text(json.dumps(leaked))
            with self.assertRaisesRegex(ValueError, "invalid public engineering entry"):
                stage(source, root / "bad-engineering")
            engineering.write_text(valid)
            # Unknown payload locations fail closed rather than shipping a known internal path.
            (source / "unexpected.html").write_text(".agents/memory/" + marker)
            with self.assertRaisesRegex(ValueError, "unreviewed internal agent path"):
                stage(source, root / "artifact2")

    def test_rejects_raw_markdown_symlinks_and_nonfresh_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "website"
            source.mkdir()
            (source / "private.md").write_text("unapproved")
            with self.assertRaisesRegex(ValueError, "non-public file type"):
                stage(source, root / "artifact1")
            (source / "private.md").unlink()
            (source / "unexpected.html").symlink_to(root / "outside.html")
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                stage(source, root / "artifact2")
            with self.assertRaisesRegex(ValueError, "fresh"):
                stage(source, root / "artifact2")


if __name__ == "__main__":
    unittest.main()
