from __future__ import annotations

import json
from io import BytesIO
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from buddy.gaming.gis.osm import OverpassClient, OverpassError, build_bbox_query


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args: object) -> bool:
        return False

    def read(self) -> bytes:
        return self.payload


class OSMClientTests(unittest.TestCase):
    def test_bbox_query_is_bounded_and_validated(self) -> None:
        query = build_bbox_query(51.5, -0.13, 51.51, -0.12)
        self.assertIn(
            "node(51.500000,-0.130000,51.510000,-0.120000)",
            query,
        )

        with self.assertRaises(ValueError):
            build_bbox_query(91, -1, 92, 1)

        with self.assertRaises(ValueError):
            build_bbox_query(2, 3, 1, 4)

    @patch("buddy.gaming.gis.osm.urlopen")
    def test_post_contract_and_attribution(self, urlopen) -> None:
        urlopen.return_value = FakeResponse(
            {"version": 0.6, "elements": [{"type": "node", "id": 1}]}
        )
        result = OverpassClient(
            user_agent="GameTitan-CI/1.0",
            retries=0,
        ).fetch_bbox(51.5, -0.13, 51.51, -0.12)

        self.assertEqual(result["attribution"], "© OpenStreetMap contributors")
        self.assertEqual(len(result["elements"]), 1)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertIn("GameTitan-CI/1.0", request.get_header("User-agent"))

    @patch("buddy.gaming.gis.osm.urlopen")
    def test_successful_response_is_cached(self, urlopen) -> None:
        with tempfile.TemporaryDirectory() as directory:
            urlopen.return_value = FakeResponse({"version": 0.6, "elements": []})
            client = OverpassClient(
                user_agent="GameTitan-Test/1.0",
                cache_dir=directory,
                retries=0,
            )
            first = client.fetch_bbox(51.5, -0.13, 51.51, -0.12)
            second = client.fetch_bbox(51.5, -0.13, 51.51, -0.12)

            self.assertFalse(first["cached"])
            self.assertTrue(second["cached"])
            self.assertEqual(urlopen.call_count, 1)

    @patch("buddy.gaming.gis.osm.time.sleep")
    @patch("buddy.gaming.gis.osm.urlopen")
    def test_rate_limit_retries_then_succeeds(self, urlopen, sleep) -> None:
        rate_limited = HTTPError(
            "https://overpass-api.de",
            429,
            "Too Many Requests",
            {},
            BytesIO(b""),
        )
        urlopen.side_effect = [
            rate_limited,
            FakeResponse({"version": 0.6, "elements": []}),
        ]
        result = OverpassClient(
            user_agent="GameTitan-Test/1.0",
            retries=1,
        ).fetch_bbox(51.5, -0.13, 51.51, -0.12)

        self.assertEqual(result["version"], 0.6)
        sleep.assert_called_once()

    @patch("buddy.gaming.gis.osm.urlopen")
    def test_invalid_response_fails_closed(self, urlopen) -> None:
        urlopen.return_value = FakeResponse({"elements": "invalid"})
        client = OverpassClient(
            user_agent="GameTitan-Test/1.0",
            retries=0,
        )

        with self.assertRaises(OverpassError):
            client.fetch_bbox(51.5, -0.13, 51.51, -0.12)

    def test_endpoint_and_user_agent_are_validated(self) -> None:
        with self.assertRaises(ValueError):
            OverpassClient(endpoint="http://example.com", user_agent="test")

        with self.assertRaises(ValueError):
            OverpassClient(user_agent="python-urllib/3")


if __name__ == "__main__":
    unittest.main()
