import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.implementation_quality_gate import (
    QualityGateError,
    changed_files,
    is_generated,
    load_allowlist,
    run,
    scan_file,
)


class QualityGateTests(unittest.TestCase):
    def test_finds_explicit_placeholder_and_not_implemented(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "buddy" / "fake.py"
            source.parent.mkdir()
            source.write_text(
                "def build():\n    raise NotImplementedError('TODO: implement')\n",
                encoding="utf-8",
            )
            findings = scan_file(root, "buddy/fake.py", [])
            self.assertTrue(
                any(x["code"] == "explicit_not_implemented" for x in findings)
            )
            self.assertTrue(any(x["code"] == "implementation_todo" for x in findings))

    def test_python_string_templates_are_not_executable_placeholders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "generator.py"
            source.write_text(
                "SCAFFOLD = 'raise NotImplementedError(\"owner implementation required\")'\n",
                encoding="utf-8",
            )
            findings = scan_file(root, "generator.py", [])
            self.assertFalse(
                any(item["code"] == "explicit_not_implemented" for item in findings)
            )

    def test_python_unimplemented_raise_is_detected_structurally(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "service.py"
            source.write_text(
                "def execute():\n    raise NotImplementedError()\n",
                encoding="utf-8",
            )
            findings = scan_file(root, "service.py", [])
            self.assertTrue(
                any(item["code"] == "explicit_not_implemented" for item in findings)
            )

    def test_test_fixtures_are_informational_not_blocking(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "tests" / "test_fixture.py"
            source.parent.mkdir()
            source.write_text(
                "def placeholder():\n    raise NotImplementedError()\n",
                encoding="utf-8",
            )
            findings = scan_file(root, "tests/test_fixture.py", [])
            self.assertTrue(findings)
            self.assertTrue(all(x["severity"] == "info" for x in findings))

    def test_allowlist_requires_a_reason_and_suppresses_exact_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config/implementation-quality-allowlist.json").write_text(
                json.dumps(
                    {
                        "schema": "dreamco.implementation_quality_allowlist.v1",
                        "entries": [
                            {
                                "pattern": "buddy/legacy.py",
                                "reason": "Reviewed abstract adapter awaiting provider.",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            source = root / "buddy/legacy.py"
            source.parent.mkdir()
            source.write_text(
                "def adapter():\n    raise NotImplementedError()\n", encoding="utf-8"
            )
            self.assertEqual(
                scan_file(
                    root,
                    "buddy/legacy.py",
                    json.loads(
                        (
                            root / "config/implementation-quality-allowlist.json"
                        ).read_text()
                    )["entries"],
                ),
                [],
            )

    def test_line_scoped_allowlist_only_suppresses_the_reviewed_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "tools" / "fleet_runtime_audit.py"
            source.parent.mkdir()
            source.write_text(
                "PLACEHOLDER = 'audit classification'\nPLACEHOLDER = 'unfinished implementation'\n",
                encoding="utf-8",
            )
            entries = [
                {
                    "pattern": "tools/fleet_runtime_audit.py",
                    "line": "1",
                    "reason": "The first marker is an intentional audit classification value.",
                }
            ]
            findings = scan_file(root, "tools/fleet_runtime_audit.py", entries)
            self.assertEqual(
                [(item["line"], item["code"]) for item in findings],
                [(2, "explicit_placeholder_marker")],
            )

    def test_exact_selector_rejects_any_changed_source_or_other_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "tools" / "fleet_runtime_audit.py"
            source.parent.mkdir()
            line = '    return sum(f.startswith("placeholder") for f in flags)'
            source.write_text("def count(flags):\n" + line + "\n", encoding="utf-8")
            entries = [
                {
                    "pattern": "tools/fleet_runtime_audit.py",
                    "line": "2",
                    "code": "explicit_placeholder_marker",
                    "source_line": line,
                    "reason": "Exact metric classifier.",
                }
            ]
            self.assertEqual(
                scan_file(root, "tools/fleet_runtime_audit.py", entries), []
            )
            source.write_text(
                "def count(flags):\n" + line + " # TODO: implement\n", encoding="utf-8"
            )
            findings = scan_file(root, "tools/fleet_runtime_audit.py", entries)
            self.assertEqual(
                {item["code"] for item in findings},
                {"explicit_placeholder_marker", "implementation_todo"},
            )
            entries[0]["source_line"] = line + " # TODO: implement"
            findings = scan_file(root, "tools/fleet_runtime_audit.py", entries)
            self.assertEqual(
                {item["code"] for item in findings}, {"implementation_todo"}
            )
            entries[0]["source_line"] = line
            source.write_text("def count(flags):\n\n" + line + "\n", encoding="utf-8")
            self.assertTrue(scan_file(root, "tools/fleet_runtime_audit.py", entries))
            source.write_text("def count(flags):\n" + line + "\n", encoding="utf-8")
            entries[0]["code"] = "not_the_finding"
            self.assertTrue(scan_file(root, "tools/fleet_runtime_audit.py", entries))

    def test_exact_pages_mount_exceptions_cannot_hide_actual_stubs(self):
        repository = Path(__file__).resolve().parents[1]
        policy = load_allowlist(repository)
        paths = {
            "tools/stage_public_pages.py": [46],
            "website/nav.js": [217, 218],
        }
        for relative, reviewed_lines in paths.items():
            with self.subTest(path=relative), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                original = (repository / relative).read_text(encoding="utf-8")
                raw = scan_file(repository, relative, [])
                self.assertEqual(
                    [
                        row["line"]
                        for row in raw
                        if row["code"] == "explicit_placeholder_marker"
                    ],
                    reviewed_lines,
                )
                self.assertFalse(
                    any(
                        row["severity"] == "high"
                        for row in scan_file(repository, relative, policy)
                    )
                )
                source = root / relative
                source.parent.mkdir(parents=True)
                # Add a real unfinished implementation elsewhere in the same file.
                extra = (
                    "\ndef unfinished():\n    raise NotImplementedError('TODO: implement')\n"
                    if relative.endswith(".py")
                    else "\nconst STUB_IMPLEMENTATION = true;\n"
                )
                source.write_text(original + extra, encoding="utf-8")
                self.assertTrue(
                    any(
                        row["severity"] == "high"
                        for row in scan_file(root, relative, policy)
                    )
                )
                # Even a changed expression on the exact line loses its exemption.
                lines = original.splitlines()
                index = reviewed_lines[0] - 1
                lines[index] += " STUB_IMPLEMENTATION"
                source.write_text("\n".join(lines) + "\n", encoding="utf-8")
                self.assertTrue(
                    any(
                        row["line"] == reviewed_lines[0]
                        and row["code"] == "explicit_placeholder_marker"
                        for row in scan_file(root, relative, policy)
                    )
                )

    def test_exact_selector_policy_requires_all_literal_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            policy = root / "config/implementation-quality-allowlist.json"
            entry = {
                "pattern": "tools/fleet_runtime_audit.py",
                "line": "366",
                "code": "explicit_placeholder_marker",
                "source_line": '    value = "placeholder"',
                "reason": "Reviewed metric.",
            }

            def write_policy(row):
                policy.write_text(
                    json.dumps(
                        {
                            "schema": "dreamco.implementation_quality_allowlist.v1",
                            "entries": [row],
                        }
                    ),
                    encoding="utf-8",
                )

            write_policy(entry)
            self.assertEqual(load_allowlist(root), [entry])
            for key in ("source_line", "code", "line"):
                with self.subTest(key=key):
                    write_policy({k: v for k, v in entry.items() if k != key})
                    with self.assertRaises(QualityGateError):
                        load_allowlist(root)
            write_policy({**entry, "pattern": "tools/*.py"})
            with self.assertRaises(QualityGateError):
                load_allowlist(root)

    def test_changed_file_selection_uses_git_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@example.invalid"],
                cwd=root,
                check=True,
            )
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.py"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
            subprocess.run(["git", "branch", "-M", "main"], cwd=root, check=True)
            subprocess.run(["git", "switch", "-c", "feature"], cwd=root, check=True)
            (root / "a.py").write_text("PLACEHOLDER = True\n", encoding="utf-8")
            subprocess.run(["git", "commit", "-qam", "candidate"], cwd=root, check=True)
            outer_root = Path(__file__).resolve().parents[1]
            with patch.dict(
                "os.environ",
                {
                    "GIT_DIR": str(outer_root / ".git"),
                    "GIT_WORK_TREE": str(outer_root),
                },
            ):
                result = changed_files(root, "main")
            self.assertEqual(result, {"a.py"})

    def test_generated_status_artifacts_are_not_treated_as_source_code(self):
        self.assertTrue(is_generated("website/data/buddy-success-program.js"))
        self.assertTrue(is_generated("config/generated/status.js"))
        self.assertFalse(is_generated("buddy/builder/real_implementation.py"))

    def test_empty_python_package_marker_is_informational(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg/__init__.py").write_text("", encoding="utf-8")
            findings = scan_file(root, "pkg/__init__.py", [])
            self.assertEqual(findings[0]["severity"], "info")

    def test_abstractmethod_pass_is_not_a_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "buddy" / "adapter.py"
            source.parent.mkdir()
            source.write_text(
                "import abc\nclass Adapter:\n    @abc.abstractmethod\n    def execute(self):\n        pass\n",
                encoding="utf-8",
            )
            findings = scan_file(root, "buddy/adapter.py", [])
            self.assertFalse(
                any(item["code"] == "pass_only_function" for item in findings)
            )

    def test_high_findings_fail_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src" / "app.py"
            source.parent.mkdir()
            source.write_text("raise NotImplementedError()\n", encoding="utf-8")
            (root / "config").mkdir()
            (root / "config/implementation-quality-allowlist.json").write_text(
                json.dumps(
                    {
                        "schema": "dreamco.implementation_quality_allowlist.v1",
                        "entries": [],
                    }
                ),
                encoding="utf-8",
            )
            result = run(root, ["src/app.py"], "test", True)
            self.assertFalse(result["gate_passed"])
            self.assertEqual(result["finding_counts"]["high"], 1)


if __name__ == "__main__":
    unittest.main()
