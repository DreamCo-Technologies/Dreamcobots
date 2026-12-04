import json
import tempfile
import unittest
from pathlib import Path

from tools.build_65_lane_benchmark_plan import build_plan

class BenchmarkPlanTests(unittest.TestCase):
    def fixture_root(self, root):
        (root / "config").mkdir()
        (root / "evidence/frontier").mkdir(parents=True)
        divisions = [{"id":i, "name":f"Lane{i}"} for i in range(1,66)]
        (root / "config/masterbot-65-registry.json").write_text(json.dumps({"canonical_count":65,"divisions":divisions}),encoding="utf-8")
        (root / "config/benchmark-adapter-map.json").write_text(json.dumps({
            "adapter_status":"planned-until-verified",
            "routing":[{"division":1,"masterbot":"Lane1","benchmarks":[1,2]}]
        }),encoding="utf-8")
        (root / "config/verified-model-inventory.json").write_text(json.dumps({"models":[]}),encoding="utf-8")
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
            self.assertEqual(result["canonical_lane_count"],65)
            self.assertEqual(result["mapped_lane_count"],1)
            self.assertEqual(result["verified_adapter_count"],0)
            self.assertEqual(result["blocked_lane_count"],65)
            self.assertFalse(result["mastery_claimed"])
            self.assertFalse(result["provider_calls_performed"])

    def test_frontier_suite_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.fixture_root(root)
            (root / "evidence/frontier/current-status.bundle.json").write_text(json.dumps({"suite_id":"wrong","runs":[]}),encoding="utf-8")
            with self.assertRaises(ValueError):
                build_plan(root)

if __name__ == "__main__":
    unittest.main()
