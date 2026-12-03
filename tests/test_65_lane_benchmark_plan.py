import json
import tempfile
import unittest
from pathlib import Path

from tools.build_65_lane_benchmark_plan import build_plan

class BenchmarkPlanTests(unittest.TestCase):
    def fixture_root(self, root):
        (root / "config").mkdir()
        (root / "config/generated").mkdir(parents=True)
        (root / "evidence/frontier").mkdir(parents=True)
        divisions = [{"id":i, "name":f"Lane{i}"} for i in range(1,66)]
        (root / "config/masterbot-65-registry.json").write_text(json.dumps({"canonical_count":65,"divisions":divisions}),encoding="utf-8")
        (root / "config/benchmark-adapter-map.json").write_text(json.dumps({
            "adapter_status":"planned-until-verified",
            "routing":[{"division":1,"masterbot":"Lane1","benchmarks":[1,2]}]
        }),encoding="utf-8")
        (root / "config/verified-model-inventory.json").write_text(json.dumps({"models":[]}),encoding="utf-8")
        (root / "config/division-model-training-policy.json").write_text(json.dumps({
            "student_size": {"initial_parameter_target": 45000000},
            "training": {
                "qualifying_parameter_count": 45000000,
                "qualifying_training_scope": "all_model_parameters_full_weight",
                "strategy": "Full-weight SFT or full-weight continued pretraining only",
                "adapter_methods": {"qualifies_as_independent_45m_model": False},
            },
        }), encoding="utf-8")
        (root / "config/generated/division-resource-readiness-map.json").write_text(json.dumps({
            "resource_contract": {"model_strategy": "65 canonical MasterBots each have a 45,000,000-parameter full-weight model. No shared trainable weights or adapter-only substitutes count toward the 65."}
        }), encoding="utf-8")
        suite={"suite_id":"fixture-suite","lanes":[]}
        suite_path=root / "config/frontier-evidence-suite.json"
        suite_path.write_text(json.dumps(suite),encoding="utf-8")
        (root / "evidence/frontier/current-status.bundle.json").write_text(json.dumps({
            "suite_id":"fixture-suite","runs":[]
        }),encoding="utf-8")

    def test_all_65_lanes_are_preserved_and_unverified_stays_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.fixture_root(root)
            result=build_plan(root)
            self.assertTrue(result["model_training_policy_verified"])
            self.assertTrue(result["division_resource_strategy_verified"])
            self.assertEqual(result["canonical_lane_count"],65)
            self.assertEqual(result["mapped_lane_count"],1)
            self.assertEqual(result["verified_adapter_count"],0)
            self.assertEqual(result["blocked_lane_count"],65)
            self.assertFalse(result["mastery_claimed"])
            self.assertFalse(result["provider_calls_performed"])

    def test_non_45m_policy_blocks_all_lanes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.fixture_root(root)
            path=root / "config/division-model-training-policy.json"
            policy=json.loads(path.read_text(encoding="utf-8"))
            policy["student_size"]["initial_parameter_target"]=25000000
            path.write_text(json.dumps(policy),encoding="utf-8")
            result=build_plan(root)
            self.assertFalse(result["model_training_policy_verified"])
            self.assertEqual(result["blocked_lane_count"],65)
            self.assertIn("model_training_policy_not_65_independent_45m_full_weight",result["lanes"][0]["blockers"])

    def test_shared_adapter_strategy_blocks_all_lanes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.fixture_root(root)
            path=root / "config/generated/division-resource-readiness-map.json"
            path.write_text(json.dumps({"resource_contract":{"model_strategy":"shared base model with division-specific adapters"}}),encoding="utf-8")
            result=build_plan(root)
            self.assertFalse(result["division_resource_strategy_verified"])
            self.assertEqual(result["blocked_lane_count"],65)
            self.assertIn("division_resource_strategy_not_65_independent_45m_full_weight",result["lanes"][0]["blockers"])

    def test_frontier_suite_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.fixture_root(root)
            (root / "evidence/frontier/current-status.bundle.json").write_text(json.dumps({"suite_id":"wrong","runs":[]}),encoding="utf-8")
            with self.assertRaises(ValueError):
                build_plan(root)

if __name__ == "__main__":
    unittest.main()
