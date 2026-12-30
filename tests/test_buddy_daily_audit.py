from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "buddy_daily_audit.py"
SPEC = importlib.util.spec_from_file_location("buddy_daily_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class BuddyDailyAuditPathTests(unittest.TestCase):
    def test_audit_uses_the_actual_repository_and_media_studio_roots(self):
        self.assertEqual(MODULE.REPO_ROOT, REPO_ROOT)
        self.assertEqual(MODULE.PACKAGE_ROOT, REPO_ROOT / "media_studio")
        self.assertEqual(MODULE.TEST_ROOT, REPO_ROOT / "media_studio" / "tests")
        self.assertTrue(MODULE.TEST_ROOT.is_dir())


if __name__ == "__main__":
    unittest.main()
