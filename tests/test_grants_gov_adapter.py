"""Offline contract tests for the Grants.gov public search adapter."""
import importlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WATCHTOWER = ROOT / "stages" / "09_watchtower"
PKG = "grants_adapter_tests"
pkg = types.ModuleType(PKG)
pkg.__path__ = [str(WATCHTOWER)]
sys.modules[PKG] = pkg
ledger_module = importlib.import_module(f"{PKG}.opportunity_engine")
ingestion_module = importlib.import_module(f"{PKG}.source_ingestion")
adapter_module = importlib.import_module(f"{PKG}.grants_gov_adapter")


class GrantsGovAdapterTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / "config/watchtower/civic-opportunity-sources.json").read_text())
        self.source = next(x for x in self.catalog["sources"] if x["source_id"] == "grants-search")
        self.source_obj = type("Source", (), self.source)()
        self.response = {"errorcode": 0, "data": {"oppHits": [
            {"id": 12345, "number": "TEST-2026-01", "title": "Community Technology Training",
             "agencyName": "Department of Labor", "oppStatus": "posted", "closeDate": "12/31/2026"}
        ]}}

    def test_builds_public_search_request_and_normalizes_notice(self):
        calls = []
        def post(url, body, timeout):
            calls.append((url, body, timeout))
            return json.dumps(self.response).encode()
        adapter = adapter_module.GrantsGovSearchAdapter("workforce technology", rows=20, post_json=post)
        records = adapter(self.source_obj)
        self.assertEqual(calls[0][0], "https://api.grants.gov/v1/api/search2")
        self.assertEqual(calls[0][1]["keyword"], "workforce technology")
        self.assertEqual(calls[0][1]["oppStatuses"], "posted|forecasted")
        self.assertEqual(records[0]["external_id"], "12345")
        self.assertEqual(records[0]["url"], "https://www.grants.gov/search-results-detail/12345")
        self.assertIn("Department of Labor", records[0]["summary"])

    def test_only_curated_grants_source_is_supported(self):
        adapter = adapter_module.GrantsGovSearchAdapter(
            "training", post_json=lambda *args: b'{"errorcode":0,"data":{"oppHits":[]}}')
        other = type("Source", (), {**self.source, "source_id": "usa-benefit-finder"})()
        with self.assertRaises(ValueError):
            adapter(other)

    def test_api_errors_and_malformed_payloads_fail_closed(self):
        for raw in (b"not-json", b'{"errorcode":9}', b'{"errorcode":0,"data":{}}'):
            adapter = adapter_module.GrantsGovSearchAdapter(
                "training", post_json=lambda *args, value=raw: value)
            with self.assertRaises(ValueError):
                adapter(self.source_obj)

    def test_request_bounds_are_validated(self):
        for kwargs in ({"keyword": ""}, {"keyword": "x", "rows": 0},
                       {"keyword": "x", "rows": 101}, {"keyword": "x", "start_record": -1},
                       {"keyword": "x", "statuses": ("closed",)}):
            with self.assertRaises(ValueError):
                adapter_module.GrantsGovSearchAdapter(**kwargs)

    def test_adapter_integrates_through_per_source_authorization_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = ledger_module.OpportunityLedger(Path(tmp) / "ledger.sqlite")
            adapter = adapter_module.GrantsGovSearchAdapter(
                "workforce technology", post_json=lambda *args: json.dumps(self.response).encode())
            ingestor = ingestion_module.AuthorizedSourceIngestor(
                self.catalog, ledger, {"grants-search": adapter})
            denied = ingestor.ingest("grants-search", authorized_source_ids=set())
            self.assertEqual(denied.status, "not_authorized")
            allowed = ingestor.ingest("grants-search", authorized_source_ids={"grants-search"})
            self.assertEqual(allowed.accepted, 1)
            row = ledger.list_receipts("grants_and_funding")[0]["payload"]["payload"]
            self.assertEqual(row["source_id"], "grants-search")
            self.assertFalse(row["source_verified"])
            self.assertTrue(row["requires_human_review"])


if __name__ == "__main__":
    unittest.main()
