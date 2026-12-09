from __future__ import annotations

import unittest
from unittest.mock import patch

from tools import pytest_discovery_preflight as preflight


class PytestDiscoveryPreflightTests(unittest.TestCase):
    def test_command_uses_active_interpreter_and_collection_only(self):
        command = preflight.build_command()
        self.assertEqual(command[0], preflight.sys.executable)
        self.assertIn("--collect-only", command)
        self.assertIn("no:cacheprovider", command)
        self.assertEqual(command[-1], "tests")

    def test_classifies_success_and_no_tests(self):
        self.assertEqual(preflight.classify_exit_code(0, "12 tests collected"), "COLLECTION_OK")
        self.assertEqual(preflight.classify_exit_code(5, "no tests ran"), "NO_TESTS_COLLECTED")

    def test_classifies_import_and_argument_errors(self):
        self.assertEqual(
            preflight.classify_exit_code(2, "ModuleNotFoundError: missing_package"),
            "IMPORT_OR_DEPENDENCY_ERROR",
        )
        self.assertEqual(
            preflight.classify_exit_code(4, "error: unrecognized arguments: --cov"),
            "INVALID_PYTEST_ARGUMENTS_OR_PLUGIN_CONFIGURATION",
        )

    def test_rejects_paths_outside_repository(self):
        with self.assertRaisesRegex(ValueError, "inside the repository"):
            preflight.run_preflight("../outside")


if __name__ == "__main__":
    unittest.main()
