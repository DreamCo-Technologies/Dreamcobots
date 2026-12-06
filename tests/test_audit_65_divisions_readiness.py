"""Unit tests for the fail-closed division readiness scanner."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_65_divisions_readiness.py"
SPEC = importlib.util.spec_from_file_location("division_readiness_audit", SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(AUDIT)

class ReadinessAuditTests(unittest.TestCase):
    def test_frontmatter_requires_exact_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "division.md"
            path.write_text("---\ndivision_id: 07\nlane_number: 07\nowner_repo: DreamCo-Technologies/Dreamcobots\ninput_schema: schema.json\n---\n", encoding="utf-8")
            self.assertEqual(AUDIT.parse_frontmatter(path)["lane_number"], "07")

    def test_markdown_without_frontmatter_is_unmapped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.md"
            path.write_text("# Legacy spec\n", encoding="utf-8")
            self.assertIsNone(AUDIT.parse_frontmatter(path))

    def test_python_pass_and_not_implemented_are_blockers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "division.py"
            path.write_text("class Example(RevolutionaryDivisionBase):\n    def run(self):\n        pass\n    def other(self):\n        raise NotImplementedError\n", encoding="utf-8")
            previous_root = AUDIT.ROOT
            try:
                AUDIT.ROOT = root
                issues = []
                AUDIT.python_module_issues(path, issues, 7)
            finally:
                AUDIT.ROOT = previous_root
            codes = {issue["code"] for issue in issues}
            self.assertIn("PASS_STUB", codes)
            self.assertIn("NOT_IMPLEMENTED", codes)

    def test_module_without_required_base_class_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "division.py"
            path.write_text("class Example:\n    def run(self):\n        return 1\n", encoding="utf-8")
            previous_root = AUDIT.ROOT
            try:
                AUDIT.ROOT = root
                issues = []
                AUDIT.python_module_issues(path, issues, 7)
            finally:
                AUDIT.ROOT = previous_root
            self.assertIn("BASE_CLASS_NOT_FOUND", {issue["code"] for issue in issues})

if __name__ == "__main__":
    unittest.main()
