"""Package import contract for Buddy hustle modules."""
import unittest
import buddy.hustles as hustles


class BuddyHustlesPackageTests(unittest.TestCase):
    def test_hustles_package_imports(self):
        self.assertEqual(hustles.__name__, "buddy.hustles")


if __name__ == "__main__":
    unittest.main()
