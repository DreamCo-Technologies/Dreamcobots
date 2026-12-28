from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path

from tools.build_masterbot_role_assignments import build_assignments, render_report
from buddy.learning.masterbot_role_assignments import (
    RoleAssignmentError, list_masterbot_roles, resolve_role_assignment, validate_assignment_registry,
)

ROLES = [{"role_id": "AI_LEAD"}, {"role_id": "ROBOT_LEAD"}, {"role_id": "HUMAN_LEAD"}, {"role_id": "COLLABORATIVE"}]

def fixtures():
    registry = {"canonical_count": 65, "divisions": [{"id": i, "name": "MB" + str(i)} for i in range(1, 66)]}
    models = {"masterbot_models": [{"masterbot_id": i, "masterbot_name": "MB" + str(i), "model_id": "model/" + str(i), "model_status": "SPECIFIED_NOT_TRAINED"} for i in range(1, 66)]}
    crosswalk = {
        "counts": {
            "masterbots": 65, "domain_divisions": 55,
            "approved_primary_domain_mappings": 45,
            "approved_collaborator_mappings": 10,
            "approved_shared_platform_services": 20,
            "unresolved_masterbots": 0, "unresolved_domain_divisions": 0,
        },
        "masterbots": [
            {
                "masterbot_id": i, "masterbot_name": "MB" + str(i),
                "primary_domain_id": "domain/" + str(i) if i <= 45 else None,
                "mapping_status": "approved_primary_domain_owner" if i <= 45 else "approved_shared_platform_service",
                "collaborator_domain_ids": (
                    ["collaborator/" + str(i), "collaborator/9-extra"] if i == 9
                    else ["collaborator/" + str(i)] if 1 <= i <= 8 else []
                ),
                "shared_platform_service": i > 45,
                "available_to_all_domain_divisions": i > 45,
                "review_required": False,
            }
            for i in range(1, 66)
        ],
    }
    contracts = {"version": "1.0.0", "roles": ROLES}
    return registry, models, crosswalk, contracts

class MasterbotRoleAssignmentTests(unittest.TestCase):
    def test_builds_260_unique_role_slots_for_65_masterbots(self):
        payload = build_assignments(*fixtures())
        self.assertEqual(payload["summary"]["role_assignments"], 260)
        self.assertEqual(payload["summary"]["role_counts"], {r["role_id"]: 65 for r in ROLES})
        self.assertEqual(len({x["assignment_id"] for x in payload["assignments"]}), 260)
        self.assertEqual(len({x["masterbot_model_id"] for x in payload["assignments"]}), 65)

    def test_each_masterbot_has_four_roles_and_shared_services_are_included(self):
        payload = build_assignments(*fixtures())
        for mid in range(1, 66):
            rows = [x for x in payload["assignments"] if x["masterbot_id"] == mid]
            self.assertEqual({x["role_id"] for x in rows}, {r["role_id"] for r in ROLES})
            self.assertEqual(len(rows), 4)
        self.assertEqual(sum(x["mapping"]["shared_platform_service"] for x in payload["assignments"]), 80)
        self.assertEqual(sum(len(x["mapping"]["collaborator_domain_ids"]) for x in payload["assignments"]), 40)

    def test_assignments_are_configured_but_never_dispatch_untrained_models(self):
        payload = build_assignments(*fixtures())
        self.assertEqual(payload["status"], "ASSIGNMENTS_CONFIGURED_EXECUTION_BLOCKED")
        self.assertEqual(payload["summary"]["trained_masterbots"], 0)
        self.assertEqual(payload["summary"]["runtime_dispatch_enabled"], 0)
        self.assertTrue(all(x["execution_status"] == "BLOCKED_MODEL_NOT_TRAINED" for x in payload["assignments"]))

    def test_read_only_resolver_lists_roles_and_refuses_execution(self):
        payload = build_assignments(*fixtures())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "assignments.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(len(list_masterbot_roles(1, path)), 4)
            self.assertEqual(resolve_role_assignment("MASTERBOT-001::AI_LEAD", path=path)["role_id"], "AI_LEAD")
            with self.assertRaisesRegex(PermissionError, "execution is blocked"):
                resolve_role_assignment("MASTERBOT-001::AI_LEAD", require_execution=True, path=path)

    def test_runtime_dispatch_cannot_be_enabled_by_editing_snapshot(self):
        payload = build_assignments(*fixtures())
        payload["assignments"][0]["runtime_dispatch_enabled"] = True
        with self.assertRaisesRegex(RoleAssignmentError, "cannot enable"):
            validate_assignment_registry(payload)

    def test_report_does_not_claim_production_readiness(self):
        report = render_report(build_assignments(*fixtures()))
        self.assertIn("Configured role assignments: 260", report)
        self.assertIn("Execution is intentionally blocked", report)
        self.assertIn("production-ready behavior", report)



    def test_rejects_crosswalk_rows_that_disagree_with_summary_counts(self):
        registry, models, crosswalk, contracts = fixtures()
        crosswalk["masterbots"][0]["collaborator_domain_ids"] = []
        with self.assertRaisesRegex(ValueError, "crosswalk rows must prove"):
            build_assignments(registry, models, crosswalk, contracts)

    def test_rejects_duplicate_model_identity_rows(self):
        registry, models, crosswalk, contracts = fixtures()
        models["masterbot_models"][1]["masterbot_id"] = 1
        with self.assertRaisesRegex(ValueError, "each MasterBot ID exactly once"):
            build_assignments(registry, models, crosswalk, contracts)

    def test_trained_status_alone_never_enables_execution(self):
        registry, models, crosswalk, contracts = fixtures()
        models["masterbot_models"][0]["model_status"] = "TRAINED"
        payload = build_assignments(registry, models, crosswalk, contracts)
        row = payload["assignments"][0]
        self.assertEqual(row["execution_status"], "BLOCKED_RUNTIME_AND_SANDBOX_EVIDENCE_MISSING")
        self.assertFalse(row["runtime_dispatch_enabled"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "assignments.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "execution is blocked"):
                resolve_role_assignment(row["assignment_id"], require_execution=True, path=path)

    def test_resolver_rejects_malformed_assignment_rows(self):
        payload = build_assignments(*fixtures())
        payload["assignments"][0] = None
        with self.assertRaisesRegex(RoleAssignmentError, "every role assignment must be an object"):
            validate_assignment_registry(payload)

if __name__ == "__main__":
    unittest.main()


    def test_builder_rejects_unapproved_mapping_status_and_duplicate_domain_ids(self):
        registry, models, crosswalk, contracts = fixtures()
        crosswalk["masterbots"][0]["mapping_status"] = "pending_review"
        with self.assertRaisesRegex(ValueError, "approved primary-owner status"):
            build_assignments(registry, models, crosswalk, contracts)
        registry, models, crosswalk, contracts = fixtures()
        crosswalk["masterbots"][1]["primary_domain_id"] = crosswalk["masterbots"][0]["primary_domain_id"]
        with self.assertRaisesRegex(ValueError, "45 primary domain mappings"):
            build_assignments(registry, models, crosswalk, contracts)

    def test_builder_rejects_model_name_or_status_mismatch(self):
        registry, models, crosswalk, contracts = fixtures()
        models["masterbot_models"][0]["masterbot_name"] = "WrongName"
        with self.assertRaisesRegex(ValueError, "model name does not match"):
            build_assignments(registry, models, crosswalk, contracts)
        registry, models, crosswalk, contracts = fixtures()
        models["masterbot_models"][0].pop("model_status")
        with self.assertRaisesRegex(ValueError, "explicit lifecycle status"):
            build_assignments(registry, models, crosswalk, contracts)

    def test_resolver_rejects_shared_model_ids_and_summary_drift(self):
        payload = build_assignments(*fixtures())
        for row in payload["assignments"]:
            if row["masterbot_id"] == 2:
                row["masterbot_model_id"] = payload["assignments"][0]["masterbot_model_id"]
        with self.assertRaisesRegex(RoleAssignmentError, "independent model identity"):
            validate_assignment_registry(payload)
        payload = build_assignments(*fixtures())
        payload["summary"]["role_assignments"] = 259
        with self.assertRaisesRegex(RoleAssignmentError, "summary does not match"):
            validate_assignment_registry(payload)


    def test_resolver_rejects_mapping_drift_across_roles_and_shared_flag_mismatch(self):
        payload = build_assignments(*fixtures())
        payload["assignments"][1]["mapping"]["primary_domain_id"] = "different-domain"
        with self.assertRaisesRegex(RoleAssignmentError, "share one canonical mapping"):
            validate_assignment_registry(payload)
        payload = build_assignments(*fixtures())
        payload["assignments"][0]["mapping"]["available_to_all_domain_divisions"] = True
        with self.assertRaisesRegex(RoleAssignmentError, "availability must match"):
            validate_assignment_registry(payload)
