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

    def test_masterbot_and_domain_fleet_gates_are_present(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        steps = workflow["jobs"]["recipe-contract"]["steps"]
        masterbot_step = next(item for item in steps if item.get("name") == "Verify one recipe per canonical division")
        domain_step = next(item for item in steps if item.get("name") == "Verify all 55 independent domain recipes")
        masterbot_script = masterbot_step["run"]
        domain_script = domain_step["run"]
        for assertion in (
            'assert len(files) == 65',
            'row["architecture"]["parameters_target"] == 45_038_208',
            'row["offline_runtime"]["training_status"] == "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET"',
            'row["status"] == "RECIPE_ONLY_NATIVE_RUNTIME_IMPLEMENTED"',
            'row["architecture"]["parameter_count_method"] == "formula_plus_runtime_tensor_count"',
        ):
            with self.subTest(assertion=assertion):
                self.assertIn(assertion, masterbot_script)
        for assertion in (
            'catalog["domain_model_count"] == 55',
            'len({row["model_id"] for row in rows}) == 55',
            'set(range(66, 121))',
            'row["model_scope"] == "domain"',
            'row["architecture"]["parameters_target"] == 45_038_208',
        ):
            with self.subTest(assertion=assertion):
                self.assertIn(assertion, domain_script)


if __name__ == "__main__":
    unittest.main()
