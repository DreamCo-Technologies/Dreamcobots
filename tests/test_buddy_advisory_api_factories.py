import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from buddy.api.advisory_router import create_advisory_router
from buddy.api.funding_router import create_funding_router
from buddy.persona.custom_persona_studio import AuthenticatedPrincipal
from buddy.world.global_intelligence_hub import BuddyGlobalIntelligenceHub


def _principal():
    return None


def test_factories_require_injected_identity_dependency():
    with pytest.raises(ValueError):
        create_advisory_router(principal_dependency=None)
    with pytest.raises(ValueError):
        create_funding_router(principal_dependency=None)


def test_factories_create_only_authenticated_routes():
    advisory_router = create_advisory_router(
        principal_dependency=_principal,
    )
    funding_router = create_funding_router(
        principal_dependency=_principal,
    )
    assert {route.path for route in advisory_router.routes} == {
        "/api/buddy/advisory/domains",
        "/api/buddy/advisory/domains/{domain}",
        "/api/buddy/advisory/execute",
        "/api/buddy/advisory/legal/cases/search",
        "/api/buddy/advisory/documents/build",
        "/api/buddy/advisory/documents/docx",
    }
    assert {route.path for route in funding_router.routes} == {
        "/api/buddy/funding/catalog",
        "/api/buddy/funding/match",
        "/api/buddy/funding/calculate-cost",
        "/api/buddy/funding/calculate-factor-cost",
        "/api/buddy/funding/calculate-equity-dilution",
        "/api/buddy/funding/resources/search",
        "/api/buddy/funding/proposals/draft",
    }
    assert all(
        route.dependant.dependencies
        for route in advisory_router.routes + funding_router.routes
    )


def _client_for(principal, global_hub=None):
    def principal_dependency():
        return principal

    app = FastAPI()
    if global_hub is None:
        funding_router = create_funding_router(
            principal_dependency=principal_dependency,
        )
    else:

        def global_hub_dependency():
            return global_hub

        funding_router = create_funding_router(
            principal_dependency=principal_dependency,
            global_hub_dependency=global_hub_dependency,
        )
    app.include_router(funding_router)
    app.include_router(
        create_advisory_router(principal_dependency=principal_dependency),
    )
    return TestClient(app)


def test_routes_reject_missing_authenticated_principal():
    client = _client_for(None)

    funding = client.get("/api/buddy/funding/catalog")
    advisory = client.get("/api/buddy/advisory/domains")

    assert funding.status_code == 401
    assert advisory.status_code == 401
    assert funding.json()["detail"] == "Authenticated principal required"
    assert advisory.json()["detail"] == "Authenticated principal required"


def test_authenticated_funding_and_advisory_routes_execute_end_to_end():
    principal = AuthenticatedPrincipal(
        tenant_id="tenant-test",
        user_id="user-test",
    )
    client = _client_for(principal)

    catalog = client.get("/api/buddy/funding/catalog")
    assert catalog.status_code == 200
    assert catalog.json()["instruments"]
    assert catalog.json()["risk_guardrails"]

    match = client.post(
        "/api/buddy/funding/match",
        json={
            "target_amount_usd": 25000,
            "credit_score": 710,
            "consented_fields": ["credit_score"],
        },
    )
    assert match.status_code == 200
    assert match.json()["profile_evaluated"]["consented_fields_used"] == [
        "credit_score",
    ]
    assert match.json()["decision_authority"] == (
        "lenders_and_responsible_agencies_only"
    )

    cost = client.post(
        "/api/buddy/funding/calculate-cost",
        json={
            "principal_usd": 12000,
            "annual_apr_pct": 0,
            "term_months": 12,
        },
    )
    assert cost.status_code == 200
    assert cost.json()["monthly_payment_usd"] == 1000

    missing_proposal = client.post(
        "/api/buddy/funding/proposals/draft",
        json={"proposal_type": "grant", "facts": {}},
    )
    assert missing_proposal.status_code == 200
    assert missing_proposal.json()["status"] == ("blocked_missing_required_facts")
    assert missing_proposal.json()["submission_performed"] is False

    domains = client.get("/api/buddy/advisory/domains")
    assert domains.status_code == 200
    assert {row["domain"] for row in domains.json()["domains"]} == {
        "legal",
        "consulting",
        "broker",
        "mentor",
        "teacher",
    }

    session = client.post(
        "/api/buddy/advisory/execute",
        json={
            "domain": "legal",
            "objective": "Prepare an NDA review checklist",
            "jurisdiction": "Wisconsin, USA",
        },
    )
    assert session.status_code == 200
    assert "not a lawyer" in session.json()["mandatory_disclosure"].lower()
    assert session.json()["external_action_performed"] is False

    missing_document = client.post(
        "/api/buddy/advisory/documents/build",
        json={"document_type": "nda", "facts": {}},
    )
    assert missing_document.status_code == 200
    assert missing_document.json()["status"] == ("blocked_missing_required_facts")

    nda_facts = {
        "disclosing_party": "Company A",
        "receiving_party": "Company B",
        "effective_date": "2026-12-16",
        "purpose": "Evaluate a software partnership",
        "confidential_information": ["Source code", "Business plans"],
        "term": "Two years",
        "exclusions": ["Public information"],
        "permitted_disclosures": ["Disclosure required by law"],
        "return_or_destroy": "Return or destroy on written request",
        "governing_law": "Wisconsin",
    }
    document = client.post(
        "/api/buddy/advisory/documents/build",
        json={"document_type": "nda", "facts": nda_facts},
    )
    assert document.status_code == 200
    assert document.json()["status"] == "draft_ready_for_human_review"
    assert document.json()["external_action_performed"] is False

    docx = client.post(
        "/api/buddy/advisory/documents/docx",
        json={"document_type": "nda", "facts": nda_facts},
    )
    assert docx.status_code == 200
    assert docx.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert docx.content.startswith(b"PK")


def test_global_funding_discovery_combines_local_and_global_official_directories(
    tmp_path,
):
    principal = AuthenticatedPrincipal(
        tenant_id="tenant-test",
        user_id="user-test",
    )
    hub = BuddyGlobalIntelligenceHub(tmp_path / "world.sqlite3")
    client = _client_for(principal, global_hub=hub)

    response = client.post(
        "/api/buddy/funding/resources/funding-discovery",
        json={
            "city": "Janesville",
            "state": "Wisconsin",
            "country_code": "US",
            "state_code": "WI",
            "jurisdiction_id": "US-WI-ROCK-JANESVILLE",
            "jurisdiction_label": "Janesville, Rock County, Wisconsin",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["location"]["jurisdiction_id"] == "US-WI-ROCK-JANESVILLE"
    assert payload["local_official_resource_discovery"]["no_application_submitted"]
    local_source_ids = {
        row["source_id"]
        for row in payload["local_official_resource_discovery"]["matched_sources"]
    }
    assert "wedc-small-business" in local_source_ids
    assert "wi-rock-community-funding" in local_source_ids
    assert payload["global_funding_directories"]["funding_verified"] is False
    assert payload["eligibility_determined"] is False
    categories = payload["global_funding_directories"]["categories"]
    assert any(
        item["name"] == "SBA funding programs"
        for item in categories["small_business_finance"]
    )
    assert payload["application_submitted"] is False


def test_global_funding_discovery_route_is_not_registered_without_hub_dependency():
    principal = AuthenticatedPrincipal(
        tenant_id="tenant-test",
        user_id="user-test",
    )
    client = _client_for(principal)
    response = client.post(
        "/api/buddy/funding/resources/funding-discovery",
        json={"city": "Janesville", "state": "Wisconsin", "country_code": "US"},
    )
    assert response.status_code == 404


def test_authenticated_resource_search_accepts_country_scope_without_us_leakage():
    principal = AuthenticatedPrincipal(
        tenant_id="tenant-test",
        user_id="user-test",
    )
    client = _client_for(principal)

    response = client.post(
        "/api/buddy/funding/resources/search",
        json={"need": "small business funding", "country_code": "CA"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["country_code"] == "CA"
    assert payload["matched_sources"]
    assert payload["local_211_handoff_required"] is False
    assert payload["discovery_adapters"] == []
    assert all(
        row.get("country_code") == "CA"
        or row.get("jurisdiction_id") == "MULTI"
        or "MULTI" in row.get("jurisdiction_ids", [])
        for row in payload["matched_sources"]
    )
    assert "sba-funding" not in {row["source_id"] for row in payload["matched_sources"]}


def test_combined_funding_discovery_marks_non_us_search_as_unverified(tmp_path):
    principal = AuthenticatedPrincipal(
        tenant_id="tenant-test",
        user_id="user-test",
    )
    hub = BuddyGlobalIntelligenceHub(tmp_path / "world-international.sqlite3")
    client = _client_for(principal, global_hub=hub)

    response = client.post(
        "/api/buddy/funding/resources/funding-discovery",
        json={
            "city": "Toronto",
            "state": "Ontario",
            "country_code": "CA",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["local_official_resource_discovery"]["country_code"] == "CA"
    assert payload["local_official_resource_discovery"]["matched_sources"]
    assert payload["global_funding_directories"]["funding_verified"] is False
    assert (
        payload["global_funding_directories"]["categories"]["official_discovery"][0][
            "kind"
        ]
        == "discovery_search_not_verified"
    )
    assert payload["eligibility_determined"] is False
    assert payload["application_submitted"] is False


def test_resource_discovery_endpoints_require_authenticated_principal(tmp_path):
    hub = BuddyGlobalIntelligenceHub(tmp_path / "unauthorized.sqlite3")
    client = _client_for(None, global_hub=hub)

    local = client.post(
        "/api/buddy/funding/resources/search",
        json={"need": "housing", "country_code": "US"},
    )
    global_result = client.post(
        "/api/buddy/funding/resources/funding-discovery",
        json={
            "city": "Janesville",
            "state": "Wisconsin",
            "country_code": "US",
            "state_code": "WI",
        },
    )

    assert local.status_code == 401
    assert global_result.status_code == 401


def test_advisory_and_funding_routes_report_bad_input_as_client_errors():
    client = _client_for(
        AuthenticatedPrincipal(tenant_id="tenant-test", user_id="user-test"),
    )

    assert client.get("/api/buddy/advisory/domains/unknown").status_code == 404
    unsupported = {"document_type": "unknown", "facts": {}}
    for route in ("build", "docx"):
        response = client.post(
            f"/api/buddy/advisory/documents/{route}",
            json=unsupported,
        )
        assert response.status_code == 422
        assert "Unsupported document type" in response.json()["detail"]
    proposal = client.post(
        "/api/buddy/funding/proposals/draft",
        json={"proposal_type": "unknown", "facts": {}},
    )
    assert proposal.status_code == 422
