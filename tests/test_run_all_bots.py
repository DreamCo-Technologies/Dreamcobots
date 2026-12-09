from __future__ import annotations
import unittest
from pathlib import Path
from scripts.run_all_bots import discover, _safe_module

class RunAllBotsTests(unittest.TestCase):
    def test_reads_nested_division_json(self):
        root = Path(__file__).resolve().parents[1]
        rows = discover(root)
        self.assertEqual({row["id"] for row in rows}, {"dreamco-3d-asset-mgr", "dreamco-5s-audit-tool"})

    def test_restricts_imports_to_compiled_sandbox_bots(self):
        self.assertEqual(_safe_module("runtime/compiled_bots/3d_asset_mgr.py"),
                         "runtime.compiled_bots.3d_asset_mgr")
        with self.assertRaises(ValueError):
            _safe_module("scripts/delete_everything.py")

if __name__ == "__main__":
    unittest.main()
