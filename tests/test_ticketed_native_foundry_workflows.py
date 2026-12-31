"""Regression tests for the protected native 65-lane Foundry workflows."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / ".github/workflows/foundry-ticketed-preparation.yml"
WEIGHT = ROOT / ".github/workflows/foundry-ticketed-weight-training.yml"
PREFLIGHT = ROOT / ".github/workflows/foundry-training-preflight.yml"


def load(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def steps(workflow, job):
    return {
        item.get("name", item.get("uses", "")): item
        for item in workflow["jobs"][job]["steps"]
    }


class TicketedNativeFoundryWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prep = load(PREP)
        cls.weight = load(WEIGHT)
        cls.prep_steps = steps(cls.prep, "prepare")
        cls.weight_steps = steps(cls.weight, "train")

    def test_workflows_are_manual_main_only_and_environment_gated(self):
        for workflow, job in ((self.prep, "prepare"), (self.weight, "train")):
            self.assertIn("workflow_dispatch", workflow["on"])
            self.assertIn("if", workflow["jobs"][job])
            self.assertIn("refs/heads/main", workflow["jobs"][job]["if"])
            self.assertEqual(
                workflow["jobs"][job]["environment"], "foundry-training-approval"
            )

    def test_preparation_accepts_generated_65_recipe_paths(self):
        spec = self.prep["on"]["workflow_dispatch"]["inputs"]["recipe_path"]
        self.assertEqual(spec["type"], "string")
        self.assertEqual(
            spec["default"],
            "stages/05_model_foundry/recipes/65_divisions/DIV-01-DREAM-FINANCE.json",
        )
        run = self.prep_steps["Pin and validate the selected native 65-lane recipe"][
            "run"
        ]
        self.assertIn(
            "generate_65_division_recipes.py",
            self.prep_steps["Generate the 65 canonical independent 54M recipes"]["run"],
        )
        self.assertIn("dreamco.foundry.recipe.v2", run)
        self.assertIn("IMPLEMENTED_CODE_CONTRACT_TESTED_NOT_TRAINED", run)
        self.assertIn("54342144", run)
        self.assertIn("dreamco-scratch-llama", run)

    def test_preparation_uses_local_dependencies_and_network_isolation(self):
        install = self.prep_steps["Install offline preparation dependencies only"][
            "run"
        ]
        self.assertIn("requirements-foundry-preparation.txt", install)
        self.assertNotIn("transformers", install.lower())
        self.assertNotIn("tokenizers", install.lower())
        self.assertIn(
            "unshare --net",
            self.prep_steps["Verify isolated network namespace is available"]["run"],
        )
        self.assertIn(
            "unshare --net -- python",
            self.prep_steps["Train tokenizer under its signed ticket"]["run"],
        )
        self.assertIn(
            "--backend local_byte",
            self.prep_steps["Train tokenizer under its signed ticket"]["run"],
        )
        self.assertIn(
            "unshare --net -- python",
            self.prep_steps["Pack train and validation shards under a separate ticket"][
                "run"
            ],
        )

    def test_weight_workflow_is_native_and_source_commit_pinned(self):
        job = self.weight["jobs"]["train"]
        self.assertIn("dreamco-gpu-worker", str(job["runs-on"]))
        guard = self.weight_steps[
            "Require the exact main-branch source commit before checkout"
        ]["run"]
        self.assertIn('"$SOURCE_COMMIT_SHA" = "$GITHUB_SHA"', guard)
        install = self.weight_steps[
            "Install native worker dependencies without replacing its CUDA PyTorch"
        ]["run"]
        self.assertIn("requirements-foundry-local-worker.txt", install)
        self.assertNotIn("requirements-foundry.txt", install)
        self.assertNotIn("transformers", install.lower())
        self.assertIn(
            "generate_65_division_recipes.py",
            self.weight_steps["Regenerate and validate the exact 65-lane recipe"][
                "run"
            ],
        )

    def test_weight_and_holdout_commands_are_isolated_and_lane_bound(self):
        train = self.weight_steps["Train weights under the signed run ticket"]["run"]
        self.assertIn("unshare --net -- python", train)
        self.assertIn("--backend local_torch", train)
        candidate = self.weight_steps[
            "Evaluate candidate on signed holdout and gate promotion"
        ]["run"]
        self.assertGreaterEqual(
            candidate.count(
                "unshare --net -- python stages/05_model_foundry/run_holdout_eval.py"
            ),
            2,
        )
        self.assertGreaterEqual(
            candidate.count('--division-id "$DIVISION_ID" --backend local_torch'), 2
        )

    def test_private_dataset_manifest_is_external_and_lane_scoped(self):
        for workflow, job_name, step_name in (
            (
                self.prep,
                "prepare",
                "Locate private signed dataset manifest for the selected lane",
            ),
            (
                self.weight,
                "train",
                "Locate private signed dataset manifest for the selected lane",
            ),
        ):
            self.assertNotIn("MANIFEST", workflow["jobs"][job_name].get("env", {}))
            locator = steps(workflow, job_name)[step_name]["run"]
            self.assertIn("$HOME/DreamCo-private-data", locator)
            self.assertIn("DREAMCO_AUTHORIZED_DATA_ROOT", locator)
            self.assertIn("holdout_benchmarks", locator)
            self.assertIn("division_id", locator)

    def test_source_recipe_and_artifact_are_hash_bound(self):
        verify = self.weight_steps["Verify pinned preparation recipe and provenance"][
            "run"
        ]
        self.assertIn("source_recipe_sha256", verify)
        self.assertIn("source_recipe_payload", verify)
        self.assertIn("pinned_recipe != source_recipe_payload", verify)
        self.assertIn("recipe_sha256", verify)
        self.assertIn("source_commit_sha", verify)


if __name__ == "__main__":
    unittest.main()


def test_cpu_preflight_accepts_supported_v1_and_v2_recipe_schemas():
    workflow = load(PREFLIGHT)
    all_steps = [step for job in workflow["jobs"].values() for step in job["steps"]]
    validation = next(
        step
        for step in all_steps
        if step.get("name") == "Validate all foundry recipe files"
    )
    script = validation["run"]
    assert "dreamco.foundry.recipe.v1" in script
    assert "dreamco.foundry.recipe.v2" in script
    assert "holdout_used_for_training" in script
    assert "huggingface_dependencies_allowed" in script
    assert "unsupported Foundry recipe schema" in script
