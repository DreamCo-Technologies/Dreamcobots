import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-gmail-productivity.yml"


class GmailProductivityWorkflowDefinitionTests(unittest.TestCase):
    def test_setup_python_omits_invalid_boolean_cache_input(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("cache: false", source)

    def test_workflow_runs_its_definition_regression_test(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("tests.test_gmail_productivity_workflow_definition", source)


if __name__ == "__main__":
    unittest.main()
