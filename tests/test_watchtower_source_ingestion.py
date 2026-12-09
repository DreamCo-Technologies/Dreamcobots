"""Offline tests for authorized Watchtower source ingestion."""
import importlib
import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WATCHTOWER = ROOT / "stages" / "09_watchtower"
PKG = "watchtower_ingestion_tests"
pkg = types.ModuleType(PKG)
pkg.__path__ = [str(WATCHTOWER)]
sys.modules[PKG] = pkg
ledger_module = importlib.import_module(f"{PKG}.opportunity_engine")
ingestion_module = importlib.import_module(f"{PKG}.source_ingestion")


class AuthorizedSourceIngestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((ROOT / "config/watchtower/civic-opportunity-sources.json").read_text())

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = ledger_module.OpportunityLedger(Path(self.tmp.name) / "ledger.sqlite")
        self.source_id = "usa-benefit-finder"
        self.record = {"external_id": "BEN-1", "title": "Benefit program notice",
                       "summary": "A public notice for a benefit program.",
                       "url": "https://www.usa.gov/benefit-finder"}
        self.adapter = lambda source: [self.record]
        self.ingestor = ingestion_module.AuthorizedSourceIngestor(
            self.catalog, self.ledger, {self.source_id: self.adapter}
        )

    def test_catalog_presence_does_not_grant_authorization(self):
        result = self.ingestor.ingest(self.source_id, authorized_source_ids=set())
        self.assertEqual(result.status, "not_authorized")
        self.assertEqual(result.scanned, 0)
        self.assertEqual(self.ledger.list_receipts("public_benefits"), [])

    def test_missing_adapter_is_not_reported_as_connected(self):
        ingestor = ingestion_module.AuthorizedSourceIngestor(self.catalog, self.ledger)
        result = ingestor.ingest(self.source_id, authorized_source_ids={self.source_id})
        self.assertEqual(result.status, "adapter_unavailable")

    def test_authorized_adapter_records_provenance_and_review_flags(self):
        result = self.ingestor.ingest(
            self.source_id, authorized_source_ids={self.source_id},
            now=datetime(2026, 12, 9, tzinfo=timezone.utc)
        )
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.accepted, 1)
        row = self.ledger.list_receipts("public_benefits")[0]["payload"]["payload"]
        self.assertEqual(row["source_id"], self.source_id)
        self.assertFalse(row["source_verified"])
        self.assertFalse(row["eligibility_determined"])
        self.assertFalse(row["award_or_income_guaranteed"])
        self.assertTrue(row["requires_human_review"])
        self.assertEqual(len(row["observation_sha256"]), 64)

    def test_rejects_evidence_url_outside_catalog_domain(self):
        self.record["url"] = "https://evil.example/fake"
        result = self.ingestor.ingest(self.source_id, authorized_source_ids={self.source_id})
        self.assertEqual(result.rejected, 1)
        self.assertEqual(result.accepted, 0)

    def test_rejects_non_https_evidence_and_unbounded_fields(self):
        for change in ({"url": "http://www.usa.gov/path"},
                       {"title": "x" * 301},
                       {"summary": "x" * 5001}):
            record = dict(self.record)
            record.update(change)
            ingestor = ingestion_module.AuthorizedSourceIngestor(
                self.catalog, self.ledger, {self.source_id: lambda source, r=record: [r]}
            )
            result = ingestor.ingest(self.source_id, authorized_source_ids={self.source_id})
            self.assertEqual(result.rejected, 1)

    def test_identical_external_observation_is_deduplicated_across_checks(self):
        first = self.ingestor.ingest(
            self.source_id,
            authorized_source_ids={self.source_id},
            now=datetime(2026, 12, 9, tzinfo=timezone.utc),
        )
        second = self.ingestor.ingest(
            self.source_id,
            authorized_source_ids={self.source_id},
            now=datetime(2026, 12, 10, tzinfo=timezone.utc),
        )
        self.assertEqual(first.accepted, 1)
        self.assertEqual(second.duplicate, 1)
        self.assertEqual(len(self.ledger.list_receipts("public_benefits")), 1)

    def test_adapter_failure_is_isolated_and_reported(self):
        failing = ingestion_module.AuthorizedSourceIngestor(
            self.catalog,
            self.ledger,
            {self.source_id: lambda source: (_ for _ in ()).throw(RuntimeError("secret-bearing error"))},
        )
        result = failing.ingest(self.source_id, authorized_source_ids={self.source_id})
        self.assertEqual(result.status, "adapter_failed")
        self.assertNotIn("secret-bearing", result.error or "")

    def test_rejects_naive_check_timestamp(self):
        with self.assertRaises(ValueError):
            self.ingestor.ingest(self.source_id, authorized_source_ids={self.source_id},
                                 now=datetime(2026, 12, 9))

    def test_rejects_duplicate_source_ids_and_invalid_catalog_schema(self):
        catalog = json.loads(json.dumps(self.catalog))
        catalog["sources"].append(dict(catalog["sources"][0]))
        with self.assertRaises(ValueError):
            ingestion_module.AuthorizedSourceIngestor(catalog, self.ledger)
        with self.assertRaises(ValueError):
            ingestion_module.AuthorizedSourceIngestor({"schema": "wrong", "sources": []}, self.ledger)


if __name__ == "__main__":
    unittest.main()
