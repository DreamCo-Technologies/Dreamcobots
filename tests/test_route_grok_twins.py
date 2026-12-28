#!/usr/bin/env python3
from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import route_grok_twins as router
from tools.build_grok_bot_twins import load_bots


def fixture() -> dict:
    return {
        "schema": "dreamco.grok_bot_twins.v1",
        "twin_count": 1,
        "twins": [
            {
                "source_slug": "buddy-bot",
                "grok_slug": "grok-buddy-bot",
                "division": "CommandCore",
                "model_route": router.MODEL,
                "autonomy_ceiling": "sandbox_execute",
                "live_money_outreach": False,
                "canonical_counted": False,
            }
        ],
    }


class RouteGrokTwinsTest(unittest.TestCase):
    def test_both_aliases_resolve_without_authorizing_execution(self):
        for slug in ("buddy-bot", "grok-buddy-bot"):
            with self.subTest(slug=slug):
                result = router.route(slug, fixture())
                self.assertTrue(result["ok"])
                self.assertEqual(result["source_slug"], "buddy-bot")
                self.assertFalse(result["execution_authorized"])
                self.assertFalse(result["provider_called"])
                self.assertFalse(result["live_money_outreach"])

    def test_no_implicit_fallback_for_invalid_or_unknown_slug(self):
        for slug in ("missing", "../buddy-bot", "", "BUDDY-BOT"):
            result = router.route(slug, fixture())
            self.assertFalse(result["ok"])
            self.assertNotIn("model_route", result)
            self.assertFalse(result["execution_authorized"])

    def test_unsafe_rows_fail_closed(self):
        mutations = {
            "grok_slug": "not-an-alias",
            "model_route": "unreviewed",
            "autonomy_ceiling": "production",
            "live_money_outreach": True,
            "canonical_counted": True,
            "division": "\n",
        }
        for key, value in mutations.items():
            doc = fixture()
            doc["twins"][0][key] = value
            with self.subTest(key=key):
                self.assertEqual(
                    router.route("buddy-bot", doc)["reason"], "invalid_catalog"
                )

    def test_duplicate_alias_and_bad_count(self):
        doc = fixture()
        doc["twins"].append(copy.deepcopy(doc["twins"][0]))
        self.assertFalse(router.route("buddy-bot", doc)["ok"])
        doc["twin_count"] = 2
        self.assertFalse(router.route("buddy-bot", doc)["ok"])
        doc = fixture()
        doc["twin_count"] = True
        self.assertFalse(router.route("buddy-bot", doc)["ok"])

    def test_actual_current_catalog_contains_unique_aliases(self):
        rows = load_bots()
        doc = {
            "schema": "dreamco.grok_bot_twins.v1",
            "twin_count": len(rows),
            "twins": rows,
        }
        index = router.index_twins(doc)
        self.assertEqual(len(index), 2 * len(rows))
        self.assertTrue(router.select_route("buddy-bot", index)["ok"])

    def test_cli_success_and_failed_route_overwrites_stale_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "twins.json"
            output = Path(tmp) / "route.json"
            raw = json.dumps(fixture()).encode()
            source.write_bytes(raw)
            with (
                patch.object(router, "TWINS", source),
                patch.object(router, "OUT", output),
            ):
                self.assertEqual(router.main([]), 0)
                payload = json.loads(output.read_text())
                self.assertEqual(
                    payload["catalog_sha256"], hashlib.sha256(raw).hexdigest()
                )
                self.assertTrue(payload["query"]["ok"])
                self.assertEqual(router.main(["--slug", "unknown"]), 1)
                self.assertEqual(json.loads(output.read_text())["sample_routes"], [])
                source.unlink()
                self.assertEqual(router.main([]), 1)
                self.assertFalse(json.loads(output.read_text())["query"]["ok"])
                source.write_text(
                    '{"schema": "duplicate", "schema":"dreamco.grok_bot_twins.v1"}'
                )
                self.assertEqual(router.main([]), 1)
                self.assertFalse(json.loads(output.read_text())["query"]["ok"])
                source.write_text("{")
                self.assertEqual(router.main([]), 1)
                self.assertFalse(json.loads(output.read_text())["query"]["ok"])


if __name__ == "__main__":
    unittest.main()
