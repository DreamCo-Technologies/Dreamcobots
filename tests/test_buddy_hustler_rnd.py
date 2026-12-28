from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from buddy.hustler_rnd.agents import BuilderAgent, RDSynthesizer, ScoutAgent
from buddy.hustler_rnd.contracts import EvidenceRef, Mode, Opportunity, WorkStatus, stable_digest
from buddy.hustler_rnd.dispatcher import BuddyHustlerAgentDispatcher, _watchtower_types
OpportunityLedger = _watchtower_types()[1]
from buddy.hustler_rnd.risk_gate import RiskGate


class HustlerRndTests(unittest.TestCase):
    def opportunity(self, mode=Mode.AUTONOMOUS_REVENUE, rights="VERIFIED"):
        return Opportunity(
            title="Automated invoice reconciliation for small contractors",
            mode=mode,
            problem="Owners manually reconcile invoices across systems.",
            proposed_value="Reduce reconciliation time with an auditable workflow.",
            evidence=[EvidenceRef("customer_interview", "int-001", "https://example.invalid/int-001",
                                  "2026-12-14T00:00:00Z", "a" * 64, rights)],
            demand_score=0.8, feasibility_score=0.7, novelty_score=0.4,
        )

    def test_curriculum_defines_buddy_first_owner_and_team_revenue_modes(self):
        curriculum = __import__("json").loads(Path("config/buddy_hustler_curriculum.json").read_text(encoding="utf-8"))
        arrangements = {row["id"] for row in curriculum["operating_modes"][0]["execution_arrangements"]}
        self.assertEqual(arrangements, {"buddy_led", "owner_assisted", "multi_user_collaboration"})
        self.assertTrue(curriculum["policy"]["buddy_first_execution_required"])
        self.assertTrue(curriculum["policy"]["cross_user_data_access_denied_by_default"])
        self.assertTrue(curriculum["policy"]["no_automatic_payouts"])

    def test_scout_requires_rights_verified_evidence(self):
        item = ScoutAgent().score(self.opportunity(rights="REVIEW_REQUIRED"))
        self.assertEqual(item.status, WorkStatus.NEEDS_EVIDENCE)
        self.assertLessEqual(item.confidence, 1.0)
        self.assertEqual(ScoutAgent().score(self.opportunity(rights="VERIFIED")).status, WorkStatus.NEEDS_EVIDENCE)

    def test_builder_stages_only_after_evidence(self):
        item = self.opportunity()
        spec = BuilderAgent().build_spec(item)
        self.assertEqual(spec["status"], "BLOCKED")
        item = ScoutAgent(rights_verifier=lambda evidence_ref, mode: True).score(item)
        spec = BuilderAgent().build_spec(item)
        self.assertEqual(spec["status"], "STAGED_NOT_DEPLOYED")
        self.assertFalse(spec["external_side_effects"])

    def test_gate_requires_verified_scoped_approval(self):
        action = {"action_type": "brokerage_trade", "ticker": "ABC", "quantity": 1}
        gate = RiskGate()
        pending = gate.evaluate(action)
        self.assertEqual(pending.status, "AWAITING_HUMAN_APPROVAL")
        approval = {"approval_id": "approval-1", "action_digest": stable_digest(action),
                    "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
        self.assertFalse(gate.evaluate(action, approval).allowed)
        verified_gate = RiskGate(lambda record, proposed: record["approval_id"] == "approval-1")
        self.assertTrue(verified_gate.evaluate(action, approval).allowed)
        self.assertFalse(verified_gate.evaluate({**action, "quantity": 2}, approval).allowed)

    def test_unknown_external_action_is_blocked_by_default(self):
        result = RiskGate().evaluate({"action_type": "delete_customer_database"})
        self.assertEqual(result.status, "BLOCKED")
        self.assertEqual(result.reason, "unknown_action_type_fails_closed")

    def test_research_only_rights_do_not_unlock_commercial_builder(self):
        item = self.opportunity(rights="APPROVED_FOR_RESEARCH")
        item.mode = Mode.AUTONOMOUS_REVENUE
        scored = ScoutAgent().score(item)
        self.assertEqual(scored.status, WorkStatus.NEEDS_EVIDENCE)

    def test_sandbox_label_cannot_authorize_external_effects(self):
        result = RiskGate().evaluate({"action_type": "local_analysis", "external_side_effects": True})
        self.assertFalse(result.allowed)
        self.assertEqual(result.status, "BLOCKED")

    def test_prohibited_medical_action_is_blocked(self):
        result = RiskGate().evaluate({"action_type": "autonomous_diagnosis"})
        self.assertEqual(result.status, "BLOCKED")

    def test_rd_synthesizer_marks_hypothesis_only(self):
        result = RDSynthesizer().synthesize("Does pathway X correlate with outcome Y?", [
            {"source_id": "pubmed", "record_id": "1", "finding": "association observed"},
            {"source_id": "chembl", "record_id": "2", "finding": "activity reported"},
        ])
        self.assertEqual(result["status"], "HYPOTHESIS_ONLY")
        self.assertFalse(result["clinical_or_product_claim_authorized"])
        self.assertFalse(result["patentability_or_novelty_established"])

    def test_llm_research_synthesis_requires_host_authorized_public_findings(self):
        findings = [
            {"source_id": "pubmed", "record_id": "1", "data_classification": "public", "finding": "Finding A"},
            {"source_id": "chembl", "record_id": "2", "data_classification": "public", "finding": "Finding B"},
        ]
        with self.assertRaises(PermissionError):
            RDSynthesizer().synthesize_with_llm(
                "Research question", findings, provider="ollama", model="local-test"
            )

    def test_opportunity_rejects_duplicate_or_credential_bearing_evidence(self):
        item = self.opportunity()
        item.evidence.append(item.evidence[0])
        with self.assertRaises(ValueError):
            item.validate()
        item = self.opportunity()
        item.evidence = [EvidenceRef("pubmed", "1", "https://pubmed.ncbi.nlm.nih.gov/1/?api_key=secret",
                                     "2026-12-14T00:00:00Z", "a" * 64, "VERIFIED")]
        with self.assertRaises(ValueError):
            item.validate()

    def test_opportunity_rejects_nonfinite_economic_inputs(self):
        item = self.opportunity()
        item.economics = {"price": float("nan")}
        with self.assertRaises(ValueError):
            item.validate()

    def test_dispatcher_records_revenue_plan_in_canonical_watchtower_ledger(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger = OpportunityLedger(Path(temp) / "watchtower.db")
            dispatcher = BuddyHustlerAgentDispatcher(ledger)
            item = self.opportunity()
            result = __import__("asyncio").run(dispatcher.dispatch_revenue([item]))
            self.assertEqual(result["status"], "STAGED_WITH_EVIDENCE_GAPS")
            self.assertTrue(result["results"][0]["risk_review"]["allowed"])
            self.assertEqual(result["canonical_ledger"], "stages/09_watchtower/opportunity_engine.py")
            self.assertFalse(result["external_side_effects"])
            receipts = ledger.list_receipts("hustles")
            self.assertEqual(len(receipts), 1)
            self.assertEqual(receipts[0]["payload"]["payload"]["opportunity_id"], item.opportunity_id)

    def test_commerce_dispatch_defaults_to_evidence_gap_without_host_rights_verifier(self):
        with tempfile.TemporaryDirectory() as temp:
            dispatcher = BuddyHustlerAgentDispatcher(OpportunityLedger(Path(temp) / "watchtower.db"))
            item = self.opportunity()
            item.category = "commerce"
            result = __import__("asyncio").run(dispatcher.dispatch_commerce([item]))
            self.assertEqual(result["status"], "STAGED_WITH_EVIDENCE_GAPS")
            self.assertEqual(result["results"][0]["shopping_record"]["status"], "NEEDS_EVIDENCE")

    def test_commerce_dispatch_stages_local_product_draft_in_watchtower_shopping_lane(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger = OpportunityLedger(Path(temp) / "watchtower.db")
            dispatcher = BuddyHustlerAgentDispatcher(ledger, rights_verifier=lambda evidence_ref, mode: True)
            item = self.opportunity()
            item.category = "commerce"
            item.economics = {"price_hypothesis": "$19/month"}
            result = __import__("asyncio").run(dispatcher.dispatch_commerce([item]))
            self.assertEqual(result["status"], "LOCAL_DRAFTS_STAGED")
            self.assertFalse(result["shopify_api_write_performed"])
            receipts = ledger.list_receipts("shopping")
            self.assertEqual(len(receipts), 1)
            self.assertEqual(receipts[0]["payload"]["payload"]["status"], "LOCAL_DRAFT_NOT_PUBLISHED")

    def test_dispatcher_rejects_cross_mode_opportunities(self):
        with tempfile.TemporaryDirectory() as temp:
            dispatcher = BuddyHustlerAgentDispatcher(OpportunityLedger(Path(temp) / "watchtower.db"))
            with self.assertRaises(ValueError):
                __import__("asyncio").run(dispatcher.dispatch_rd([self.opportunity(Mode.AUTONOMOUS_REVENUE)]))

    def test_rd_dispatch_requires_source_bound_findings(self):
        with tempfile.TemporaryDirectory() as temp:
            dispatcher = BuddyHustlerAgentDispatcher(OpportunityLedger(Path(temp) / "watchtower.db"))
            item = self.opportunity(Mode.RND_INVENTION)
            item.findings = [
                {"source_id": "pubmed", "record_id": "1", "finding": "Finding A"},
                {"source_id": "chembl", "record_id": "2", "finding": "Finding B"},
            ]
            result = __import__("asyncio").run(dispatcher.dispatch_rd([item]))
            self.assertEqual(result["status"], "STAGED_WITH_EVIDENCE_GAPS")
            self.assertEqual(result["results"][0]["hypothesis"]["status"], "NEEDS_EVIDENCE")

    def test_rd_dispatch_rejects_two_records_from_the_same_source(self):
        with tempfile.TemporaryDirectory() as temp:
            dispatcher = BuddyHustlerAgentDispatcher(OpportunityLedger(Path(temp) / "watchtower.db"))
            item = self.opportunity(Mode.RND_INVENTION)
            item.evidence = [
                EvidenceRef("pubmed", "1", "https://pubmed.ncbi.nlm.nih.gov/1/", "2026-12-14T00:00:00Z", "a" * 64),
                EvidenceRef("pubmed", "2", "https://pubmed.ncbi.nlm.nih.gov/2/", "2026-12-14T00:00:00Z", "b" * 64),
            ]
            item.findings = [
                {"source_id": "pubmed", "record_id": "1", "finding": "Finding A"},
                {"source_id": "pubmed", "record_id": "2", "finding": "Finding B"},
            ]
            result = __import__("asyncio").run(dispatcher.dispatch_rd([item]))
            self.assertEqual(result["results"][0]["hypothesis"]["status"], "NEEDS_EVIDENCE")

    def test_rd_dispatch_defaults_to_evidence_gap_without_host_rights_verifier(self):
        with tempfile.TemporaryDirectory() as temp:
            dispatcher = BuddyHustlerAgentDispatcher(OpportunityLedger(Path(temp) / "watchtower.db"))
            item = self.opportunity(Mode.RND_INVENTION)
            item.evidence = [
                EvidenceRef("pubmed", "1", "https://pubmed.ncbi.nlm.nih.gov/1/", "2026-12-14T00:00:00Z", "a" * 64, "APPROVED_FOR_RESEARCH"),
                EvidenceRef("chembl", "2", "https://www.ebi.ac.uk/chembl/compound_report_card/CHEMBL2/", "2026-12-14T00:00:00Z", "b" * 64, "APPROVED_FOR_RESEARCH"),
            ]
            item.findings = [
                {"source_id": "pubmed", "record_id": "1", "finding": "Finding A"},
                {"source_id": "chembl", "record_id": "2", "finding": "Finding B"},
            ]
            result = __import__("asyncio").run(dispatcher.dispatch_rd([item]))
            self.assertEqual(result["results"][0]["hypothesis"]["status"], "NEEDS_EVIDENCE")

    def test_rd_dispatch_stages_hypothesis_only_with_matching_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            dispatcher = BuddyHustlerAgentDispatcher(
                OpportunityLedger(Path(temp) / "watchtower.db"),
                rights_verifier=lambda evidence_ref, mode: mode == Mode.RND_INVENTION.value,
            )
            item = self.opportunity(Mode.RND_INVENTION)
            item.evidence = [
                EvidenceRef("pubmed", "1", "https://pubmed.ncbi.nlm.nih.gov/1/", "2026-12-14T00:00:00Z", "a" * 64, "APPROVED_FOR_RESEARCH"),
                EvidenceRef("chembl", "2", "https://www.ebi.ac.uk/chembl/compound_report_card/CHEMBL2/", "2026-12-14T00:00:00Z", "b" * 64, "APPROVED_FOR_RESEARCH"),
            ]
            item.findings = [
                {"source_id": "pubmed", "record_id": "1", "finding": "Finding A"},
                {"source_id": "chembl", "record_id": "2", "finding": "Finding B"},
            ]
            result = __import__("asyncio").run(dispatcher.dispatch_rd([item]))
            self.assertEqual(result["status"], "HYPOTHESES_STAGED_FOR_REVIEW")
            self.assertEqual(result["results"][0]["hypothesis"]["status"], "HYPOTHESIS_ONLY")
            self.assertFalse(result["clinical_claims_authorized"])


if __name__ == "__main__":
    unittest.main()
