from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/65-division-45m-recipe-contract.yml"


def test_65_division_recipe_contract_workflow_parses_and_embeds_all_assertions():
    workflow = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["recipe-contract"]["steps"]
    verify = next(step for step in steps if step.get("name") == "Verify one recipe per canonical division")
    script = verify["run"]
    required = [
        'assert len(files) == 65',
        'assert all(row["offline_runtime"]["native_runtime_implementation_required"] is False for row in rows)',
        'assert all(row["status"] == "RECIPE_ONLY_NATIVE_RUNTIME_IMPLEMENTED" for row in rows)',
        'assert all(row["architecture"]["parameter_count_method"] == "formula_plus_runtime_tensor_count" for row in rows)',
        'assert all(len(row["tokenizer"]["special_tokens"]) == 12 for row in rows)',
    ]
    for assertion in required:
        assert assertion in script, f"workflow verification script is missing: {assertion}"
