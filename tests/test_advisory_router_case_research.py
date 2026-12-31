"""Authenticated API coverage using fictional records and an in-process server."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from buddy.api.advisory_router import create_advisory_router
from buddy.persona.custom_persona_studio import AuthenticatedPrincipal

PATH = "/api/buddy/advisory/legal/cases/search"
RECORD = {
    "citation": "Fictional A",
    "jurisdiction": "Example State",
    "court": "Example Court",
    "decision_date": "2020-01-01",
    "procedural_posture": "appeal",
    "source_url": "https://example.invalid/opinion",
    "excerpt": "Fictional appeal mentions disclosure of evidence.",
}


def client_for(principal):
    def identity():
        return principal

    app = FastAPI()
    app.include_router(create_advisory_router(principal_dependency=identity))
    return TestClient(app)


class AdvisoryRouterCaseResearchTests(unittest.TestCase):
    def setUp(self):
        self.client = client_for(AuthenticatedPrincipal("tenant-a", "user-a"))

    def test_authenticated_search_has_evidence_and_no_cache(self):
        response = self.client.post(
            PATH, json={"query": "evidence disclosure", "records": [RECORD]}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        result = response.json()
        self.assertEqual(result["matches"][0]["supplied_excerpt"], RECORD["excerpt"])
        self.assertFalse(result["matches"][0]["source_verified"])
        self.assertTrue(result["attorney_review_required"])
        self.assertFalse(result["external_action_performed"])

    def test_unauthenticated_and_forged_principal_are_rejected(self):
        for principal in (None, {"tenant_id": "tenant-a", "user_id": "user-a"}):
            with self.subTest(principal=principal):
                response = client_for(principal).post(
                    PATH, json={"query": "evidence", "records": [RECORD]}
                )
                self.assertEqual(response.status_code, 401)

    def test_invalid_date_and_duplicate_fail(self):
        for records in (
            [dict(RECORD, decision_date="2020-02-30")],
            [RECORD, RECORD],
            [dict(RECORD, source_url="https://someone:password@example.invalid")],
        ):
            with self.subTest(records=records):
                response = self.client.post(
                    PATH, json={"query": "evidence", "records": records}
                )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(
                    response.json()["detail"], "Invalid case research input"
                )

    def test_limits_and_untrusted_fields(self):
        for payload in (
            {"records": [RECORD] * 51},
            {"records": [dict(RECORD, source_verified=True)]},
            {"records": [RECORD], "limit": True},
            {"records": [RECORD], "tenant_id": "other"},
        ):
            with self.subTest(payload=payload):
                response = self.client.post(PATH, json={"query": "evidence", **payload})
                self.assertEqual(response.status_code, 422)

    def test_no_shared_case_memory_between_requests(self):
        first = self.client.post(PATH, json={"query": "evidence", "records": [RECORD]})
        self.assertEqual(first.json()["total_matches"], 1)
        second = client_for(AuthenticatedPrincipal("tenant-b", "user-b")).post(
            PATH, json={"query": "evidence", "records": []}
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["matches"], [])

    def test_jurisdiction_filter(self):
        response = self.client.post(
            PATH,
            json={
                "query": "evidence",
                "records": [RECORD],
                "jurisdiction": "Different jurisdiction",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["matches"], [])


if __name__ == "__main__":
    unittest.main()
