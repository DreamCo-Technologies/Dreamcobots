from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from buddy.hustler_rnd.contracts import EvidenceRef, Mode
from buddy.hustler_rnd.watchtower_authorization import WatchtowerAuthorizationBridge

ROOT = Path(__file__).resolve().parents[1]


class WatchtowerAuthorizationBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger_path = Path(self.tmp.name) / "watchtower.sqlite"
        self.source_catalog = json.loads((ROOT / "config/watchtower/civic-opportunity-sources.json").read_text())
        self.provider_catalog = json.loads((ROOT / "config/watchtower/opportunity-providers.json").read_text())

    def ledger(self):
        from buddy.hustler_rnd.dispatcher import _watchtower_types
        return _watchtower_types()["OpportunityLedger"](self.ledger_path)

    def test_default_configuration_denies_source_rights_and_llm_findings(self):
        bridge = WatchtowerAuthorizationBridge(
            source_catalog=self.source_catalog,
            provider_catalog=self.provider_catalog,
            ledger=self.ledger(),
        )
        self.assertFalse(bridge.authorize_source("pubmed", {"approved": True}))
        self.assertFalse(bridge.verify_rights(
            EvidenceRef("pubmed", "1", "https://pubmed.ncbi.nlm.nih.gov/1/",
                       "2026-12-14T00:00:00Z", "a" * 64, "APPROVED_FOR_RESEARCH"),
            Mode.RND_INVENTION.value,
        ))
        self.assertFalse(bridge.authorize_finding({
            "source_id": "pubmed", "record_id": "1", "data_classification": "public",
        }))
        readiness = bridge.readiness()
        self.assertFalse(readiness["source_approval_verifier_configured"])
        self.assertFalse(readiness["rights_verifier_configured"])
        self.assertFalse(readiness["finding_authorizer_configured"])
        self.assertFalse(readiness["network_requests_performed"])

    def test_source_selection_and_signed_approval_are_both_required(self):
        catalog = json.loads(json.dumps(self.provider_catalog))
        for provider in catalog["providers"]:
            if provider["provider_id"] == "pubmed":
                provider["enabled"] = True
        catalog["user_selection"]["selected_provider_ids"] = ["pubmed"]
        bridge = WatchtowerAuthorizationBridge(
            source_catalog=self.source_catalog,
            provider_catalog=catalog,
            ledger=self.ledger(),
            approval_verifier=lambda source_id, approval:
                source_id == "pubmed" and approval == {"source_id": "pubmed", "approved": True},
        )
        self.assertFalse(bridge.authorize_source("chembl", {"source_id": "chembl", "approved": True}))
        self.assertFalse(bridge.authorize_source("pubmed", {"source_id": "pubmed", "approved": False}))
        self.assertTrue(bridge.authorize_source("pubmed", {"source_id": "pubmed", "approved": True}))

    def test_item_rights_and_public_finding_authorization_are_separate(self):
        catalog = json.loads(json.dumps(self.provider_catalog))
        for provider in catalog["providers"]:
            if provider["provider_id"] == "pubmed":
                provider["enabled"] = True
        catalog["user_selection"]["selected_provider_ids"] = ["pubmed"]
        bridge = WatchtowerAuthorizationBridge(
            source_catalog=self.source_catalog,
            provider_catalog=catalog,
            ledger=self.ledger(),
            approval_verifier=lambda source_id, approval: True,
            rights_verifier=lambda evidence_ref, mode:
                evidence_ref.rights_status == "APPROVED_FOR_RESEARCH" and mode == Mode.RND_INVENTION.value,
            finding_authorizer=lambda finding:
                finding.get("data_classification") == "public" and finding.get("record_id") == "1",
        )
        evidence = EvidenceRef(
            "pubmed", "1", "https://pubmed.ncbi.nlm.nih.gov/1/",
            "2026-12-14T00:00:00Z", "a" * 64, "APPROVED_FOR_RESEARCH",
        )
        self.assertTrue(bridge.verify_rights(evidence, Mode.RND_INVENTION.value))
        self.assertFalse(bridge.verify_rights(evidence, Mode.AUTONOMOUS_REVENUE.value))
        self.assertTrue(bridge.authorize_finding({
            "source_id": "pubmed", "record_id": "1", "data_classification": "public",
        }))
        self.assertFalse(bridge.authorize_finding({
            "source_id": "pubmed", "record_id": "1", "data_classification": "private",
        }))

    def test_unknown_selected_provider_is_rejected(self):
        with self.assertRaises(ValueError):
            WatchtowerAuthorizationBridge(
                source_catalog=self.source_catalog,
                provider_catalog=self.provider_catalog,
                ledger=self.ledger(),
                selected_provider_ids={"not-registered"},
            )


if __name__ == "__main__":
    unittest.main()
