import unittest

from scripts.execute_production_closure import audit_curriculum


class ProductionClosureAuditTests(unittest.TestCase):
    def test_curriculum_audit_checks_all_55_domains_and_65_masterbots(self):
        result = audit_curriculum()
        self.assertEqual(result.workstream, "1_curriculum_and_bootcamp_completion")
        self.assertEqual(result.status, "PASS")
        self.assertEqual(result.items_checked, 121)
        self.assertEqual(result.items_passed, 121)
        self.assertEqual(result.details["domain_profiles"], 55)
        self.assertEqual(result.details["masterbot_lanes"], 65)
        self.assertTrue(result.details["approved_crosswalk"])
        self.assertEqual(result.details["unresolved_domain_mappings"], 0)
        self.assertEqual(result.details["unresolved_masterbot_mappings"], 0)


if __name__ == "__main__":
    unittest.main()
