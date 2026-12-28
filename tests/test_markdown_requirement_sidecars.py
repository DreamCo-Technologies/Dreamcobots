from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from buddy.knowledge.markdown_requirements import RequirementIndex
from tools.build_markdown_requirement_sidecars import (
    AUDIT,
    CHECKS,
    POLICY,
    build,
    canonical,
    digest,
    document_id,
    materialize,
)


def git(root, *args):
    return (
        subprocess.check_output(
            ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL
        )
        .decode()
        .strip()
    )


class RequirementSidecarTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "Synthetic Test")
        git(self.root, "config", "user.email", "fixture@example.invalid")
        for path in ("docs", "tools", "tests", "config/buddy"):
            (self.root / path).mkdir(parents=True)
        self.source = self.root / "docs/implementation.md"
        self.source.write_text(
            "# Contract\nMust implement \x60tools/thing.py\x60 and test \x60tests/test_thing.py\x60.\n"
            "> Must not count quoted examples.\n~~~python\n# Must not count fenced examples\n~~~\n"
            "- [ ] Verify offline runtime.\n",
            encoding="utf-8",
        )
        (self.root / "tools/thing.py").write_text("pass\n")
        (self.root / "tests/test_thing.py").write_text("pass\n")
        (self.root / "docs/private-chat.md").write_text(
            "Must retain private context.\n"
        )
        (self.root / "docs/credential-example.md").write_text(
            "Must rotate credential.\n"
        )
        # A non-secret synthetic pattern assembled at runtime, not a checked-in credential.
        (self.root / "docs/public-looking.md").write_text(
            "Must withhold " + "ghp_" + "z" * 40 + "\n"
        )
        (self.root / "docs/unsupported.md").symlink_to("implementation.md")
        (self.root / "docs/invalid.md").write_bytes(b"\xff\xfe")
        (self.root / "docs/another.mdx").write_text(
            "# MDX\nShall provide a typed contract.\n"
        )
        (self.root / POLICY).write_text(
            json.dumps(
                {
                    "path_roots": {
                        "implementation": ["tools/"],
                        "tests": ["tests/"],
                        "workflows": [".github/workflows/"],
                        "configuration": ["config/"],
                        "documentation": ["docs/"],
                    }
                }
            )
        )
        oid = git(self.root, "hash-object", "docs/implementation.md")
        (self.root / AUDIT).write_text(
            json.dumps(
                {
                    "schema": "dreamco.markdown_requirements_audit.v1",
                    "items": [
                        {
                            "path": "docs/implementation.md",
                            "blob_sha": oid,
                            "audit_state": "in_progress",
                            "checklist": {
                                key: "complete" if key == "read_studied" else "pending"
                                for key in CHECKS
                            },
                            "evidence": [
                                {
                                    "type": "source",
                                    "blob_sha": oid,
                                    "source": "not copied",
                                }
                            ],
                            "notes": "not copied",
                        }
                    ],
                }
            )
        )
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "synthetic sources")
        self.commit = git(self.root, "rev-parse", "HEAD")
        self.local, self.public = build(self.root, self.commit)

    def doc(self, path, public=False):
        return (self.public if public else self.local)[
            f"documents/{document_id(path)}.json"
        ]

    def test_every_tracked_markdown_has_its_own_json(self):
        self.assertEqual(self.local["index.json"]["tracked_markdown_count"], 7)
        self.assertEqual(self.local["index.json"]["projected_document_count"], 7)
        self.assertEqual(len(self.local), 8)
        self.assertEqual(
            self.doc("docs/unsupported.md")["scan_state"], "blocked_nonregular_blob"
        )
        self.assertEqual(self.doc("docs/invalid.md")["scan_state"], "blocked_non_utf8")
        self.assertEqual(self.doc("docs/another.mdx")["requirement_count"], 1)
        self.assertEqual(self.local["index.json"]["blocked_scan_count"], 2)

    def test_candidate_references_and_review_not_runtime_evidence(self):
        doc = self.doc("docs/implementation.md")
        self.assertEqual(doc["requirement_count"], 2)
        self.assertEqual([row["line"] for row in doc["requirements"]], [2, 7])
        kinds = {row["kind"] for row in doc["requirements"][0]["tracked_references"]}
        self.assertEqual(kinds, {"implementation", "tests"})
        self.assertEqual(doc["source_review"]["exact_source_evidence_count"], 1)
        self.assertEqual(doc["source_review"]["audit_state"], "in_progress")
        self.assertFalse(doc["execution_verified"])
        self.assertTrue(
            all(not row["execution_verified"] for row in doc["requirements"])
        )
        self.assertNotIn(b"Must implement", canonical(doc))
        self.assertNotIn(b"not copied", canonical(doc))

    def test_public_projection_withholds_sensitive_and_nonregular_sources(self):
        self.assertEqual(self.public["index.json"]["projected_document_count"], 2)
        self.assertEqual(self.public["index.json"]["withheld_document_count"], 5)
        self.assertNotIn(
            f"documents/{document_id('docs/private-chat.md')}.json", self.public
        )
        self.assertNotIn(
            f"documents/{document_id('docs/public-looking.md')}.json", self.public
        )
        for payload in self.public.values():
            serialized = canonical(payload)
            self.assertNotIn(b"ghp_", serialized)
            self.assertNotIn(b"private-chat", serialized)
            self.assertNotIn(b"Must implement", serialized)
            self.assertNotIn(b"line_sha256", serialized)

    def test_requirement_ids_survive_unrelated_line_insert_and_stale_review(self):
        before = self.doc("docs/implementation.md")
        self.source.write_text("# New introductory heading\n" + self.source.read_text())
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "change source")
        after, _ = build(self.root)
        after_doc = after[f"documents/{document_id('docs/implementation.md')}.json"]
        self.assertEqual(
            [r["requirement_id"] for r in before["requirements"]],
            [r["requirement_id"] for r in after_doc["requirements"]],
        )
        self.assertEqual(after_doc["source_review"]["audit_state"], "stale_or_missing")
        self.assertEqual(after_doc["source_review"]["exact_source_evidence_count"], 0)

    def test_exact_source_retrieval_and_hash_tamper(self):
        out = Path(self.temp.name) / "local"
        self.assertTrue(materialize(out, self.local, check=False))
        index = RequirementIndex(out, self.root)
        row = index.search("implementation.md")[0]
        doc = index.document(row["document_id"])
        self.source.write_text("modified uncommitted working tree")
        result = index.requirement(
            doc["document_id"],
            doc["requirements"][0]["requirement_id"],
            include_source_data=True,
        )
        self.assertEqual(
            result["source_data_status"], "exact_source_line_untrusted_data"
        )
        self.assertIn("Must implement", result["source_data"])
        self.assertFalse(result["execution_authorized"])
        private = self.doc("docs/private-chat.md")
        withheld = index.requirement(
            private["document_id"],
            private["requirements"][0]["requirement_id"],
            include_source_data=True,
        )
        self.assertIsNone(withheld["source_data"])
        self.assertEqual(
            withheld["source_data_status"], "withheld_for_local_owner_review"
        )
        (out / row["sidecar"]).write_text("{}")
        with self.assertRaises(ValueError):
            index.document(row["document_id"])
        self.assertFalse(materialize(out, self.local, check=True))

    def test_deterministic_outputs_and_unsafe_extra_file(self):
        out = Path(self.temp.name) / "public"
        self.assertFalse(materialize(out, self.public, check=True))
        materialize(out, self.public, check=False)
        self.assertTrue(materialize(out, self.public, check=True))
        same, public_same = build(self.root, self.commit)
        self.assertEqual(self.local, same)
        self.assertEqual(self.public, public_same)
        for item in self.public["index.json"]["documents"]:
            self.assertEqual(
                digest((out / item["sidecar"]).read_bytes()), item["sidecar_sha256"]
            )
        (out / "unknown.txt").write_text("preserve me")
        with self.assertRaises(ValueError):
            materialize(out, self.public, check=False)
        self.assertTrue((out / "unknown.txt").exists())

    def test_index_rejects_traversal(self):
        out = Path(self.temp.name) / "local"
        materialize(out, self.local, check=False)
        manifest = json.loads((out / "index.json").read_text())
        manifest["documents"][0]["sidecar"] = "../../secret"
        (out / "index.json").write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            RequirementIndex(out, self.root)

    def test_existing_pages_build_and_review_refresh_remain_scoped(self):
        root = Path(__file__).resolve().parents[1]
        deploy = (root / ".github/workflows/deploy-buddy-pages.yml").read_text()
        docs = (root / ".github/workflows/documentation-catalog.yml").read_text()
        self.assertLess(
            deploy.index("--public-only --write"),
            deploy.index("tools/build_buddy_public_site.py --check"),
        )
        self.assertIn(
            "--public-only --public-output public_site/data/markdown-requirement-sidecars --check",
            deploy,
        )
        self.assertIn(
            "if: github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'",
            deploy,
        )
        self.assertIn(
            "github.event.pull_request.head.repo.full_name == github.repository", docs
        )
        self.assertIn(
            "test \"$BRANCH_NAME\" = 'fix/markdown-audit-refresh-history-preservation-20261222'",
            docs,
        )
        self.assertIn(
            "git diff --exit-code -- config/markdown-requirements-audit.json website/data/markdown-requirements-audit.json",
            docs,
        )


if __name__ == "__main__":
    unittest.main()
