"""The hand-off package compares files to the base commit and invents nothing."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import build_grok_package


def git(root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


class GrokPackageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "repo"
        (self.root / "config/generated").mkdir(parents=True)

        def row(name, status):
            return {
                "id": name,
                "source_refs": ["kept.py#L1"],
                "source_status": status,
                "primary_owner": "DreamData",
            }

        (self.root / "config/generated/superbot-crosswalk.json").write_text(
            json.dumps(
                {
                    "summary": {"proposal_slots": 1},
                    "proposals": [row("p1", "missing")],
                    "bots": [row("b1", "recovered")],
                    "legacy": [],
                }
            )
        )
        (self.root / "kept.py").write_text(
            "def later():\n    raise NotImplementedError\n"
        )
        (self.root / "edited.json").write_text("{}")
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "base")
        (self.root / "edited.json").write_text("{broken")
        (self.root / "new.py").write_text("def broken(:\n")
        self.out = Path(folder.name) / "out"

    def package(self, evidence=None):
        with mock.patch.object(build_grok_package, "ROOT", self.root):
            summary = build_grok_package.build(self.out, evidence)
        files = json.loads((self.out / "FILE_INVENTORY.json").read_text())
        packet = json.loads((self.out / "DreamData.json").read_text())
        return summary, {f["path"]: f for f in files}, {p["id"]: p for p in packet}

    def test_files_are_compared_and_broken_syntax_is_reported(self):
        summary, files, _ = self.package()
        self.assertEqual(files["kept.py"]["comparison"], "pre_existing")
        self.assertEqual(files["edited.json"]["comparison"], "modified")
        self.assertEqual(files["new.py"]["comparison"], "added")
        self.assertEqual(summary["syntax_errors"], ["edited.json", "new.py"])
        self.assertEqual(
            files["kept.py"]["findings"],
            [{"line": 2, "kind": "explicit_unimplemented_path"}],
        )
        self.assertEqual(files["kept.py"]["owners"], ["DreamData"])

    def test_missing_sources_are_recovered_first_and_evidence_is_attached(self):
        evidence = self.out.parent / "evidence.json"
        evidence.write_text(
            json.dumps({"results": [{"bot": "b1", "status": "blocked"}]})
        )
        summary, _, packet = self.package(evidence)
        self.assertEqual(summary["division_packets"], {"DreamData": 2})
        self.assertIn("do not invent", packet["p1"]["next_steps"][0])
        self.assertIsNone(packet["p1"]["local_shared_engine_evidence"])
        self.assertEqual(
            packet["b1"]["local_shared_engine_evidence"]["status"], "blocked"
        )


if __name__ == "__main__":
    unittest.main()
