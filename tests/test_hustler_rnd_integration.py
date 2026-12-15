from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from buddy.hustler_rnd.contracts import EvidenceRef, Mode, Opportunity, stable_digest
from buddy.hustler_rnd.dispatcher import BuddyHustlerAgentDispatcher, _watchtower_types
from buddy.hustler_rnd.integration import build_hustler_rnd_services
from buddy.hustler_rnd.risk_gate import RiskGate

ROOT = Path(__file__).resolve().parents[1]
OpportunityLedger = _watchtower_types()[1]


class FakeRDSynthesizer:
    def __init__(self):
        self.calls = []

    def synthesize_with_llm(self, question, findings, *, provider, model, paid_approval_id=None):
        self.calls.append((question, provider, model, paid_approval_id))
        return {
            "status": "HYPOTHESIS_ONLY",
            "hypothesis": "A preliminary cross-source hypothesis.",
            "rationale": "The supplied evidence is consistent enough to test.",
            "contradictions_or_gaps": ["Independent validation remains necessary."],
            "evidence_record_ids": ["pubmed:101", "chembl:202"],
            "next_experiments": ["Run independent computational validation."],
            "clinical_or_product_claim_authorized": False,
            "patentability_or_novelty_established": False,
        }


def _opportunity():
    return Opportunity(
        opportunity_id="rnd-integration-1",
        mode=Mode.RND_INVENTION,
        title="Cross-source research hypothesis",
        category="biomedical_research",
        problem="Evaluate a preliminary research question.",
        proposed_value="Identify a testable, evidence-linked hypothesis.",
        evidence=[
            EvidenceRef("pubmed", "101", "https://pubmed.ncbi.nlm.nih.gov/101/",
                        "2026-12-14T00:00:00Z", "a" * 64, "APPROVED_FOR_RESEARCH"),
            EvidenceRef("chembl", "202", "https://www.ebi.ac.uk/chembl/compound_report_card/CHEMBL202/",
                        "2026-12-14T00:00:00Z", "b" * 64, "APPROVED_FOR_RESEARCH"),
        ],
        findings=[
            {"source_id": "pubmed", "record_id": "101", "data_classification": "public",
             "finding": "Published literature observation."},
            {"source_id": "chembl", "record_id": "202", "data_classification": "public",
             "finding": "Context-specific assay observation."},
        ],
    )


class WatchtowerHustlerIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ledger = OpportunityLedger(Path(self.temp.name) / "watchtower.sqlite")
        self.source_catalog = json.loads((ROOT / "config/watchtower/civic-opportunity-sources.json").read_text())
        self.provider_catalog = json.loads((ROOT / "config/watchtower/opportunity-providers.json").read_text())

    def test_factory_wires_canonical_services_and_defaults_to_deny(self):
        with patch.dict(os.environ, {"YOUTUBE_QUOTA_DB": str(Path(self.temp.name) / "youtube.sqlite")}):
            services = build_hustler_rnd_services(
                ledger=self.ledger,
                source_catalog=self.source_catalog,
                provider_catalog=self.provider_catalog,
            )
        self.assertIs(services.collectors, services.bio_genomics.collectors)
        self.assertIs(services.rd_synthesizer, services.dispatcher.rd)
        self.assertIs(services.bio_genomics, services.dispatcher.bio_agent)
        self.assertFalse(services.authorization.authorize_source("pubmed", {"approved": True}))
        readiness = services.readiness()
        self.assertEqual(readiness["commercial_and_research_rights"], "DEFAULT_DENY")
        self.assertEqual(readiness["llm_finding_authorization"], "DEFAULT_DENY")
        self.assertFalse(readiness["network_requests_performed"])

    def test_factory_requires_enabled_provider_selection_and_all_host_verifiers(self):
        providers = json.loads(json.dumps(self.provider_catalog))
        for provider in providers["providers"]:
            if provider["provider_id"] == "pubmed":
                provider["enabled"] = True
        providers["user_selection"]["selected_provider_ids"] = ["pubmed"]
        with patch.dict(os.environ, {"YOUTUBE_QUOTA_DB": str(Path(self.temp.name) / "youtube-enabled.sqlite")}):
            services = build_hustler_rnd_services(
                ledger=self.ledger,
                source_catalog=self.source_catalog,
                provider_catalog=providers,
                selected_provider_ids={"pubmed"},
                approval_verifier=lambda source_id, approval: source_id == "pubmed" and approval == "signed",
                rights_verifier=lambda evidence_ref, mode: evidence_ref.rights_status == "APPROVED_FOR_RESEARCH",
                finding_authorizer=lambda finding: finding.get("data_classification") == "public",
            )
        self.assertTrue(services.authorization.authorize_source("pubmed", "signed"))
        self.assertTrue(services.authorization.verify_rights(_opportunity().evidence[0], Mode.RND_INVENTION.value))
        self.assertTrue(services.authorization.authorize_finding({
            "source_id": "pubmed", "record_id": "101", "data_classification": "public",
        }))
        self.assertEqual(services.readiness()["commercial_and_research_rights"], "HOST_VERIFIER_CONFIGURED")

    def test_paid_llm_dispatch_requires_two_approvals_before_calling_provider(self):
        fake_rd = FakeRDSynthesizer()
        dispatcher = BuddyHustlerAgentDispatcher(
            ledger=self.ledger,
            rights_verifier=lambda evidence_ref, mode: mode == Mode.RND_INVENTION.value,
            rd_synthesizer=fake_rd,
        )
        result = __import__("asyncio").run(dispatcher.dispatch_rd_with_llm(
            [_opportunity()], provider="openai", model="approved-model",
        ))
        self.assertEqual(result["results"][0]["hypothesis"]["status"], "BLOCKED_BY_RISK_GATE")
        self.assertEqual(fake_rd.calls, [])
        self.assertFalse(result["external_side_effects"])

    def test_paid_llm_dispatch_records_scoped_approval_and_external_call(self):
        fake_rd = FakeRDSynthesizer()
        action = {
            "action_type": "paid_api", "provider": "openai", "model": "approved-model",
            "opportunity_id": "rnd-integration-1", "max_tokens": 1200,
            "external_side_effects": True, "production": False,
        }
        approval = {
            "action_digest": stable_digest(action),
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "approval_id": "risk-approval-1", "signature": "signed",
        }
        dispatcher = BuddyHustlerAgentDispatcher(
            ledger=self.ledger,
            risk_gate=RiskGate(approval_verifier=lambda receipt, requested: receipt.get("signature") == "signed"),
            rights_verifier=lambda evidence_ref, mode: mode == Mode.RND_INVENTION.value,
            rd_synthesizer=fake_rd,
        )
        result = __import__("asyncio").run(dispatcher.dispatch_rd_with_llm(
            [_opportunity()], provider="openai", model="approved-model",
            approvals={"rnd-integration-1": approval},
            paid_approval_ids={"rnd-integration-1": "provider-paid-approval"},
        ))
        self.assertEqual(result["status"], "HYPOTHESES_STAGED_FOR_REVIEW")
        self.assertEqual(len(fake_rd.calls), 1)
        self.assertTrue(result["external_side_effects"])
        self.assertFalse(result["clinical_claims_authorized"])
        self.assertFalse(result["patentability_established"])

    def test_local_ollama_research_does_not_claim_external_side_effects(self):
        fake_rd = FakeRDSynthesizer()
        dispatcher = BuddyHustlerAgentDispatcher(
            ledger=self.ledger,
            rights_verifier=lambda evidence_ref, mode: mode == Mode.RND_INVENTION.value,
            rd_synthesizer=fake_rd,
        )
        result = __import__("asyncio").run(dispatcher.dispatch_rd_with_llm(
            [_opportunity()], provider="ollama", model="local-allowlisted-model",
        ))
        self.assertEqual(result["status"], "HYPOTHESES_STAGED_FOR_REVIEW")
        self.assertFalse(result["external_side_effects"])
        self.assertEqual(fake_rd.calls[0][1], "ollama")


if __name__ == "__main__":
    unittest.main()
