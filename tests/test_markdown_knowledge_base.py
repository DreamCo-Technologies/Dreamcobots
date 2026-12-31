from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

from scripts.build_markdown_knowledge_base import build_catalog

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_BASE = ROOT / "docs" / "knowledge-base"
CATALOG_PATH = KNOWLEDGE_BASE / "catalog.json"
LINK_RE = re.compile(r"^- \[[^\]]+\]\(([^)]+)\)", re.MULTILINE)
COUNT_RE = re.compile(r"\*\*Documents:\*\*\s+(\d+)")


def git_blob_sha(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def tracked_markdown_paths() -> set[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return {
        path.decode("utf-8")
        for path in result.stdout.split(b"\0")
        if path
        and path.decode("utf-8").lower().endswith(".md")
        and not path.decode("utf-8").startswith("docs/knowledge-base/")
    }


class MarkdownKnowledgeBaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        cls.documents = cls.catalog["documents"]
        cls.categories = cls.catalog["categories"]

    def test_catalog_covers_every_tracked_source_markdown_exactly_once(self) -> None:
        paths = [item["path"] for item in self.documents]
        self.assertEqual(len(paths), len(set(paths)), "duplicate catalog source paths")
        self.assertEqual(set(paths), tracked_markdown_paths())
        self.assertEqual(self.catalog["total_markdown_documents"], len(paths))
        self.assertEqual(
            self.catalog["classification_method"],
            "repository_path_and_filename_rules_v1",
        )
        self.assertRegex(self.catalog["source_commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(self.catalog["source_tree_sha"], r"^[0-9a-f]{40}$")

    def test_source_provenance_is_current_and_evidence_defaults_fail_closed(
        self,
    ) -> None:
        for item in self.documents:
            with self.subTest(path=item["path"]):
                path = Path(item["path"])
                self.assertFalse(path.is_absolute())
                self.assertNotIn("..", path.parts)
                self.assertFalse(item["path"].startswith("docs/knowledge-base/"))
                source = ROOT / path
                self.assertTrue(
                    source.is_file(), f"missing source document: {item['path']}"
                )
                content = source.read_bytes()
                self.assertEqual(item["size_bytes"], len(content))
                self.assertEqual(item["source_blob_sha"], git_blob_sha(content))
                self.assertEqual(item["evidence_status"], "not_assessed")
                self.assertEqual(
                    item["classification_method"], self.catalog["classification_method"]
                )
                self.assertTrue(item["category"])
                self.assertIsInstance(item["tags"], list)

    def test_category_indexes_have_exact_counts_and_cover_each_document_once(
        self,
    ) -> None:
        category_keys = [item["key"] for item in self.categories]
        self.assertEqual(len(category_keys), len(set(category_keys)))
        by_category: dict[str, list[dict]] = defaultdict(list)
        for item in self.documents:
            by_category[item["category"]].append(item)

        linked_paths: list[str] = []
        for category in self.categories:
            with self.subTest(category=category["key"]):
                key = category["key"]
                index_path = ROOT / category["index_path"]
                self.assertTrue(
                    index_path.is_file(),
                    f"missing category index: {category['index_path']}",
                )
                content = index_path.read_text(encoding="utf-8")
                count_match = COUNT_RE.search(content)
                self.assertIsNotNone(
                    count_match, f"missing document count in {index_path}"
                )
                self.assertEqual(int(count_match.group(1)), category["count"])
                expected = {item["path"] for item in by_category[key]}
                self.assertEqual(len(expected), category["count"])

                actual: set[str] = set()
                for target in LINK_RE.findall(content):
                    parsed = urlsplit(target)
                    if parsed.scheme or parsed.netloc or not parsed.path:
                        continue
                    resolved = (index_path.parent / unquote(parsed.path)).resolve()
                    try:
                        relative = resolved.relative_to(ROOT).as_posix()
                    except ValueError:
                        self.fail(
                            f"category link escapes repository: {index_path} -> {target}"
                        )
                    if relative.lower().endswith(".md") and not relative.startswith(
                        "docs/knowledge-base/"
                    ):
                        actual.add(relative)
                        linked_paths.append(relative)
                self.assertEqual(
                    actual, expected, f"category links do not match catalog for {key}"
                )

        self.assertEqual(
            Counter(linked_paths),
            Counter({path: 1 for path in (item["path"] for item in self.documents)}),
        )

    def test_new_documents_default_to_unassessed_and_receive_complete_metadata(
        self,
    ) -> None:
        source_entries = {
            item["path"]: {
                "sha": item["source_blob_sha"],
                "size_bytes": item["size_bytes"],
            }
            for item in self.documents
        }
        source_entries["REPOSITORY_INVENTORY.md"] = {
            "sha": "a" * 40,
            "size_bytes": 123,
        }
        catalog = build_catalog(
            self.catalog,
            source_entries,
            source_commit="b" * 40,
            source_tree_sha="c" * 40,
            generated_at="2026-12-22T00:00:00+00:00",
        )
        added = next(
            item
            for item in catalog["documents"]
            if item["path"] == "REPOSITORY_INVENTORY.md"
        )
        self.assertEqual(added["evidence_status"], "not_assessed")
        self.assertEqual(added["category"], "other-review")
        self.assertEqual(added["documentation_lifecycle_intent"], "reference")
        self.assertEqual(added["source_blob_sha"], "a" * 40)

    def test_duplicate_groups_match_recorded_git_blob_hashes(self) -> None:
        by_path = {item["path"]: item["source_blob_sha"] for item in self.documents}
        for group in self.catalog["duplicate_blob_groups"]:
            self.assertGreaterEqual(len(group["paths"]), 2)
            for path in group["paths"]:
                self.assertIn(path, by_path)
                self.assertEqual(by_path[path], group["blob_sha"])

    def test_catalog_builder_adds_source_provenance_and_never_promotes_evidence(
        self,
    ) -> None:
        existing = {
            "categories": [dict(category) for category in self.categories],
            "documents": [],
            "duplicate_blob_groups": [],
        }
        source_entries = {
            "newly-discovered-review-note.md": {
                "sha": "a" * 40,
                "size_bytes": 123,
            }
        }
        catalog = build_catalog(
            existing,
            source_entries,
            "b" * 40,
            "c" * 40,
            "2026-12-26",
        )
        self.assertEqual(catalog["total_markdown_documents"], 1)
        document = catalog["documents"][0]
        self.assertEqual(document["path"], "newly-discovered-review-note.md")
        self.assertEqual(document["source_blob_sha"], "a" * 40)
        self.assertEqual(document["size_bytes"], 123)
        self.assertEqual(document["evidence_status"], "not_assessed")
        self.assertEqual(
            document["classification_method"], catalog["classification_method"]
        )


if __name__ == "__main__":
    unittest.main()
