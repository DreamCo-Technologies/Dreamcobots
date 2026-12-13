"""Package import contract for the Buddy GPS ledger namespace."""
import unittest


class BuddyGPSPackageTests(unittest.TestCase):
    def test_gps_package_imports_ledger(self):
        from buddy.gps import BuddyGPSLedger
        self.assertTrue(callable(BuddyGPSLedger))


if __name__ == "__main__":
    unittest.main()
