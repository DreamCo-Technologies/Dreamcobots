from __future__ import annotations
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core.local_buddy import LocalBuddy

class LocalBuddyTests(unittest.TestCase):
    def test_local_json_round_trip_and_path_confinement(self):
        with tempfile.TemporaryDirectory() as temp:
            buddy = LocalBuddy(workspace_dir=temp)
            buddy.write_local_json("state/a.json", {"ready": True})
            self.assertEqual(buddy.read_local_json("state/a.json"), {"ready": True})
            with self.assertRaises(ValueError):
                buddy.read_local_json("../outside.json")

    def test_remote_ollama_endpoint_is_rejected(self):
        with self.assertRaises(ValueError):
            LocalBuddy(ollama_url="http://example.com:11434")

    def test_offline_mode_does_not_probe_ollama_without_explicit_opt_in(self):
        with patch.dict(os.environ, {"OFFLINE_MODE": "1", "OFFLINE_ALLOW_OLLAMA": "0"}):
            buddy = LocalBuddy()
            self.assertFalse(buddy.is_ollama_available())

if __name__ == "__main__":
    unittest.main()
