import unittest
from buddy.masterbot_runtime.registry import MasterBotRuntime

class MasterBotRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.runtime=MasterBotRuntime()
    def test_all_65_packages_load_and_match_registry(self):
        self.assertEqual(len(self.runtime.contracts["divisions"]),65)
        self.assertEqual(len(self.runtime._by_id),65)
        for row in self.runtime.contracts["divisions"]:
            record=self.runtime.get(row["masterbot_id"])
            self.assertEqual(record["package"]["masterbot_name"],row["masterbot_name"])
    def test_all_package_training_stages_match_the_canonical_template(self):
        expected = [stage["id"] for stage in self.runtime.learning_paths["stage_template"]]
        for row in self.runtime.contracts["divisions"]:
            package = self.runtime.get(row["masterbot_id"])["package"]
            self.assertEqual(package["training_path"]["stages"], expected)
            self.assertEqual(package["status"], "SPEC_ONLY")
            self.assertFalse(package["runtime"]["dispatch_enabled"])

    def test_lookup_by_name_and_slug(self):
        self.assertEqual(self.runtime.get("DreamCodeLab")["contract"]["masterbot_id"],41)
        self.assertEqual(self.runtime.get("dream-code-lab")["contract"]["masterbot_id"],41)
    def test_plan_is_advisory_and_never_dispatches(self):
        result=self.runtime.plan("write software code and run tests",top_k=5)
        self.assertEqual(result["status"],"PLAN_ONLY")
        self.assertFalse(result["execution_started"])
        self.assertFalse(result["permissions_granted"])
        self.assertFalse(result["training_started"])
        self.assertTrue(all(item["dispatch_enabled"] is False for item in result["candidates"]))
    def test_training_plan_is_not_a_training_run(self):
        result=self.runtime.training_plan("DreamData")
        self.assertEqual(result["status"],"PLANNED_NOT_EXECUTED")
        self.assertFalse(result["training_job_created"])
        self.assertFalse(result["model_weights_changed"])
        self.assertFalse(result["mastery_awarded"])
        self.assertEqual(len(result["stages"]),7)
    def test_invalid_query_rejected(self):
        with self.assertRaises(ValueError): self.runtime.plan("x")
    def test_unknown_masterbot_rejected(self):
        with self.assertRaises(KeyError): self.runtime.get("not-a-masterbot")
if __name__=="__main__": unittest.main()
