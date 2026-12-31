from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import buddy_scan_hubs as scanner


class BuddyScanHubsTest(unittest.TestCase):
    def test_writes_packages_for_actual_topics_without_remote_claims(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "packs"
            report = Path(temp) / "report.md"
            with (
                patch.object(scanner, "OUT", out),
                patch.object(scanner, "REPORT", report),
            ):
                self.assertEqual(scanner.main(), 0)
            index = json.loads((out / "index.json").read_text())
            self.assertGreaterEqual(index["package_count"], 12)
            self.assertGreater(index["bot_count"], 0)
            self.assertEqual(index["assigned_bot_count"], index["bot_count"])
            self.assertEqual(index["unassigned_bot_count"], 0)
            self.assertEqual(index["hub_metadata_fetched_count"], 0)
            self.assertFalse(index["automatic_download"])
            self.assertFalse(index["covers_entire_internet"])
            self.assertFalse(index["training_eligible"])
            packs = [json.loads(p.read_text()) for p in out.glob("*/package.json")]
            self.assertEqual(sum(p["bot_count"] for p in packs), index["bot_count"])
            exported = [b["slug"] for p in packs for b in p["bots"]]
            self.assertEqual(len(exported), len(set(exported)))
            self.assertEqual(
                len(exported) + index["omitted_bot_count"], index["bot_count"]
            )
            self.assertTrue(
                all(
                    not p["hubs_scanned"] and not p["remote_metadata_fetched"]
                    for p in packs
                )
            )
            self.assertTrue(
                all(
                    not p["training_eligible"] and not p["weights_trained"]
                    for p in packs
                )
            )
            self.assertGreater(
                next(
                    p["bot_count"]
                    for p in packs
                    if p["topic"] == "coding_and_software_engineering"
                ),
                0,
            )

    def test_canonical_topics(self):
        self.assertEqual(
            scanner.infer_topic("debug app"), "coding_and_software_engineering"
        )
        self.assertEqual(
            scanner.infer_topic("translate text"), "translation_and_multilingual"
        )
        self.assertEqual(scanner.infer_topic("generic"), "text_generation_and_chat")

    def test_duplicate_bot_ids_rejected_before_export(self):
        row = {"slug": "bot", "division": "x", "topic": "text_generation_and_chat"}
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "packs"
            with (
                patch.object(scanner, "OUT", out),
                patch.object(scanner, "bot_rows", return_value=[row, row]),
            ):
                with self.assertRaisesRegex(ValueError, "Duplicate bot"):
                    scanner.main()
                self.assertFalse(out.exists())

    def test_unconfigured_topic_remains_unassigned(self):
        row = {"slug": "bot", "division": "x", "topic": "unknown"}
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "packs"
            report = Path(temp) / "report.md"
            with (
                patch.object(scanner, "OUT", out),
                patch.object(scanner, "REPORT", report),
                patch.object(scanner, "bot_rows", return_value=[row]),
            ):
                scanner.main()
            index = json.loads((out / "index.json").read_text())
            self.assertEqual(index["assigned_bot_count"], 0)
            self.assertEqual(index["unassigned_bot_count"], 1)


if __name__ == "__main__":
    unittest.main()
