import unittest
from buddy.fleet_runtime.semantic_router import _catalog, route_candidates

class BuddyMasterbotMissionRoutingTests(unittest.TestCase):
    def test_all_65_masterbot_missions_are_discoverable(self):
        rows=[row for row in _catalog() if row.get("source_kind")=="masterbot_mission_contract"]
        self.assertEqual(len(rows),65)
        self.assertEqual(len({row["bot_id"] for row in rows}),65)
    def test_commandcore_is_present_as_advisory_candidate(self):
        rows=[row for row in _catalog() if row.get("bot_id")=="MASTERBOT_15"]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["name"],"CommandCore")
        self.assertIsNone(rows[0]["route_manifest"])
    def test_candidate_routing_never_authorizes_execution(self):
        result=route_candidates("benchmark models and measure accuracy",top_k=10)
        self.assertFalse(result["execution_started"])
        self.assertFalse(result["permissions_granted"])
        self.assertFalse(result["weights_loaded"])
        self.assertTrue(all(item["execution_authorized"] is False for item in result["candidates"]))

if __name__ == "__main__": unittest.main()
