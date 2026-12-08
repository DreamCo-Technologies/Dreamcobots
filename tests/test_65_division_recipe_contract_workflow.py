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
        step = next(item for item in steps if item.get("name") == "Verify one recipe per canonical division")
        script = step["run"]
        required = (
            'assert all(row["offline_runtime"]["native_runtime_implementation_required"] is False for row in rows)',
            'assert all(row["status"] == "RECIPE_ONLY_AWAITING_SIGNED_LANE_AUTHORIZATION" for row in rows)',
            'assert all(row["architecture"]["parameters_target"] == 45_000_000 for row in rows)',
            'assert all(row["architecture"]["parameter_count_method"] == "native_model_factory_tensor_count_verified_by_unit_tests; per_lane_checkpoint_tensor_count_pending" for row in rows)',
            'assert all(len(row["tokenizer"]["special_tokens"]) == 12 for row in rows)',
        )
        for assertion in required:
            with self.subTest(assertion=assertion):
                self.assertIn(assertion, script)


if __name__ == "__main__":
    unittest.main()
