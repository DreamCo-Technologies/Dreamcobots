from __future__ import annotations

import unittest

from tools.validate_governed_capability_registry import validate


class GovernedCapabilityRegistryTests(unittest.TestCase):
    def test_registry_is_schema_valid_and_bound_to_canonical_runtime(self):
        self.assertEqual(validate(), [])


if __name__ == "__main__":
    unittest.main()
