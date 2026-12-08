import unittest

from tools.smoke_commandcore_bootcamp import run_smoke


class CommandCoreBootcampSmokeTests(unittest.TestCase):
    def test_internal_bootcamp_routing_and_scheduler_smoke(self):
        result = run_smoke()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["division"], "CommandCore")
        self.assertEqual(result["course_lesson_count"], 6)
        self.assertEqual(result["runtime_queue_lesson_count"], 6)
        self.assertFalse(result["learner_external_routing"])
        self.assertFalse(result["model_fallback_used"])
        self.assertFalse(result["model_weight_training_authorized"])
        self.assertEqual(result["mastery_status"], "not_claimed")
        self.assertEqual(result["certification_status"], "not_certified")


if __name__ == "__main__":
    unittest.main()
