import unittest

from tools.buddy_adaptive_curriculum import Gap, next_actions, rank_gaps


class AdaptiveCurriculumTests(unittest.TestCase):
    def test_largest_gap_is_prioritized(self):
        weak = Gap("reasoning", 0.3, 0.7, 0.5, 0.8)
        strong = Gap("coding", 0.95, 0.95, 0.95, 0.98)
        self.assertEqual(rank_gaps([strong, weak])[0].capability, "reasoning")

    def test_actions_match_measured_gaps(self):
        gap = Gap("vision", 0.5, 0.4, 0.6, 0.7)
        actions = next_actions(gap)
        self.assertIn("study-targeted-resources", actions)
        self.assertIn("run-performance-optimization", actions)
        self.assertIn("run-safety-evaluation", actions)
        self.assertIn("benchmark-retest", actions)


if __name__ == "__main__":
    unittest.main()
