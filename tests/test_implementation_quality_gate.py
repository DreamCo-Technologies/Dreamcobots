import json
import tempfile
import unittest
from pathlib import Path
import subprocess

from tools.implementation_quality_gate import run, scan_file, changed_files, QualityGateError

class QualityGateTests(unittest.TestCase):
    def test_finds_explicit_placeholder_and_not_implemented(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "buddy" / "fake.py"
            source.parent.mkdir()
            source.write_text("def build():\\n    raise NotImplementedError('TODO: implement')\\n", encoding="utf-8")
            findings = scan_file(root, "buddy/fake.py", [])
            self.assertTrue(any(x["code"] == "explicit_not_implemented" for x in findings))
            self.assertTrue(any(x["code"] == "implementation_todo" for x in findings))

    def test_test_fixtures_are_informational_not_blocking(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "tests" / "test_fixture.py"
            source.parent.mkdir()
            source.write_text("def placeholder():\\n    raise NotImplementedError()\\n", encoding="utf-8")
            findings = scan_file(root, "tests/test_fixture.py", [])
            self.assertTrue(findings)
            self.assertTrue(all(x["severity"] == "info" for x in findings))

    def test_allowlist_requires_a_reason_and_suppresses_exact_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config/implementation-quality-allowlist.json").write_text(json.dumps({
                "schema": "dreamco.implementation_quality_allowlist.v1",
                "entries": [{"pattern": "buddy/legacy.py", "reason": "Reviewed abstract adapter awaiting provider."}]
            }), encoding="utf-8")
            source = root / "buddy/legacy.py"
            source.parent.mkdir()
            source.write_text("def adapter():\\n    raise NotImplementedError()\\n", encoding="utf-8")
            self.assertEqual(scan_file(root, "buddy/legacy.py", json.loads((root / "config/implementation-quality-allowlist.json").read_text())["entries"]), [])

    def test_changed_file_selection_uses_git_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / "a.py").write_text("VALUE = 1\\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.py"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
            subprocess.run(["git", "branch", "-M", "main"], cwd=root, check=True)
            (root / "a.py").write_text("PLACEHOLDER = True\\n", encoding="utf-8")
            subprocess.run(["git", "commit", "-qam", "candidate"], cwd=root, check=True)
            result = changed_files(root, "main")
            self.assertEqual(result, {"a.py"})

    def test_high_findings_fail_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src" / "app.py"
            source.parent.mkdir()
            source.write_text("raise NotImplementedError()\\n", encoding="utf-8")
            (root / "config").mkdir()
            (root / "config/implementation-quality-allowlist.json").write_text(json.dumps({
                "schema": "dreamco.implementation_quality_allowlist.v1", "entries": []
            }), encoding="utf-8")
            result = run(root, ["src/app.py"], "test", True)
            self.assertFalse(result["gate_passed"])
            self.assertEqual(result["finding_counts"]["high"], 1)

if __name__ == "__main__":
    unittest.main()
