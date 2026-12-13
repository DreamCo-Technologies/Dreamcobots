"""Package import contract for Buddy hustle modules."""
import unittest


class BuddyHustlesPackageTests(unittest.TestCase):
    def test_hustles_package_imports_underwriting_engine(self):
        from buddy.hustles import ContractFlippingEngine
        self.assertTrue(callable(ContractFlippingEngine))


if __name__ == "__main__":
    unittest.main()
