import unittest
from businesses.core.canonical_taxonomy import CanonicalBusinessTaxonomy

class CanonicalBusinessTaxonomyTests(unittest.TestCase):
    def test_shared_platform_masterbot_is_not_primary_domain_owner(self):
        result = CanonicalBusinessTaxonomy().resolve_masterbot(46)
        self.assertEqual(result["owner_type"], "shared_platform_masterbot")
        self.assertFalse(result["primary_domain_owner"])

    def test_proposed_domain_crosswalk_does_not_become_approved_owner(self):
        result = CanonicalBusinessTaxonomy().resolve_domain("dreamfinance")
        self.assertEqual(result["mapping_status"], "proposed_requires_owner_review")
        self.assertIsNone(result["masterbot_id"])

    def test_unknown_masterbot_id_is_rejected(self):
        with self.assertRaises(ValueError):
            CanonicalBusinessTaxonomy().resolve_masterbot(66)

    def test_missing_onet_index_is_explicitly_unmapped(self):
        result = CanonicalBusinessTaxonomy().lookup_onet_task("49-3023", "999")
        self.assertIn(result["mapping_status"], {"onet_index_not_imported", "onet_task_not_found_or_ambiguous"})

if __name__ == "__main__":
    unittest.main()
