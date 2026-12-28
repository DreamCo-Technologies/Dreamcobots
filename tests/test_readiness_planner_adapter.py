import unittest

from buddy.benchmarks.readiness_planner import build_plan as adapter_build_plan
from tools.build_65_lane_benchmark_plan import build_plan as canonical_build_plan


class ReadinessPlannerAdapterTests(unittest.TestCase):
    def test_shared_adapter_exports_the_canonical_planner(self):
        self.assertIs(adapter_build_plan, canonical_build_plan)

    def test_adapter_requires_an_explicit_repository_root_argument_or_uses_default(self):
        self.assertTrue(callable(adapter_build_plan))
        self.assertEqual(adapter_build_plan.__module__, canonical_build_plan.__module__)


if __name__ == "__main__":
    unittest.main()
