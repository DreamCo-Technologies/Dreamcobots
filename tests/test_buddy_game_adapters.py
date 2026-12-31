import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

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

    def test_session_rejects_invalid_platform_and_naive_timestamp(self):
        with self.assertRaises(ValueError):
            GameSession(game_id="fortnite", platform="Xbox One X")
        with self.assertRaises(ValueError):
            GameSession(
                game_id="fortnite",
                platform="xbox_one_x",
                started_at="2026-12-22T10:00:00",
            )

    def test_event_rejects_naive_timestamp_and_invalid_source(self):
        with self.assertRaises(ValueError):
            GameEvent(
                game_id="fortnite",
                event_name="match_end",
                occurred_at="2026-12-22T10:00:00",
            )
        with self.assertRaises(ValueError):
            GameEvent(game_id="fortnite", event_name="match_end", source="Bad Source")

    def test_event_attributes_are_json_safe_and_deeply_immutable(self):
        event = GameEvent(
            game_id="fortnite",
            event_name="match_end",
            attributes={"result": {"scores": [1, 2]}},
        )
        self.assertEqual(event.attributes["result"]["scores"], (1, 2))
        with self.assertRaises(TypeError):
            event.attributes["result"]["scores"] = (3, 4)
        with self.assertRaises(ValueError):
            GameEvent(
                game_id="fortnite",
                event_name="match_end",
                attributes={"bad": float("nan")},
            )

    def test_session_rejects_non_string_notes(self):
        session = GameSession(game_id="fortnite", platform="xbox_one_x")
        with self.assertRaises(TypeError):
            session.add_note(None)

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

    def test_rejects_invalid_island_code(self):
        with self.assertRaises(ValueError):
            self.adapter.validate_observation(
                {"island_code": "not-a-code", "metrics": {"plays": 1}}
            )

    def test_rejects_unknown_top_level_player_fields(self):
        with self.assertRaises(ValueError):
            self.adapter.validate_observation(
                {"player_id": "private-player-id", "metrics": {"plays": 1}}
            )

    def test_rejects_non_string_period(self):
        with self.assertRaises(ValueError):
            self.adapter.validate_observation(
                {"period": {"unexpected": True}, "metrics": {"plays": 1}}
            )

    def test_rejects_non_object_payload(self):
        with self.assertRaises(TypeError):
            self.adapter.validate_observation(None)

    def test_rejects_non_object_metrics(self):
        with self.assertRaises(TypeError):
            self.adapter.validate_observation({"metrics": []})


class GameCompanionPageTests(unittest.TestCase):
    def test_buddy_explore_menu_links_to_game_companion(self):
        buddy_page = (ROOT / "website" / "buddy.html").read_text(encoding="utf-8")
        companion_page = ROOT / "website" / "game-companion.html"
        self.assertTrue(companion_page.is_file())
        self.assertIn('href="game-companion.html"', buddy_page)

    def test_game_companion_is_in_sitemap(self):
        sitemap = (ROOT / "website" / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn(
            "https://dreamco-technologies.github.io/Dreamcobots/game-companion.html",
            sitemap,
        )

    def test_actions_page_links_to_authorized_buddy_run_console(self):
        actions_page = (ROOT / "website" / "actions.html").read_text(encoding="utf-8")
        control_script = (ROOT / "website" / "buddy-control.js").read_text(
            encoding="utf-8"
        )
        self.assertIn('id="authorized-run-console"', actions_page)
        self.assertIn('id="buddy-run-from-device"', actions_page)
        self.assertIn('href="buddy-control.html"', actions_page)
        self.assertIn("issueUrl(job)", control_script)
        self.assertIn("Run with Buddy", control_script)
        self.assertNotIn("GH_TOKEN", control_script)
        self.assertNotIn("github_pat_", control_script)
        control_plane = json.loads(
            (ROOT / "website" / "data" / "buddy-control-plane.json").read_text(
                encoding="utf-8"
            )
        )
        run_everything = next(
            job for job in control_plane["jobs"] if job["id"] == "onet_catalog"
        )
        self.assertTrue(run_everything["triggerable"])
        self.assertEqual(run_everything["workflow"], "run-everything-now.yml")
        self.assertEqual(run_everything["inputs"]["mode"]["default"], "maximum")

    def test_companion_uses_local_session_storage_without_claiming_console_install(
        self,
    ):
        page = (ROOT / "website" / "game-companion.html").read_text(encoding="utf-8")
        self.assertIn("localStorage", page)
        self.assertIn("second screen", page.lower().replace("-", " "))
        self.assertNotIn("install on xbox", page.lower())


if __name__ == "__main__":
    unittest.main()
