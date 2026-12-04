import json
import unittest
import sys
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
from tools.build_dreamco_training_factory import FILES, build_factory_plan, _load, _hash, main as build_main

class DreamCoTrainingFactoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.configs = {name: _load(path) for name, path in FILES.items()}

    def test_builds_65_isolated_lanes_and_all_taxonomy_tasks(self):
        plan = build_factory_plan(self.configs, {k: _hash(v) for k, v in FILES.items()})
        self.assertEqual(plan["coverage"]["masterbots"], 65)
        self.assertEqual(plan["coverage"]["task_families"], 37)
        self.assertEqual(plan["coverage"]["division_task_assignments"], 2405)
        self.assertEqual(plan["coverage"]["source_families"], 9)
        adapter_map = self.configs["source_registry"]["adapter_coverage"]["metadata_discovery_implemented"]
        self.assertEqual(plan["coverage"]["implemented_metadata_adapters"], len(adapter_map))
        self.assertEqual(plan["coverage"]["implemented_metadata_adapters"], 8)
        self.assertEqual(plan["coverage"]["university_domains"], 45)
        self.assertEqual(plan["coverage"]["university_course_blueprints"], 190)
        self.assertEqual(plan["coverage"]["shared_core_courses"], 10)
        finance = next(row for row in plan["lanes"] if row["masterbot_name"] == "DreamFinance")
        real_estate = next(row for row in plan["lanes"] if row["masterbot_name"] == "DreamRealEstate")
        self.assertEqual(len(finance["shared_core_course_ids"]), 10)
        self.assertTrue(any(row["domain_id"] == "accounting-and-finance" for row in finance["university_domain_routes"]))
        self.assertTrue(any(row["domain_id"] == "real-estate-and-property" for row in real_estate["university_domain_routes"]))
        self.assertTrue(finance["university_course_ids"])
        self.assertIn("openalex", plan["source_registry"]["implemented_metadata_adapters"])
        self.assertIn("crossref", plan["source_registry"]["implemented_metadata_adapters"])
        self.assertIn("arXiv metadata", plan["source_registry"]["catalogued_reference_only"])
        self.assertEqual(len(plan["lanes"]), 65)
        for lane in plan["lanes"]:
            self.assertEqual(len(lane["task_families"]), 37)
            self.assertFalse(lane["training_approved"])
            self.assertEqual(lane["training_status"], "NOT_RUN")
            self.assertIn("evaluation_only_holdout", lane["dataset_planes"]["isolated"])

    def test_rejects_duplicate_or_missing_task_ids(self):
        configs = json.loads(json.dumps(self.configs))
        configs["tasks"]["task_families"][1]["id"] = configs["tasks"]["task_families"][0]["id"]
        with self.assertRaisesRegex(ValueError, "unique"):
            build_factory_plan(configs)

    def test_rejects_route_drift(self):
        configs = json.loads(json.dumps(self.configs))
        configs["taxonomy_routes"]["routes"].pop()
        with self.assertRaisesRegex(ValueError, "65 routes"):
            build_factory_plan(configs)

    def test_cli_writes_parseable_plan_json(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "plan.json"
            with patch("sys.argv", ["builder", "--out", str(output)]):
                self.assertEqual(build_main(), 0)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(result["coverage"]["masterbots"], 65)
            self.assertFalse(result["truth_boundary"]["weights_trained"])
            self.assertTrue(output.read_bytes().endswith(bytes([10])))

    def test_cli_imports_from_outside_repository_working_directory(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "factory-plan.json"
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            completed = subprocess.run(
                [sys.executable, str(root / "tools/build_dreamco_training_factory.py"),
                 "--out", str(output)],
                cwd=temp, env=env, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            plan = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(plan["coverage"]["masterbots"], 65)
            self.assertEqual(plan["coverage"]["division_task_assignments"], 2405)

    def test_uses_governed_nine_family_source_registry(self):
        plan = build_factory_plan(self.configs)
        source_ids = [item["id"] for item in self.configs["source_registry"]["source_families"]]
        self.assertEqual(len(source_ids), 9)
        self.assertEqual(plan["source_families"], source_ids)
        self.assertEqual(plan["coverage"]["source_families"], 9)

    def test_training_method_support_is_not_overstated(self):
        root = Path(__file__).resolve().parents[1]
        contract = json.loads((root / "config/dreamco-first-party-training-factory.json").read_text(encoding="utf-8"))
        support = contract["training_method_support"]
        self.assertEqual(support["SFT"], "SUPPORTED_BY_CURRENT_TRAINING_JOB_CONTRACT")
        self.assertEqual(support["LoRA"], "SUPPORTED_BY_CURRENT_TRAINING_JOB_CONTRACT")
        self.assertEqual(support["QLoRA"], "PLANNED_NOT_SUPPORTED_BY_CURRENT_FIRST_RUN_RUNNER")
        self.assertFalse(contract["internal_owned_data_policy"]["public_license"])
        self.assertIn("owner_approval_id", contract["internal_owned_data_policy"]["required"])

    def test_no_data_or_training_is_claimed(self):
        plan = build_factory_plan(self.configs)
        self.assertEqual(plan["truth_boundary"]["weights_trained"], False)
        self.assertEqual(plan["truth_boundary"]["plan_generation_does_not_create_examples"], True)
        self.assertEqual(plan["status"], "PLAN_GENERATED_NO_DATA_INGESTED_NO_TRAINING_RUN")

if __name__ == "__main__":
    unittest.main()
