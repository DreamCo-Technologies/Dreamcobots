from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "65-division-45m-recipe-contract.yml"


class RecipeContractWorkflowTests(unittest.TestCase):
    def test_workflow_yaml_parses_and_exposes_recipe_contract_job(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        self.assertIn("recipe-contract", workflow["jobs"])
        self.assertEqual(workflow["jobs"]["recipe-contract"]["timeout-minutes"], 10)

    def test_all_65_division_assertions_remain_inside_heredoc(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        steps = workflow["jobs"]["recipe-contract"]["steps"]
        step = next(item for item in steps if item.get("name") == "Verify one APR-021 recipe per canonical MasterBot")
        script = step["run"]
        required = (
            'assert all(row["training_target_kind"] == "masterbot" for row in rows)',
            'assert all(row["status"] == "OWNER_APPROVED_SPECIFICATION_NOT_TRAINED" for row in rows)',
            'assert all(row["architecture"]["parameters_target"] == 54_342_144 for row in rows)',
            'assert all(row["architecture"]["training_execution_allowed"] is False for row in rows)',
            'assert all(row["tokenizer"]["vocab_size"] == 32000 for row in rows)',
            'assert all(row["tokenizer"]["learned_merges"] == 31732 for row in rows)',
        )
        for assertion in required:
            with self.subTest(assertion=assertion):
                self.assertIn(assertion, script)


if __name__ == "__main__":
    unittest.main()
