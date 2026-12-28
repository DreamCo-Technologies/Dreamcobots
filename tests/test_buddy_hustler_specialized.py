from __future__ import annotations

import unittest
import json
import os
from unittest.mock import patch

from buddy.hustler_rnd.commerce_pipeline import CommercePipeline
from buddy.hustler_rnd.collectors import CollectorError, DailyQuotaBudget, ResearchCollectors
from buddy.hustler_rnd.llm_client import LLMClientError, complete_json
import tempfile
from pathlib import Path
from buddy.hustler_rnd.triz_inventor import TRIZInventor
from buddy.hustler_rnd.agents import RDSynthesizer


class SpecializedEngineTests(unittest.TestCase):
    def test_triz_outputs_queries_without_claiming_novelty(self):
        result = TRIZInventor().frame("Reduce battery charging time", improving="charging speed",
                                     worsening="thermal load", principles=["segmentation", "feedback"])
        self.assertEqual(result["status"], "INVENTION_FRAMING_ONLY")
        self.assertFalse(result["novelty_established"])
        self.assertEqual(len(result["prior_art_queries"]), 3)

    def test_commerce_draft_is_local_and_publication_is_blocked_by_default(self):
        pipeline = CommercePipeline()
        draft = pipeline.build_product_page_draft(
            product_name="Invoice helper", customer_problem="Manual reconciliation",
            differentiator="Auditable matching", price_hypothesis="$19/month",
            evidence_refs=["customer-interview-01"])
        self.assertEqual(draft["status"], "LOCAL_DRAFT_NOT_PUBLISHED")
        result = pipeline.request_storefront_publication(draft)
        self.assertFalse(result["allowed"])
        self.assertFalse(result["shopify_api_write_performed"])

    def test_youtube_daily_quota_is_persisted_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            budget = DailyQuotaBudget(Path(temp) / "quota.sqlite3", 2)
            self.assertEqual(budget.reserve(), 1)
            self.assertEqual(budget.reserve(), 2)
            restarted = DailyQuotaBudget(Path(temp) / "quota.sqlite3", 2)
            with self.assertRaises(CollectorError):
                restarted.reserve()

    def test_research_collectors_require_trusted_source_authorization(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"YOUTUBE_QUOTA_DB": str(Path(temp) / "quota.sqlite3")}):
                collector = ResearchCollectors(source_authorizer=lambda source_id, authorization: False)
                with self.assertRaises(CollectorError):
                    collector.pubmed_search("gene expression", authorization=None)
                allowed = ResearchCollectors(source_authorizer=lambda source_id, authorization: source_id == "pubmed" and authorization == "host-verified")
                with self.assertRaises(CollectorError):
                    allowed.pubmed_search("gene expression", authorization="unverified")

    def test_pubmed_abstract_parser_uses_authorized_bounded_xml_response(self):
        class FakeResponse:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return b"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article><ArticleTitle>Test title</ArticleTitle><Abstract><AbstractText Label='BACKGROUND'>Test abstract.</AbstractText></Abstract></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"NCBI_EMAIL": "research@example.org",
                                         "YOUTUBE_QUOTA_DB": str(Path(temp) / "quota.sqlite3")}):
                collector = ResearchCollectors(
                    opener=lambda request, timeout: FakeResponse(),
                    source_authorizer=lambda source_id, authorization: source_id == "pubmed" and authorization == "approved"
                )
                result = collector.pubmed_abstracts(["123"], authorization="approved")
                self.assertEqual(result["records"][0]["record_id"], "123")
                self.assertIn("Test abstract.", result["records"][0]["abstract"])
                self.assertFalse(result["records"][0]["training_eligible"])

    def test_ncbi_gene_summary_and_chembl_activity_records_are_synthesis_ready(self):
        class FakeResponse:
            status = 200
            def __init__(self, payload):
                self.payload = json.dumps(payload).encode("utf-8")
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return self.payload
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"NCBI_EMAIL": "research@example.org",
                                         "YOUTUBE_QUOTA_DB": str(Path(temp) / "quota.sqlite3")}):
                gene_collector = ResearchCollectors(
                    opener=lambda request, timeout: FakeResponse({
                        "result": {"uids": ["101"], "101": {"name": "TP53", "description": "tumor protein p53",
                                                            "organism": {"scientificname": "Homo sapiens"}}}
                    }),
                    source_authorizer=lambda source_id, authorization: source_id == "ncbi_gene" and authorization == "approved",
                )
                gene = gene_collector.ncbi_gene_summaries(["101"], authorization="approved")
                self.assertEqual(gene["records"][0]["record_id"], "101")
                self.assertEqual(gene["records"][0]["data_classification"], "public")
                chembl_collector = ResearchCollectors(
                    opener=lambda request, timeout: FakeResponse({
                        "activities": [{"activity_id": 7, "molecule_chembl_id": "CHEMBL2",
                                        "assay_chembl_id": "CHEMBL3", "standard_type": "IC50",
                                        "standard_value": "50", "standard_units": "nM", "pchembl_value": "7.3"}]
                    }),
                    source_authorizer=lambda source_id, authorization: source_id == "chembl" and authorization == "approved",
                )
                chembl = chembl_collector.chembl_activity_search("CHEMBL123", authorization="approved")
                self.assertEqual(chembl["records"][0]["record_id"], "7")
                self.assertIn("IC50", chembl["records"][0]["finding"])
                self.assertEqual(chembl["records"][0]["data_classification"], "public")

    def test_llm_facade_rejects_remote_ollama_and_nonpublic_data(self):
        messages = [{"role": "user", "content": "{\"question\":\"test\"}"}]
        with patch.dict(os.environ, {"BUDDY_OLLAMA_ALLOWED_MODELS": "local-test",
                                     "OLLAMA_BASE_URL": "https://provider.example"}):
            with self.assertRaises(LLMClientError):
                complete_json("ollama", "local-test", messages)
        with self.assertRaises(LLMClientError):
            complete_json("ollama", "local-test", messages, data_classification="internal")

    def test_anthropic_adapter_receives_system_prompt_separately(self):
        response = {"response_text": "{\"ok\": true}", "provider_id": "anthropic",
                    "model": "claude-test", "status": "COMPLETED"}
        with patch.dict(os.environ, {"DREAMCO_ANTHROPIC_ALLOWED_MODELS": "claude-test"}):
            with patch("buddy.models.native_provider_runtime.anthropic_messages", return_value=response) as adapter:
                result = complete_json(
                    "anthropic", "claude-test",
                    [{"role": "system", "content": "system instructions"},
                     {"role": "user", "content": "return JSON"}],
                    paid_approval_id="approved",
                )
        self.assertTrue(result["result"]["ok"])
        args, kwargs = adapter.call_args
        self.assertEqual(args[1], [{"role": "user", "content": "return JSON"}])
        self.assertEqual(kwargs["system"], "system instructions")

    def test_rd_hypothesis_requires_distinct_sources_and_llm_uses_composite_ids(self):
        synthesizer = RDSynthesizer()
        with self.assertRaises(ValueError):
            synthesizer.synthesize("Question", [
                {"source_id": "pubmed", "record_id": "1"},
                {"source_id": "pubmed", "record_id": "2"},
            ])
        findings = [
            {"source_id": "pubmed", "record_id": "1", "data_classification": "public", "finding": "PubMed result"},
            {"source_id": "chembl", "record_id": "2", "data_classification": "public", "finding": "ChEMBL result"},
        ]
        response = {"result": {"hypothesis": "Hypothesis", "rationale": "Preliminary rationale",
                               "contradictions_or_gaps": ["Gap"], "evidence_record_ids": ["pubmed:1", "chembl:2"],
                               "next_experiments": ["Independent replication"]},
                    "provider": "ollama", "model": "local-test"}
        authorized = RDSynthesizer(finding_authorizer=lambda row: True)
        with patch("buddy.hustler_rnd.llm_client.complete_json", return_value=response):
            result = authorized.synthesize_with_llm("Question", findings, provider="ollama", model="local-test")
        self.assertEqual(result["evidence_record_ids"], ["pubmed:1", "chembl:2"])
        self.assertFalse(result["clinical_or_product_claim_authorized"])

    def test_rd_hypothesis_needs_multiple_evidence_records(self):
        with self.assertRaises(ValueError):
            RDSynthesizer().synthesize("Research question", [
                {"source_id": "pubmed", "record_id": "1"}
            ])


if __name__ == "__main__":
    unittest.main()
