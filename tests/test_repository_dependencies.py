import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import check_repository_dependencies as checker
from tools.check_repository_dependencies import (
    audit_dependencies,
    declared_python_roots,
    local_python_roots,
    standard_library_roots,
)


class RepositoryDependencyAuditTest(unittest.TestCase):
    def test_optional_import_does_not_hide_required_import_in_another_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            required = root / "a_required.py"
            optional = root / "z_optional.py"
            required.write_text("import missing_dependency\n")
            optional.write_text(
                "try:\n import missing_dependency\nexcept ImportError:\n pass\n"
            )
            with patch.object(checker, "ROOT", root):
                imports, errors = checker.scan_python_imports([required, optional])
            self.assertIn("missing_dependency", imports)
            self.assertFalse(errors)

    def test_standard_library_discovery_supports_older_python(self) -> None:
        roots = standard_library_roots()
        for module in ("argparse", "json", "pathlib", "sysconfig", "unittest"):
            self.assertIn(module, roots)

    def test_repository_dependency_audit_passes(self) -> None:
        result = audit_dependencies()
        self.assertTrue(result["ok"], result["errors"])

    def test_tool_dependencies_are_declared_without_environment_secrets(self) -> None:
        roots, manifests = declared_python_roots()
        self.assertIn("requirements-tools.txt", manifests)
        self.assertIn("openpyxl", roots)
        self.assertIn("fastapi", roots)
        self.assertIn("pydantic", roots)
        self.assertIn("jwt", roots)
        self.assertIn("playwright", roots)

    def test_media_studio_nested_packages_are_recognized_as_local(self) -> None:
        roots = local_python_roots()
        self.assertIn("training", roots)
        self.assertIn("integrations", roots)

    def test_public_library_dependency_is_declared(self) -> None:
        roots, manifests = declared_python_roots()
        self.assertIn("requirements-ci-tools.txt", manifests)
        self.assertIn("markdown_it", roots)

    def test_buddy_os_runtime_dependencies_are_declared(self) -> None:
        roots, manifests = declared_python_roots()
        self.assertIn("requirements-buddy-os.txt", manifests)
        self.assertTrue({"fastapi", "pydantic", "uvicorn", "httpx"}.issubset(roots))

    def test_media_studio_dependencies_are_declared(self) -> None:
        roots, manifests = declared_python_roots()
        self.assertIn("divisions/media_studio/requirements-local.txt", manifests)
        self.assertTrue({"lxml", "onnx", "onnxruntime", "psycopg"}.issubset(roots))

    def test_nested_python_packages_are_recognized_as_repository_local(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nested = root / "media_studio" / "training"
            nested.mkdir(parents=True)
            (root / "media_studio" / "__init__.py").write_text("")
            (nested / "__init__.py").write_text("")
            with patch.object(checker, "ROOT", root):
                roots = local_python_roots()
            self.assertIn("media_studio", roots)
            self.assertIn("training", roots)


if __name__ == "__main__":
    unittest.main()
