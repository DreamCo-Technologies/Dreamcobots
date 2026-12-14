from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from buddy.agent.agentic_workbench import (
    AgenticWorkbench,
    GuardedTerminal,
    RepoIntelligence,
    SurgicalEditor,
    WorkbenchError,
    normalized_repo_path,
)


class WorkbenchTests(unittest.TestCase):
    def test_symbol_map_finds_classes_functions_imports_and_callers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.py").write_text(
                "import json\nclass Worker:\n    def run(self, value):\n        return helper(value)\ndef helper(x):\n    return x\n",
                encoding="utf-8",
            )
            result = RepoIntelligence(root).build_symbol_map()
            self.assertEqual(result["files"]["sample.py"]["imports"], ["json"])
            names = [item["name"] for item in result["files"]["sample.py"]["symbols"]]
            self.assertEqual(names, ["Worker", "run", "helper"])
            self.assertEqual(result["callers_by_name"]["helper"][0]["path"], "sample.py")

    def test_path_traversal_and_backslash_are_rejected(self):
        for value in ("../outside", "/etc/passwd", "buddy\\\\escape.py", "buddy/../secret"):
            with self.subTest(value=value), self.assertRaises(WorkbenchError):
                normalized_repo_path(value)

    def test_editor_rejects_protected_and_out_of_scope_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts/verify_build_state.py").write_text("pass\n", encoding="utf-8")
            (root / "server").mkdir()
            (root / "server/app.py").write_text("value = 1\n", encoding="utf-8")
            editor = SurgicalEditor(root)
            with self.assertRaises(WorkbenchError):
                editor.apply_multi_file([{"path": "scripts/verify_build_state.py", "search": "pass", "replace": "pass"}])
            with self.assertRaises(WorkbenchError):
                editor.apply_multi_file([{"path": "server/app.py", "search": "1", "replace": "2"}])

    def test_editor_requires_unique_search_and_preserves_original_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "buddy/example.py"
            target.parent.mkdir()
            target.write_text("value = 1\nvalue = 1\n", encoding="utf-8")
            editor = SurgicalEditor(root)
            with self.assertRaises(WorkbenchError):
                editor.apply_multi_file([{"path": "buddy/example.py", "search": "value = 1", "replace": "value = 2"}])
            self.assertEqual(target.read_text(encoding="utf-8"), "value = 1\nvalue = 1\n")

    def test_editor_applies_atomic_valid_python_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "buddy/example.py"
            target.parent.mkdir()
            target.write_text("value = 1\n", encoding="utf-8")
            changed = SurgicalEditor(root).apply_multi_file([
                {"path": "buddy/example.py", "search": "value = 1", "replace": "value = 2"}
            ])
            self.assertEqual(changed, ["buddy/example.py"])
            self.assertEqual(target.read_text(encoding="utf-8"), "value = 2\n")

    def test_terminal_requires_argv_and_allowlisted_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            terminal = GuardedTerminal(Path(tmp))
            with self.assertRaises(WorkbenchError):
                terminal.run(["python", "-c", "print('unsafe')"])
            with self.assertRaises(WorkbenchError):
                terminal.run("rm -rf .")  # type: ignore[arg-type]

    def test_workbench_mission_does_not_claim_model_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = AgenticWorkbench(Path(tmp)).run_mission("inspect the project")
            self.assertEqual(result["status"], "PLANNED_NOT_EXECUTED")
            self.assertIn("No reasoning adapter is configured", result["reason"])


if __name__ == "__main__":
    unittest.main()
