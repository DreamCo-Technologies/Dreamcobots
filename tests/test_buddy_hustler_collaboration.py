from __future__ import annotations
import unittest
import tempfile
from pathlib import Path
from buddy.hustler_rnd.collaboration import activate_collaboration_plan, calculate_net_distribution, create_collaboration_plan
from buddy.hustler_rnd.dispatcher import BuddyHustlerAgentDispatcher, _watchtower_types
OpportunityLedger = _watchtower_types()[1]

def _acceptances(plan):
    return [{"participant_id": person["participant_id"], "plan_digest": plan["plan_digest"], "signature": "test-signed"}
            for person in plan["participants"]]

def _consent_verifier(receipt, participant_id, digest):
    return receipt.get("signature") == "test-signed" and receipt.get("participant_id") == participant_id and receipt.get("plan_digest") == digest

def _agreement_verifier(reference, digest, participant_ids):
    return reference == "signed-agreement-1" and len(digest) == 64 and len(participant_ids) >= 1

class CollaborationPlanTests(unittest.TestCase):
    def test_buddy_gets_safe_work_and_owner_only_gets_real_human_gates(self):
        plan = create_collaboration_plan(opportunity_id="opp-1", owner_id="owner-1", tasks=[
            {"task_id": "research", "title": "Research customer demand"},
            {"task_id": "sign", "title": "Sign the customer agreement", "human_required_reason": "legal_signature_or_filing"}])
        self.assertEqual(plan["tasks"][0]["actor"], "buddy")
        self.assertEqual(plan["tasks"][1]["actor"], "user")
        self.assertEqual(plan["tasks"][1]["assigned_to"], "owner-1")
        self.assertTrue(plan["policy"]["buddy_should_complete_all_safe_preparatory_work"])

    def test_collaborator_requires_host_verified_identity_expertise_and_scope(self):
        person = {"participant_id": "designer-1", "expertise": ["design"], "requested_data_scopes": ["public_brand_brief"]}
        plan = create_collaboration_plan(opportunity_id="opp-2", owner_id="owner-1",
            collaborators=[person], participant_verifier=lambda row: row["participant_id"] == "designer-1",
            scope_verifier=lambda participant_id, scope: participant_id == "designer-1" and scope == "public_brand_brief",
            tasks=[{"title": "Review visual design", "automation_safe": False, "required_expertise": "design",
                    "required_data_scopes": ["public_brand_brief"]}])
        self.assertEqual(plan["tasks"][0]["actor"], "collaborator")
        self.assertEqual(plan["tasks"][0]["assigned_to"], "designer-1")

    def test_unverified_collaborator_cannot_receive_assignment_or_data_scope(self):
        plan = create_collaboration_plan(opportunity_id="opp-2b", owner_id="owner-1",
            collaborators=[{"participant_id": "partner-1", "expertise": ["design"],
                            "requested_data_scopes": ["private_customer_data"]}],
            tasks=[{"title": "Review customer designs", "automation_safe": False,
                    "required_expertise": "design", "required_data_scopes": ["private_customer_data"]}])
        self.assertEqual(plan["tasks"][0]["actor"], "user")
        self.assertEqual(plan["participants"][1]["data_scopes"], [])
        self.assertFalse(plan["participants"][1]["host_identity_verified"])

    def test_joint_plan_requires_host_verified_acceptances_and_written_agreement(self):
        plan = create_collaboration_plan(opportunity_id="opp-3", owner_id="owner-1",
            collaborators=[{"participant_id": "partner-1"}], participant_verifier=lambda row: row["participant_id"] == "partner-1",
            tasks=[{"title": "Build a customer portal"}], revenue_share_bps={"owner-1": 7000, "partner-1": 3000})
        with self.assertRaises(PermissionError):
            activate_collaboration_plan(plan, _acceptances(plan))
        active = activate_collaboration_plan(plan, _acceptances(plan), consent_verifier=_consent_verifier,
            agreement_reference="signed-agreement-1", agreement_verifier=_agreement_verifier)
        self.assertEqual(active["status"], "ACTIVE_WITHIN_APPROVED_SCOPE")
        self.assertFalse(active["payment_execution"])

    def test_acceptance_for_changed_plan_is_rejected(self):
        plan = create_collaboration_plan(opportunity_id="opp-4", owner_id="owner-1", tasks=[{"title": "Research"}])
        changed = dict(plan); changed["tasks"] = []
        with self.assertRaises(ValueError):
            activate_collaboration_plan(changed, _acceptances(plan), consent_verifier=_consent_verifier,
                agreement_reference="signed-agreement-1", agreement_verifier=_agreement_verifier)

    def test_missing_participant_signature_is_rejected(self):
        plan = create_collaboration_plan(opportunity_id="opp-5", owner_id="owner-1", tasks=[{"title": "Research"}])
        receipts = _acceptances(plan)
        receipts[0]["signature"] = "unsigned"
        with self.assertRaises(PermissionError):
            activate_collaboration_plan(plan, receipts, consent_verifier=_consent_verifier,
                agreement_reference="signed-agreement-1", agreement_verifier=_agreement_verifier)

    def test_dispatcher_requires_host_verifiers_to_activate_team_collaboration(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger = OpportunityLedger(Path(temp) / "watchtower.db")
            unconfigured = BuddyHustlerAgentDispatcher(ledger)
            plan = unconfigured.create_collaboration_plan(
                opportunity_id="opp-dispatch", owner_id="owner-1",
                collaborators=[{"participant_id": "partner-1"}],
                tasks=[{"title": "Prepare a joint service"}],
                revenue_share_bps={"owner-1": 6000, "partner-1": 4000},
            )
            with self.assertRaises(PermissionError):
                unconfigured.activate_collaboration_plan(
                    plan, _acceptances(plan), agreement_reference="signed-agreement-1",
                )
            configured = BuddyHustlerAgentDispatcher(
                ledger,
                collaboration_participant_verifier=lambda row: row["participant_id"] == "partner-1",
                collaboration_consent_verifier=_consent_verifier,
                collaboration_agreement_verifier=_agreement_verifier,
            )
            verified_plan = configured.create_collaboration_plan(
                opportunity_id="opp-dispatch-2", owner_id="owner-1",
                collaborators=[{"participant_id": "partner-1"}],
                tasks=[{"title": "Prepare a joint service"}],
                revenue_share_bps={"owner-1": 6000, "partner-1": 4000},
            )
            active = configured.activate_collaboration_plan(
                verified_plan, _acceptances(verified_plan), agreement_reference="signed-agreement-1",
            )
            self.assertEqual(active["status"], "ACTIVE_WITHIN_APPROVED_SCOPE")
            self.assertFalse(active["payment_execution"])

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

if __name__ == "__main__":
    unittest.main()
