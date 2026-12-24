from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "website" / "data" / "buddy-ui-interface-manifest.json"


class BuddyUiBrandingTests(unittest.TestCase):
    def test_interface_manifest_uses_buddy_branding(self):
        raw = MANIFEST.read_text(encoding="utf-8")
        manifest = json.loads(raw)
        legacy_brand = "re" + "plit"
        self.assertNotIn(legacy_brand, raw.casefold())
        ide = next(
            item for item in manifest["interfaces"] if item["id"] == "buddy-ui-011"
        )
        self.assertEqual(ide["name"], "IDE Co-Pilot (Buddy Style)")
        self.assertIn("Buddy", ide["description"])


if __name__ == "__main__":
    unittest.main()
