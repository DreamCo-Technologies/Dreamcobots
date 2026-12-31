"""Fictional cases only: no legal authority or personal case data."""

import hashlib
import unittest
from dataclasses import replace

from buddy.advisory.case_research import CaseRecord
from buddy.advisory.multi_domain_advisory_engine import BuddyMultiDomainAdvisoryEngine


class CaseResearchTests(unittest.TestCase):
    def setUp(self):
        self.engine = BuddyMultiDomainAdvisoryEngine()
        self.case = CaseRecord(
            citation="Fictional A",
            jurisdiction="Example State",
            court="Example Court",
            decision_date="2020-01-01",
            procedural_posture="appeal",
            source_url="https://example.invalid/a",
            excerpt="The fictional appeal mentions disclosure and evidence.",
        )

    def test_rank_and_exact_excerpt(self):
        weaker = replace(self.case, citation="Fictional B", excerpt="Evidence only.")
        result = self.engine.research_cases(
            "appeal disclosure evidence", [weaker, self.case]
        )
        first = result["matches"][0]
        self.assertEqual(first["citation"], self.case.citation)
        self.assertEqual(first["supplied_excerpt"], self.case.excerpt)
        self.assertEqual(
            first["excerpt_sha256"],
            hashlib.sha256(self.case.excerpt.encode()).hexdigest(),
        )
        self.assertEqual(first["matched_terms"], ["appeal", "disclosure", "evidence"])
        self.assertEqual(result["total_matches"], 2)

    def test_scope_and_limit(self):
        foreign = replace(self.case, jurisdiction="Other state")
        result = self.engine.research_cases(
            "evidence", [foreign, self.case], jurisdiction="example state", limit=1
        )
        self.assertEqual(result["total_matches"], 1)
        self.assertEqual(result["matches"][0]["jurisdiction"], "Example State")

    def test_no_match(self):
        result = self.engine.research_cases("unrelated", [self.case])
        self.assertEqual(result["status"], "no_matching_candidates")
        self.assertEqual(result["matches"], [])

    def test_no_false_verification_or_action(self):
        result = self.engine.research_cases("evidence", [self.case])
        first = result["matches"][0]
        self.assertFalse(first["source_verified"])
        self.assertEqual(first["subsequent_treatment"], "unknown")
        self.assertEqual(first["precedential_authority"], "not_assessed")
        self.assertIsNone(result["legal_conclusion"])
        self.assertFalse(result["external_action_performed"])
        self.assertTrue(result["attorney_review_required"])
        self.assertIn("not a lawyer", result["mandatory_disclosure"])

    def test_invalid_input(self):
        for query in ("", "the and"):
            with self.assertRaises(ValueError):
                self.engine.research_cases(query, [self.case])
        for limit in (0, 51, True):
            with self.assertRaises(ValueError):
                self.engine.research_cases("evidence", [self.case], limit=limit)
        with self.assertRaises(ValueError):
            self.engine.research_cases("evidence", [self.case, self.case])
        with self.assertRaises(TypeError):
            self.engine.research_cases("evidence", [None])

    def test_bad_source_and_date(self):
        for url in (
            "http://example.invalid",
            "https://user:pass@example.invalid",
            "https://",
        ):
            with self.assertRaises(ValueError):
                replace(self.case, source_url=url)
        with self.assertRaises(ValueError):
            replace(self.case, decision_date="2020-02-30")

    def test_deterministic_tie_break(self):
        other = replace(self.case, citation="Fictional B")
        first = self.engine.research_cases("evidence", [other, self.case])
        second = self.engine.research_cases("evidence", [self.case, other])
        self.assertEqual(first, second)

    def test_existing_advisory_contract_unchanged(self):
        result = self.engine.execute_advisory_session(
            domain="legal", objective="Organize an appeal research packet"
        )
        self.assertTrue(result["approval_required_before_external_action"])
        self.assertFalse(result["external_action_performed"])
        self.assertEqual(len(self.engine.list_all_domains()), 5)


if __name__ == "__main__":
    unittest.main()
