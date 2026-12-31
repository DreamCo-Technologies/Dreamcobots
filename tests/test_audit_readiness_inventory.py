"""Tests for the read-only dependency and workflow inventory (readiness plan tasks 1.8 and 1.9)."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import audit_readiness_inventory as audit


def specs(text):
    return [audit.SPEC_RE.match(s).groups() for s in text.split(",")] if text else []


class CompatibilityTests(unittest.TestCase):
    def test_table(self):
        cases = [
            (">=50.0.0,<51", "==51.0.1", False),
            (">=4.50,<5", "==5.25.0", False),
            ("==2.13.0", "==2.13.0+cpu", True),
            (">=0.115,<1.0", "==0.115", True),
            (">1", "==1.0", False),
            ("<2", ">=2", False),
            ("~=1.4.5", "==1.4.9", True),
            ("~=1.4.5", "==1.5.0", False),
            ("==2.*", "==2.9", True),
            ("==2.*", "==3.0", False),
            ("!=1.5", "==1.5", False),
            ("", "==9", True),
        ]
        for a, b, expected in cases:
            with self.subTest(a=a, b=b):
                self.assertEqual(audit.compatible(specs(a), specs(b)), expected)
                self.assertEqual(audit.compatible(specs(b), specs(a)), expected)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "requirements").mkdir()
        (self.root / ".github" / "workflows").mkdir(parents=True)
        self.write(
            "requirements-a.txt",
            "# comment\nFoo_Bar>=1,<2  # note\nuvicorn[standard]>=0.3\npandas\nuvicorn>=0.3\n",
        )
        self.write(
            "requirements-b.txt",
            "-r requirements-a.txt\n--extra-index-url https://example.invalid\nmlx>=1,<2; sys_platform == 'darwin'\n",
        )
        self.write(
            "requirements/c.txt",
            "foo-bar==3.0\nmlx==0.1; sys_platform == 'win32'\nnot a requirement!!\n",
        )
        self.write(
            ".github/workflows/one.yml",
            "on:\n  pull_request:\n  schedule:\n    - cron: '0 1 * * *'\npermissions:\n  contents: write\n"
            "jobs:\n  t:\n    steps:\n      - run: pip install -r requirements-b.txt -r requirements/c.txt\n"
            "      - run: pip install -r gone/requirements.txt\n"
            "      - run: if [ -f opt.txt ]; then pip install -r opt.txt; fi\n",
        )
        self.write(
            ".github/workflows/two.yaml",
            "on:\n  pull_request:\n    paths: ['a/**']\n  workflow_run:\n    workflows: [One]\n  schedule:\n    - cron: '0 1 * * *'\n"
            "concurrency: x\njobs: {}\n",
        )
        self.write(".github/workflows/bad.yml", "on: [unclosed\n")

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding="utf-8")

    def test_dependencies(self):
        d = audit.audit_dependencies(self.root)
        rows = {r["path"]: r for r in d["manifests"]}
        self.assertEqual(
            d["totals"],
            {"count": 7, "exact": 2, "bounded": 2, "minimum-only": 2, "unpinned": 1},
        )
        self.assertEqual(rows["requirements-a.txt"]["repeated"], ["uvicorn"])
        self.assertEqual(rows["requirements-b.txt"]["includes"], ["requirements-a.txt"])
        self.assertEqual(rows["requirements-b.txt"]["workflows"], 1)
        self.assertEqual(
            rows["requirements/c.txt"]["unparsed"], ["not a requirement!!"]
        )
        self.assertEqual(
            [(c["name"], c["installed_together_by"]) for c in d["conflicts"]],
            [("foo-bar", ["one.yml"])],
        )
        self.assertEqual(d["missing_manifests"], {"gone/requirements.txt": ["one.yml"]})

    def test_workflows(self):
        w = audit.audit_workflows(self.root)
        self.assertEqual(w["total"], 3)
        self.assertEqual(w["triggers"]["pull_request"], 2)
        self.assertEqual(w["unreadable"], ["bad.yml"])
        self.assertEqual(w["without_concurrency"], ["one.yml"])
        self.assertEqual(w["pull_request_without_path_filter"], ["one.yml"])
        self.assertEqual(w["top_level_write_permissions"], ["one.yml"])
        self.assertEqual(w["shared_schedules"], {"0 1 * * *": ["one.yml", "two.yaml"]})
        self.assertEqual(w["most_watched_upstream"], [["One", 1]])

    def test_cli_is_read_only(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(audit.main(["--root", str(self.root), "--json"]), 0)
        self.assertIn("dependencies", json.loads(buf.getvalue()))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            audit.main(["--root", str(self.root)])
        self.assertIn("| foo-bar |", buf.getvalue())
        self.assertEqual(
            before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        )

    def test_repository_manifests_parse(self):
        d = audit.audit_dependencies()
        self.assertTrue(d["manifests"])
        self.assertEqual([r["path"] for r in d["manifests"] if r["unparsed"]], [])


if __name__ == "__main__":
    unittest.main()
