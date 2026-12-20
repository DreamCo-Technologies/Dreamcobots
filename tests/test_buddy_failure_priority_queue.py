import unittest
from tools.buddy_failure_priority_queue import build_priority_queue

class FailurePriorityQueueTests(unittest.TestCase):
    def setUp(self):
        self.queue = {"queue": [
            {"scope":"masterbot","masterbot_id":1,"domain_id":None,"division":"Reasoning","score":70,"target":100,"action":"TRAIN_TARGETED","requires_evidence":True},
            {"scope":"domain_division","masterbot_id":None,"domain_id":"python","division":"Python","score":90,"target":100,"action":"TRAIN_TARGETED","requires_evidence":True},
            {"scope":"domain_division","masterbot_id":None,"domain_id":"sql","division":"SQL","score":None,"target":None,"action":"MEASURE_BASELINE","requires_evidence":True}]}

    def test_failure_and_dependency_evidence_raise_priority(self):
        events = [{"scope":"masterbot","masterbot_id":1,"severity":5,"recurrence_count":800,"failed_count":12}]
        result = build_priority_queue(self.queue, events, {"masterbot:1":900})
        self.assertEqual(result["queue"][0]["identity_key"], "masterbot:1")
        self.assertGreater(result["queue"][0]["priority_score"], 70)
        self.assertEqual(result["queue"][0]["priority_rank"], 1)

    def test_missing_measurement_is_not_failure(self):
        result = build_priority_queue(self.queue)
        sql = next(r for r in result["queue"] if r["identity_key"] == "domain_division:sql")
        self.assertEqual(sql["measurement_state"], "UNMEASURED")
        self.assertEqual(sql["failure_evidence"]["failed_count"], 0)
        self.assertEqual(sql["priority_components"]["mastery_gap"], 0)

    def test_scope_identity_is_preserved(self):
        result = build_priority_queue(self.queue)
        self.assertEqual({r["identity_key"] for r in result["queue"]},
                         {"masterbot:1","domain_division:python","domain_division:sql"})
        self.assertIsNone(next(r for r in result["queue"] if r["scope"] == "domain_division")["masterbot_id"])

    def test_duplicate_identity_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate queue identity"):
            build_priority_queue({"queue":[self.queue["queue"][0],self.queue["queue"][0]]})

    def test_invalid_score_and_severity_rejected(self):
        with self.assertRaisesRegex(ValueError, "score"):
            build_priority_queue({"queue":[{**self.queue["queue"][0],"score":120}]})
        event = [{"scope":"masterbot","masterbot_id":1,"severity":6}]
        with self.assertRaisesRegex(ValueError, "severity"):
            build_priority_queue(self.queue,event)

    def test_missing_failure_fields_are_rejected(self):
        event = [{"scope":"masterbot","masterbot_id":1,"severity":5,"recurrence_count":1}]
        with self.assertRaisesRegex(ValueError, "failed_count"):
            build_priority_queue(self.queue, event)

    def test_order_is_deterministic(self):
        self.assertEqual(build_priority_queue(self.queue),build_priority_queue(self.queue))

    def test_holdout_and_execution_boundaries(self):
        result = build_priority_queue(self.queue)
        self.assertEqual(result["execution_policy"],"PLAN_ONLY_NO_MODEL_UPDATE_NO_CHECKPOINT_PROMOTION")
        self.assertIn("evaluation-only",result["holdout_policy"])

if __name__ == "__main__":
    unittest.main()
