"""Industry parity packs, runtime, funding sources, and Pages discovery."""

from __future__ import annotations

import json
import math
import unittest
from pathlib import Path

from buddy.industries.engine import (
    analyze_record,
    build_digest,
    normalize_signal,
    run_review_workflow,
)
from buddy.industries.funding import funding_record
from buddy.industries.specs import INDUSTRY_SPECS, spec_by_id
from tools.check_industry_parity import build_scorecard
from tools.generate_industry_parity import docs_for

ROOT = Path(__file__).resolve().parents[1]


class IndustryParityTests(unittest.TestCase):
    def test_every_industry_reaches_required_parity(self):
        scorecard = build_scorecard()
        failing = {
            row["id"]: row["missing"]
            for row in scorecard["industries"]
            if not row["parity"]
        }
        self.assertEqual(failing, {})
        self.assertEqual(scorecard["industry_count"], len(INDUSTRY_SPECS))
        self.assertIn("government", {row["id"] for row in scorecard["industries"]})

    def test_generated_docs_and_offline_guardrails_for_every_industry(self):
        """Every generated link corresponds to its actual synthetic runtime test."""
        now = "2027-01-02T00:00:00+00:00"
        for spec in INDUSTRY_SPECS:
            industry_id = spec["id"]
            with self.subTest(industry_id=industry_id):
                path = ROOT / "docs" / "industries" / f"{industry_id}.md"
                expected = docs_for(
                    spec, funding_record(industry_id, spec["grants_keyword"])
                )
                document = path.read_text(encoding="utf-8")
                self.assertEqual(document, expected)
                self.assertIn("../../buddy/industries/engine.py", document)
                self.assertIn("../../tests/test_industry_parity.py", document)
                self.assertTrue(
                    (path.parent / "../../buddy/industries/engine.py").is_file()
                )
                self.assertTrue(
                    (path.parent / "../../tests/test_industry_parity.py").is_file()
                )
                self.assertIn("not evidence that it passed", document)
                analysis = analyze_record(industry_id, spec["sample_inputs"])
                self.assertEqual(analysis["industry_id"], industry_id)
                self.assertEqual(
                    [item["id"] for item in analysis["outputs"]],
                    [item["id"] for item in spec["calculator"]["outputs"]],
                )
                self.assertTrue(
                    all(math.isfinite(item["value"]) for item in analysis["outputs"])
                )
                self.assertFalse(analysis["production_ready"])
                self.assertFalse(any(analysis["side_effects"].values()))
                record = {
                    "record_id": "synthetic-fixture",
                    "signal": spec["allowed_signals"][0],
                    "source_name": "synthetic offline test",
                    "source_record_id": "fixture-1",
                    "source_url": "local://fixture",
                    "observed_at": now,
                }
                self.assertEqual(
                    normalize_signal(industry_id, record, now=now)["status"], "eligible"
                )
                held = run_review_workflow(
                    industry_id,
                    record=record,
                    inputs=spec["sample_inputs"],
                    jurisdiction_reviewed=False,
                    human_approval=False,
                    generated_at=now,
                )
                self.assertEqual(held["decision"], "held")
                self.assertIn("jurisdiction_review_required", held["blockers"])
                self.assertIn("human_approval_required", held["blockers"])
                self.assertFalse(any(held["side_effects"].values()))
                record["signal"] = spec["prohibited_signals"][0]
                self.assertEqual(
                    normalize_signal(industry_id, record, now=now)["status"], "rejected"
                )
                self.assertFalse(held["production_ready"])

    def test_calculator_and_workflow_stay_offline(self):
        spec = spec_by_id("dreamfood")
        analysis = analyze_record("dreamfood", spec["sample_inputs"])
        self.assertFalse(analysis["production_ready"])
        self.assertFalse(analysis["side_effects"]["external_write"])
        food_cost = next(
            item["value"]
            for item in analysis["outputs"]
            if item["id"] == "food_cost_pct"
        )
        self.assertAlmostEqual(food_cost, 30.0, places=4)

        record = {
            "record_id": "food-1",
            "signal": "temp_log_gap",
            "source_name": "user kitchen log",
            "source_record_id": "local-1",
            "source_url": "user://kitchen-log",
            "observed_at": "2026-12-30T00:00:00+00:00",
        }
        signal = normalize_signal("dreamfood", record, now="2026-12-31T00:00:00+00:00")
        self.assertEqual(signal["status"], "eligible")
        digest = build_digest(
            "dreamfood", [record], generated_at="2026-12-31T00:00:00+00:00"
        )
        self.assertEqual(len(digest["items"]), 1)
        held = run_review_workflow(
            "dreamfood",
            record=record,
            inputs=spec["sample_inputs"],
            jurisdiction_reviewed=False,
            human_approval=False,
            generated_at="2026-12-31T00:00:00+00:00",
        )
        self.assertEqual(held["decision"], "held")
        self.assertFalse(held["side_effects"]["payment"])

    def test_prohibited_signal_is_rejected(self):
        record = {
            "record_id": "re-1",
            "signal": "divorce",
            "source_name": "user note",
            "source_record_id": "n1",
            "source_url": "user://note",
            "observed_at": "2026-12-30T00:00:00+00:00",
        }
        signal = normalize_signal(
            "dreamrealestate", record, now="2026-12-31T00:00:00+00:00"
        )
        self.assertEqual(signal["status"], "rejected")

    def test_committed_funding_files_match_the_source_catalog(self):
        for spec in INDUSTRY_SPECS:
            path = ROOT / "config/industries" / spec["id"] / "funding.json"
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8")),
                funding_record(spec["id"], spec["grants_keyword"]),
                spec["id"],
            )

    def test_funding_sources_are_official_and_unverified_where_needed(self):
        funding = json.loads(
            (ROOT / "config/industries/dreamagriculture/funding.json").read_text(
                encoding="utf-8"
            )
        )
        urls = [source["url"] for source in funding["loans"]["industry"]["sources"]]
        self.assertIn("https://www.fsa.usda.gov/resources/loan-programs", urls)
        self.assertEqual(funding["grants"]["foundation"]["status"], "unverified")
        self.assertEqual(funding["contracts"]["private_rfp"]["status"], "unverified")
        blob = json.dumps(funding)
        self.assertNotIn("api_key=", blob)
        self.assertNotIn("$", blob)

    def test_pages_and_nav_include_industry_hub(self):
        nav = (ROOT / "website/nav.js").read_text(encoding="utf-8")
        sitemap = (ROOT / "website/sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("href: 'industry-packs.html'", nav)
        self.assertIn("industry-packs.html", sitemap)
        self.assertTrue((ROOT / "website/industry-government.html").is_file())
        self.assertIn("industry-government.html", sitemap)


if __name__ == "__main__":
    unittest.main()
