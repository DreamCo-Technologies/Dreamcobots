"""The shared training rights check: only current, complete owner approvals count."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools/starter_model"))

import rights

KEY = "test-approval"


def make_root(status="APPROVED_PROPRIETARY", **extra):
    root = Path(tempfile.mkdtemp())
    (root / "docs").mkdir()
    (root / "docs/a.md").write_text("hello", encoding="utf-8")
    (root / "private").mkdir()
    (root / "private/b.md").write_text("secret notes", encoding="utf-8")
    entry = {
        "status": status,
        "approved_by": "owner",
        "approved_at": "2027-01-01",
        "scope": "docs only",
        "paths": ["docs/*.md"],
    }
    entry.update(extra)
    registry = root / "data/training/source_registry.json"
    registry.parent.mkdir(parents=True)
    registry.write_text(json.dumps({"sources": {KEY: entry}}), encoding="utf-8")
    return root, registry


class RightsTests(unittest.TestCase):
    def test_a_complete_approval_covers_its_files(self):
        root, registry = make_root()
        entry = rights.approval(KEY, registry)
        self.assertEqual(rights.approved_files(entry, root), {"docs/a.md"})
        rights.require_in_scope(["docs/a.md"], KEY, root)

    def test_files_outside_the_approval_are_refused(self):
        root, _ = make_root()
        with self.assertRaises(rights.RightsError):
            rights.require_in_scope(["docs/a.md", "private/b.md"], KEY, root)

    def test_pending_revoked_or_incomplete_approvals_are_refused(self):
        cases = {
            "pending": make_root(status="PENDING_OWNER_APPROVAL"),
            "revoked": make_root(revoked_at="2027-01-02"),
            "no owner": make_root(approved_by=""),
            "no paths": make_root(paths=[]),
        }
        for label, (_, registry) in cases.items():
            with self.subTest(label), self.assertRaises(rights.RightsError):
                rights.approval(KEY, registry)

    def test_missing_entry_or_unreadable_registry_is_refused(self):
        _, registry = make_root()
        with self.assertRaises(rights.RightsError):
            rights.approval("someone-else", registry)
        registry.write_text("{not json", encoding="utf-8")
        with self.assertRaises(rights.RightsError):
            rights.approval(KEY, registry)

    def test_escaping_paths_in_an_approval_are_refused(self):
        root, registry = make_root(paths=["../outside/*.md"])
        entry = json.loads(registry.read_text())["sources"][KEY]
        with self.assertRaises(rights.RightsError):
            rights.approved_files(entry, root)

    def test_a_manifest_must_list_its_sources(self):
        root, _ = make_root()
        manifest = {
            "corpora": [{"license_evidence_ref": f"registry#{KEY}"}],
            "holdout": [],
        }
        with self.assertRaises(rights.RightsError):
            rights.require_training_manifest(manifest, root)
        manifest["source_files"] = {"train": ["private/b.md"], "holdout": []}
        with self.assertRaises(rights.RightsError):
            rights.require_training_manifest(manifest, root)

    def test_a_manifest_relying_on_two_approvals_is_refused(self):
        root, _ = make_root()
        manifest = {
            "corpora": [{"license_evidence_ref": f"r#{KEY}"}],
            "holdout": [{"license_evidence_ref": "r#other"}],
            "source_files": {"train": ["docs/a.md"]},
        }
        with self.assertRaises(rights.RightsError):
            rights.require_training_manifest(manifest, root)


if __name__ == "__main__":
    unittest.main()
