from __future__ import annotations
import unittest
from buddy.hustler_rnd.collaboration import activate_collaboration_plan, calculate_net_distribution, create_collaboration_plan

class CollaborationPlanTests(unittest.TestCase):
    def test_buddy_gets_safe_work_and_owner_only_gets_real_human_gates(self):
        plan = create_collaboration_plan(opportunity_id="opp-1", owner_id="owner-1", tasks=[
            {"task_id": "research", "title": "Research customer demand"},
            {"task_id": "sign", "title": "Sign the customer agreement", "human_required_reason": "legal_signature_or_filing"}])
        self.assertEqual(plan["tasks"][0]["actor"], "buddy")
        self.assertEqual(plan["tasks"][1]["actor"], "user")
        self.assertEqual(plan["tasks"][1]["assigned_to"], "owner-1")
        self.assertTrue(plan["policy"]["buddy_should_complete_all_safe_preparatory_work"])

    def test_collaborator_is_used_only_for_matching_expertise_and_scopes(self):
        plan = create_collaboration_plan(opportunity_id="opp-2", owner_id="owner-1",
            collaborators=[{"participant_id": "designer-1", "expertise": ["design"], "approved_data_scopes": ["public_brand_brief"]}],
            tasks=[{"title": "Review visual design", "automation_safe": False, "required_expertise": "design",
                    "required_data_scopes": ["public_brand_brief"]}],
            scope_authorizer=lambda participant_id, scope: participant_id == "designer-1" and scope == "public_brand_brief")
        self.assertEqual(plan["tasks"][0]["actor"], "collaborator")
        self.assertEqual(plan["tasks"][0]["assigned_to"], "designer-1")

    def test_collaborator_data_scopes_require_trusted_host_authorization(self):
        with self.assertRaises(PermissionError):
            create_collaboration_plan(
                opportunity_id="opp-scope", owner_id="owner-1",
                collaborators=[{"participant_id": "partner-1", "expertise": ["design"],
                                "approved_data_scopes": ["private_customer_records"]}],
                tasks=[{"title": "Review customer workflow", "automation_safe": False,
                        "required_expertise": "design", "required_data_scopes": ["private_customer_records"]}],
            )

    def test_joint_plan_requires_exact_shares_and_every_participant_acceptance(self):
        plan = create_collaboration_plan(opportunity_id="opp-3", owner_id="owner-1",
            collaborators=[{"participant_id": "partner-1", "expertise": ["design"]}],
            tasks=[{"title": "Review the customer portal design", "automation_safe": False, "required_expertise": "design"}],
            revenue_share_bps={"owner-1": 7000, "partner-1": 3000})
        acceptances = {
            "owner-1": {"participant_id": "owner-1", "digest": plan["plan_digest"]},
            "partner-1": {"participant_id": "partner-1", "digest": plan["plan_digest"]},
        }
        with self.assertRaises(PermissionError):
            activate_collaboration_plan(plan, acceptances)
        active = activate_collaboration_plan(
            plan, acceptances,
            acceptance_verifier=lambda participant_id, digest, record, plan_record:
                record.get("participant_id") == participant_id and record.get("digest") == digest
                and plan_record.get("owner_id") == "owner-1",
        )
        self.assertEqual(active["status"], "ACTIVE_WITHIN_APPROVED_SCOPE")
        self.assertFalse(active["payment_execution"])

    def test_acceptance_for_changed_plan_is_rejected(self):
        plan = create_collaboration_plan(opportunity_id="opp-4", owner_id="owner-1", tasks=[{"title": "Research"}])
        changed = dict(plan); changed["tasks"] = []
        with self.assertRaises(ValueError):
            activate_collaboration_plan(changed, {"owner-1": plan["plan_digest"]})

    def test_unused_collaborator_is_rejected(self):
        with self.assertRaises(ValueError):
            create_collaboration_plan(
                opportunity_id="opp-unused", owner_id="owner-1",
                collaborators=[{"participant_id": "partner-1", "expertise": ["design"]}],
                tasks=[{"title": "Draft a local outline"}],
            )

    def test_reserved_buddy_id_cannot_be_used_as_human_owner(self):
        with self.assertRaises(ValueError):
            create_collaboration_plan(
                opportunity_id="opp-reserved", owner_id="Buddy",
                tasks=[{"title": "Research customer demand"}],
            )

    def test_distribution_accounts_for_refunds_and_costs_without_paying(self):
        result = calculate_net_distribution(gross_receipts_cents=10000, refunds_cents=1000,
            platform_fees_cents=300, approved_expenses_cents=700,
            revenue_share_bps={"owner": 7000, "partner": 3000})
        self.assertEqual(result["distributable_cents"], 8000)
        self.assertEqual(result["allocations_cents"], {"owner": 5600, "partner": 2400})
        self.assertFalse(result["payment_execution"])
        self.assertEqual(result["allocations_sum_cents"], 8000)

    def test_distribution_rejects_invalid_share_totals_and_negative_values(self):
        with self.assertRaises(ValueError):
            calculate_net_distribution(gross_receipts_cents=100, refunds_cents=0, platform_fees_cents=0,
                approved_expenses_cents=0, revenue_share_bps={"owner": 9999})
        with self.assertRaises(ValueError):
            calculate_net_distribution(gross_receipts_cents=-1, refunds_cents=0, platform_fees_cents=0,
                approved_expenses_cents=0, revenue_share_bps={"owner": 10000})
        with self.assertRaises(ValueError):
            calculate_net_distribution(gross_receipts_cents=100, refunds_cents=0, platform_fees_cents=0,
                approved_expenses_cents=0, revenue_share_bps={"buddy": 10000})

if __name__ == "__main__":
    unittest.main()
