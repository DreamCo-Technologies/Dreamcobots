import json
import tempfile
import unittest
from pathlib import Path
from buddy_os.repository_federation.catalog import CatalogError, get_repository, list_capabilities, load_catalog, validate_catalog

class SpecialistCatalogTests(unittest.TestCase):
    def test_canonical_catalog_has_fourteen_unique_capabilities(self):
        catalog = load_catalog()
        self.assertEqual(len(catalog["repositories"]), 14)
        rows = list_capabilities()
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({row["capability_id"] for row in rows}), 14)
    def test_lookup_returns_review_state_not_false_readiness(self):
        row = get_repository("dreamco-robotics")
        self.assertEqual(row["readiness"], "review_pending")
        self.assertIn("no_credentials", row["execution_policy"])
    def test_duplicate_repository_is_rejected(self):
        payload = load_catalog()
        payload["repositories"].append(dict(payload["repositories"][0]))
        with self.assertRaises(CatalogError):
            validate_catalog(payload)
    def test_wrong_schema_is_rejected(self):
        with self.assertRaises(CatalogError):
            validate_catalog({"schema": "wrong", "repositories": []})

if __name__ == "__main__":
    unittest.main()
