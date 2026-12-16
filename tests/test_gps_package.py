"""Package import contract for the Buddy GPS namespace."""
import unittest
import buddy.gps as gps


class BuddyGPSPackageTests(unittest.TestCase):
    def test_gps_package_imports(self):
        self.assertEqual(gps.__name__, "buddy.gps")


if __name__ == "__main__":
    unittest.main()
