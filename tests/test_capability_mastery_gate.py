"""The 90% gate must count every Buddy attempt, including the failures."""

import unittest

from buddy.autonomy.capability_mastery import CapabilityEvidence, CapabilityMastery


def _run(outcomes, quality=0.95):
    mastery = CapabilityMastery()
    for success in outcomes:
        mastery.observe(CapabilityEvidence("fix_ci", "buddy-native", success, quality))
    return mastery.states["fix_ci"]


class CapabilityMasteryGateTests(unittest.TestCase):
    def test_mostly_failing_attempts_never_become_ready(self):
        state = _run([index % 10 == 0 for index in range(300)])
        self.assertFalse(state.native_ready)

    def test_consistent_success_becomes_ready_after_thirty_attempts(self):
        self.assertFalse(_run([True] * 29).native_ready)
        self.assertTrue(_run([True] * 30).native_ready)

    def test_readiness_is_lost_when_later_attempts_fail(self):
        self.assertFalse(_run([True] * 30 + [False] * 5).native_ready)

    def test_external_model_success_does_not_count_for_buddy(self):
        mastery = CapabilityMastery()
        for _ in range(60):
            mastery.observe(CapabilityEvidence("fix_ci", "other-model", True, 1.0))
        self.assertFalse(mastery.states["fix_ci"].native_ready)


if __name__ == "__main__":
    unittest.main()
