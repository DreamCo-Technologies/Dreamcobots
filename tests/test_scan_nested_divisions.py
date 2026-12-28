from __future__ import annotations
import unittest
from pathlib import Path
from scripts.scan_nested_divisions import scan

class ScanNestedDivisionsTests(unittest.TestCase):
    def test_checked_in_nested_manifest_is_valid(self):
        root = Path(__file__).resolve().parents[1]
        code, report = scan(root)
        self.assertEqual(code, 0, report["errors"])
        self.assertEqual(report["bot_count"], 2)
        self.assertEqual(report["unique_ids"], 2)

if __name__ == "__main__":
    unittest.main()
