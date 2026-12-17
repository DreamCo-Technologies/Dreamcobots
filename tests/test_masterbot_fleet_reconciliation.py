from __future__ import annotations
import unittest
from tools.reconcile_masterbot_fleet import build_reconciliation, render_report

TIERS = ("tier_1_ai", "tier_2_robot", "tier_3_swarm_collaboration", "tier_4_human_mandatory")

def fixtures():
    masterbots = {"canonical_count": 65, "divisions": [{"id": i, "name": "MB" + str(i)} for i in range(1, 66)]}
    x_master = [{"masterbot_id": i, "masterbot_name": "MB" + str(i), "shared_platform_service": i > 45} for i in range(1, 66)]
    x_domains = [{"domain_id": "d" + str(i), "domain_name": "D" + str(i)} for i in range(1, 56)]
    crosswalk = {"counts": {"masterbots": 65, "domain_divisions": 55, "approved_primary_domain_mappings": 45, "approved_collaborator_mappings": 10, "approved_shared_platform_services": 20, "unresolved_masterbots": 0, "unresolved_domain_divisions": 0, "domains_without_primary_owner": 10}, "masterbots": x_master, "domains": x_domains}
    domains = {"canonical_count": 55, "independent_models": True, "domains": [{"domain_id": "d" + str(i), "domain_name": "D" + str(i)} for i in range(1, 56)]}
    catalog = {"summary": {"divisions": 45, "supplemental_divisions": 10, "profiles": 1051, "supplemental_profiles": 69, "combined_routable_profiles": 1120}, "divisions": [{} for _ in range(45)], "supplemental_divisions": [{} for _ in range(10)]}
    models = {"masterbot_models": [{"model_id": "mb" + str(i), "model_status": "SPECIFIED_NOT_TRAINED"} for i in range(65)], "domain_models": [{"model_id": "dm" + str(i), "model_status": "SPECIFIED_NOT_TRAINED"} for i in range(55)]}
    assignments = {"status": "TASK_MAPPING_PENDING", "lanes": {str(i): {tier: [] for tier in TIERS} for i in range(1, 66)}}
    manifests = {i: {"masterbot_id": i, "masterbot_name": "MB" + str(i), "role_type": "shared_platform", "status": "SPEC_ONLY", "runtime": {"dispatch_enabled": False}} for i in range(46, 66)}
    mission = {"canonical_count": 65, "status": "MISSION_CONTRACTS_DEFINED_IMPLEMENTATION_AND_CERTIFICATION_PENDING", "divisions": [{"masterbot_id": i, "masterbot_name": "MB" + str(i)} for i in range(1, 66)]}
    resources = {"status": "requirements_defined_not_provisioned", "counts": {"masterbots": 65, "domain_divisions": 55, "unresolved_masterbot_mappings": 0}, "routes": [{"masterbot_id": i, "readiness_status": "requirements_defined_not_provisioned", "dataset_training_approved": False, "domain_mapping": {"unresolved": False}} for i in range(1, 66)]}
    return masterbots, crosswalk, domains, catalog, models, assignments, mission, resources, manifests

class MasterbotFleetReconciliationTests(unittest.TestCase):
    def test_distinguishes_65_masterbots_55_domains_and_20_shared_platform_services(self):
        result = build_reconciliation(*fixtures())
        self.assertEqual(result["status"], "IDENTITY_AND_CROSSWALK_RECONCILED")
        s = result["summary"]
        self.assertEqual((s["masterbot_identities"], s["primary_masterbots"], s["shared_platform_masterbots"]), (65, 45, 20))
        self.assertEqual((s["domain_divisions"], s["primary_domain_mappings"], s["collaborator_domain_mappings"]), (55, 45, 10))
        self.assertEqual((s["unresolved_masterbot_mappings"], s["unresolved_domain_mappings"]), (0, 0))
        self.assertEqual(s["shared_platform_manifests_present"], 20)
        self.assertEqual(s["independent_model_identities"], 120)
        self.assertEqual(s["trained_model_identities"], 0)

    def test_app_bots_catalog_has_45_primary_and_10_supplemental_divisions(self):
        s = build_reconciliation(*fixtures())["summary"]
        self.assertEqual((s["primary_catalog_divisions"], s["supplemental_catalog_divisions"]), (45, 10))
        self.assertEqual(s["combined_profiles"], 1120)

    def test_mission_contracts_and_resource_routes_are_not_provisioning_evidence(self):
        result = build_reconciliation(*fixtures())
        summary = result["summary"]
        self.assertEqual(summary["mission_contracts"], 65)
        self.assertEqual(summary["resource_routes"], 65)
        self.assertEqual(summary["provisioned_resource_routes"], 0)
        self.assertEqual(summary["dataset_training_approved_routes"], 0)
        self.assertEqual(result["operational_status"], "BLOCKED_TRAINING_AND_CURRICULUM_TASKS_PENDING")

    def test_task_tiers_are_not_four_bot_role_assignments(self):
        result = build_reconciliation(*fixtures())
        self.assertEqual(result["summary"]["task_assignment_lanes"], 65)
        self.assertEqual(result["summary"]["task_tier_buckets"], 260)
        self.assertEqual(result["summary"]["populated_task_tier_buckets"], 0)
        self.assertIn("not the separate four bot-role assignments", render_report(result))

    def test_missing_shared_platform_manifest_blocks_structural_reconciliation(self):
        values = list(fixtures())
        values[-1].pop(46)
        result = build_reconciliation(*values)
        self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
        self.assertEqual(result["summary"]["shared_platform_manifests_present"], 19)

    def test_unresolved_crosswalk_mapping_is_not_accepted(self):
        values = list(fixtures())
        values[1]["counts"]["unresolved_masterbots"] = 1
        with self.assertRaisesRegex(ValueError, "crosswalk does not satisfy"):
            build_reconciliation(*values)

    def test_crosswalk_name_mismatch_is_rejected(self):
        values = list(fixtures())
        values[1]["masterbots"][0]["masterbot_name"] = "WrongName"
        with self.assertRaisesRegex(ValueError, "names must match"):
            build_reconciliation(*values)

if __name__ == "__main__":
    unittest.main()
