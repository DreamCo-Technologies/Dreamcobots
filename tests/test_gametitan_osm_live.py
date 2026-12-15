"""Opt-in live Overpass smoke test, enabled only by scheduled/manual CI."""

import os
import unittest

from buddy.gaming.gis.osm import OverpassClient


@unittest.skipUnless(
    os.environ.get("GAMETITAN_OSM_LIVE") == "1",
    "live OSM smoke test is opt-in",
)
class LiveOSMTests(unittest.TestCase):
    def test_real_overpass_elements(self) -> None:
        result = OverpassClient(timeout=30, retries=1).fetch_bbox(
            51.5070,
            -0.1280,
            51.5080,
            -0.1270,
        )
        self.assertEqual(result["source"], "OpenStreetMap Overpass API")
        self.assertEqual(result["attribution"], "© OpenStreetMap contributors")
        self.assertIsInstance(result["elements"], list)
        self.assertGreater(len(result["elements"]), 0)


if __name__ == "__main__":
    unittest.main()
