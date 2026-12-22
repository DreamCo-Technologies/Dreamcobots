import unittest

from buddy.games import (
    FortniteIslandMetricsAdapter,
    GameAdapterRegistry,
    GameEvent,
    GameSession,
)


class GameContractTests(unittest.TestCase):
    def test_registry_lists_adapter(self):
        registry = GameAdapterRegistry()
        registry.register(FortniteIslandMetricsAdapter())
        self.assertEqual(registry.get("fortnite").display_name, "Fortnite")
        self.assertEqual(registry.list_adapters()[0]["game_id"], "fortnite")

    def test_registry_rejects_duplicate(self):
        registry = GameAdapterRegistry()
        registry.register(FortniteIslandMetricsAdapter())
        with self.assertRaises(ValueError):
            registry.register(FortniteIslandMetricsAdapter())

    def test_session_rejects_cross_game_event(self):
        session = GameSession(game_id="fortnite", platform="xbox_one_x")
        with self.assertRaises(ValueError):
            session.add_event(GameEvent(game_id="minecraft", event_name="match_end"))

    def test_session_accepts_notes(self):
        session = GameSession(game_id="fortnite", platform="xbox_one_x")
        session.add_note("Practice rotations")
        self.assertEqual(session.notes, ["Practice rotations"])

    def test_event_rejects_invalid_game_id(self):
        with self.assertRaises(ValueError):
            GameEvent(game_id="Fortnite!", event_name="match_end")


class FortniteAdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapter = FortniteIslandMetricsAdapter()

    def test_accepts_aggregate_metrics(self):
        result = self.adapter.validate_observation(
            {
                "island_code": "1234-5678-9012",
                "period": "24h",
                "metrics": {"plays": 100, "minutes_played": 4200, "peak_ccu": 25},
            }
        )
        self.assertEqual(result["data_scope"], "aggregate_island_metrics")
        self.assertEqual(result["metrics"]["plays"], 100)

    def test_rejects_unknown_player_metric(self):
        with self.assertRaises(ValueError):
            self.adapter.validate_observation({"metrics": {"player_kills": 8}})

    def test_rejects_negative_metric(self):
        with self.assertRaises(ValueError):
            self.adapter.validate_observation({"metrics": {"plays": -1}})

    def test_rejects_boolean_as_number(self):
        with self.assertRaises(ValueError):
            self.adapter.validate_observation({"metrics": {"plays": True}})

    def test_rejects_unknown_period(self):
        with self.assertRaises(ValueError):
            self.adapter.validate_observation({"period": "1m", "metrics": {"plays": 1}})

    def test_rejects_non_object_payload(self):
        with self.assertRaises(TypeError):
            self.adapter.validate_observation(None)

    def test_rejects_non_object_metrics(self):
        with self.assertRaises(TypeError):
            self.adapter.validate_observation({"metrics": []})


if __name__ == "__main__":
    unittest.main()
