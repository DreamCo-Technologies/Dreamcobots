from __future__ import annotations

import io
import json
from pathlib import Path
import zipfile

from fastapi.testclient import TestClient
import pytest

from buddy_os.server import app as server_app


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(server_app, "BUILDS_ROOT", tmp_path / "builds")
    return TestClient(server_app.app)


def test_local_health_and_dashboard(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "LOCAL_API_READY"
    page = client.get("/")
    assert page.status_code == 200
    assert "Download Project .ZIP Bundle" in page.text


def test_vibe_build_and_zip_download(client: TestClient) -> None:
    build_res = client.post(
        "/api/vibe/build",
        json={
            "project_name": "Autonomous Rover Controller",
            "domain": "hardware_invention",
            "vibe_prompt": "Dual-motor ESP32-S3 telemetry board with invention disclosure",
        },
    )
    assert build_res.status_code == 200
    payload = build_res.json()
    download_url = payload["download_url"]
    assert download_url == "/api/vibe/download/hardware_invention/autonomous_rover_controller"

    zip_res = client.get(download_url)
    assert zip_res.status_code == 200
    assert zip_res.headers["content-type"] == "application/zip"
    assert "attachment;" in zip_res.headers["content-disposition"]

    with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as bundle:
        names = bundle.namelist()
        assert "autonomous_rover_controller/circuit_bom.py" in names
        assert "autonomous_rover_controller/INVENTION_DISCLOSURE.md" in names
        assert "autonomous_rover_controller/VIBE_BLUEPRINT.json" in names
        assert "autonomous_rover_controller/BUILD_EVIDENCE.json" in names
        assert bundle.testzip() is None


def test_download_rejects_unknown_domain(client: TestClient) -> None:
    response = client.get("/api/vibe/download/../../etc/passwd")
    assert response.status_code in {400, 404}


def test_download_rejects_invalid_slug(client: TestClient) -> None:
    response = client.get("/api/vibe/download/software/%2e%2e%2fsecret")
    assert response.status_code in {400, 404}


def test_download_returns_not_found_for_missing_project(client: TestClient) -> None:
    response = client.get("/api/vibe/download/software/missing_project")
    assert response.status_code == 404


def test_download_refuses_symlinked_project_file(client: TestClient) -> None:
    project = server_app.BUILDS_ROOT / "software" / "safe-project"
    project.mkdir(parents=True)
    outside = project.parent / "outside.txt"
    outside.write_text("must not be exported", encoding="utf-8")
    (project / "linked.txt").symlink_to(outside)
    response = client.get("/api/vibe/download/software/safe_project")
    assert response.status_code == 400


def test_download_excludes_secret_files(client: TestClient) -> None:
    project = server_app.BUILDS_ROOT / "software" / "safe-project"
    project.mkdir(parents=True)
    (project / "README.md").write_text("safe", encoding="utf-8")
    (project / ".env").write_text("API_KEY=do-not-export", encoding="utf-8")
    (project / "private.pem").write_text("private", encoding="utf-8")
    (project / ".npmrc").write_text("//registry.npmjs.org/:_authToken=secret", encoding="utf-8")
    (project / ".pypirc").write_text("[pypi] password = secret", encoding="utf-8")
    (project / ".netrc").write_text("machine example login user password secret", encoding="utf-8")
    (project / ".docker").mkdir()
    (project / ".docker" / "config.json").write_text('{"auths":{"example":{"auth":"secret"}}}', encoding="utf-8")
    (project / "private.p8").write_text("private", encoding="utf-8")
    (project / "terraform.tfstate").write_text('{"secret":"do-not-export"}', encoding="utf-8")
    response = client.get("/api/vibe/download/software/safe_project")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        names = bundle.namelist()
        assert "safe_project/README.md" in names
        assert all(
            not any(token in name.lower() for token in (".env", ".npmrc", ".pypirc", ".netrc", ".docker", "terraform.tfstate"))
            and not name.lower().endswith((".pem", ".p8"))
            for name in names
        )


def test_build_rejects_unknown_domain(client: TestClient) -> None:
    response = client.post(
        "/api/vibe/build",
        json={"project_name": "Demo", "domain": "unknown", "vibe_prompt": "test"},
    )
    assert response.status_code == 400


def test_download_enforces_archive_size_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    project = server_app.BUILDS_ROOT / "software" / "limited-project"
    project.mkdir(parents=True)
    (project / "README.md").write_text("larger than one byte", encoding="utf-8")
    monkeypatch.setattr(server_app, "MAX_ARCHIVE_BYTES", 1)
    response = client.get("/api/vibe/download/software/limited_project")
    assert response.status_code == 413


def test_mission_dispatch_uses_governed_runtime_and_persists_receipt(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FakeExecutor:
        bots = {"demo-bot": {}}

        def __init__(self, env=None):
            assert env == {}

        def manifest(self, slug: str) -> dict:
            assert slug == "demo-bot"
            return {"division": "DreamScience", "run_policy": "allowed"}

        def run(self, slug: str, task: dict, *, stamp: bool = False) -> dict:
            assert slug == "demo-bot"
            assert task["action_level"] == "sandbox"
            assert stamp is True
            return {
                "status": "ok",
                "mode": "offline_deterministic",
                "division": "DreamScience",
                "result": {"summary": "sandbox result"},
                "evidence": {"run_id": "test-evidence"},
                "live_external_action_taken": False,
            }

    monkeypatch.setattr(server_app, "FleetExecutor", FakeExecutor)
    monkeypatch.setattr(server_app, "DB_PATH", tmp_path / "telemetry" / "receipts.db")
    response = client.post(
        "/api/missions/dispatch",
        json={
            "task_id": "test-mission-1",
            "objective": "Prepare a science research outline",
            "target_division_id": "DreamScience",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["routed_bot"] == "demo-bot"
    assert payload["routed_division"] == "DreamScience"
    assert payload["status"] == "ok"
    assert payload["live_external_action_taken"] is False
    assert len(payload["receipt_sha256"]) == 64

    receipts = client.get("/api/receipts?limit=5")
    assert receipts.status_code == 200
    rows = receipts.json()
    assert len(rows) == 1
    assert rows[0]["task_id"] == "test-mission-1"
    assert rows[0]["receipt_sha256"] == payload["receipt_sha256"]


def test_mission_dispatch_refuses_division_without_runnable_bot(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class EmptyExecutor:
        bots = {"spec-only": {}}

        def __init__(self, env=None):
            pass

        def manifest(self, slug: str) -> dict:
            return {"division": "DreamScience", "run_policy": "spec_only"}

    monkeypatch.setattr(server_app, "FleetExecutor", EmptyExecutor)
    response = client.post(
        "/api/missions/dispatch",
        json={"objective": "Prepare a science research outline", "target_division_id": "DreamScience"},
    )
    assert response.status_code == 409
    assert "No mission was executed" in response.json()["detail"]


def test_mission_dispatch_rejects_live_action_level(client: TestClient) -> None:
    response = client.post(
        "/api/missions/dispatch",
        json={"objective": "Prepare a science research outline", "action_level": "live"},
    )
    assert response.status_code == 422


def test_business_factory_compiles_role_apps_and_vibe_projects(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    generated_root = tmp_path / "generated-businesses"
    vibe_root = tmp_path / "builds"
    monkeypatch.setenv("DREAMCO_BUSINESS_FACTORY_TOKEN", "test-business-approval")
    monkeypatch.setenv("DREAMCO_BUILD_SIGNING_KEY", "test-build-signing-key")
    monkeypatch.setenv("DREAMCO_GENERATED_BUSINESSES", str(generated_root))
    monkeypatch.setenv("DREAMCO_VIBE_BUILDS_ROOT", str(vibe_root))
    response = client.post(
        "/api/vibe-studio/generate-business-apps",
        headers={"X-DreamCo-Business-Approval": "test-business-approval"},
        data={
            "company_name": "Example Auto",
            "industry": "Automotive",
            "description": "Repair intake, estimates, customer approval, and service delivery.",
            "roles_json": json.dumps([{
                "role_id": "SERVICE_ADVISOR",
                "role_title": "Service Advisor",
                "raw_tasks": [{"description": "Draft a repair estimate", "frequency": "daily"}]
            }]),
            "business_context_json": json.dumps({
                "workflow_summary": "Intake flows to quote and customer approval.",
                "departments": [{"department_id": "SERVICE", "name": "Service"}],
                "approved_tools": [{"tool_id": "CRM", "name": "CRM", "approval_status": "approved"}],
                "sops": [{"sop_id": "SOP-1", "title": "Estimate review", "steps": ["Draft", "Review"]}],
                "revenue_bottlenecks": [{"bottleneck_id": "BOT-1", "description": "Quote turnaround"}],
                "workflow_edges": [{"from_node": "intake", "to_node": "estimate", "relationship": "feeds"}]
            })
        },
    )
    assert response.status_code == 200, response.text
    receipt = response.json()
    assert receipt["status"] == "SCAFFOLD_GENERATED_REQUIRES_REVIEW"
    assert receipt["execution_enabled"] is False
    assert len(receipt["vibe_projects"]) == 1
    assert receipt["vibe_projects"][0]["verification_status"] == "SCAFFOLDED_NOT_EXTERNALLY_VERIFIED"
    assert receipt["build_signature"]
    bundle = generated_root / receipt["business_id"]
    assert (bundle / "business_knowledge.json").is_file()
    assert (bundle / "vibe_projects" / "service_advisor" / "VIBE_BLUEPRINT.json").is_file()
    assert any(path.startswith("vibe_projects/service_advisor/") for path in receipt["files"])
    download = client.get(receipt["vibe_projects"][0]["download_url"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/zip"


def test_civic_211_coverage_api_returns_only_explicit_county_evidence(client: TestClient) -> None:
    response = client.get("/api/civic/coverage/WI/Rock%20County")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "verified_for_requested_county"
    assert payload["nationwide_completeness_claim"] is False
    assert payload["all_211_services_claim"] is False
    assert payload["operators"][0]["operator_id"] == "united_way_dane_county_211"
    assert payload["operators"][0]["public_contact"]["phone"] == "608-246-4357"
    assert payload["operators"][0]["service_categories"] == []


def test_civic_211_checklist_api_refuses_unlisted_county(client: TestClient) -> None:
    response = client.get("/api/civic/211/WI/Not%20a%20Wisconsin%20County/checklist")
    assert response.status_code == 404
    assert "not catalogued" in response.json()["detail"]


def test_civic_211_checklist_api_builds_rock_county_referral(client: TestClient) -> None:
    response = client.get("/api/civic/211/WI/Rock%20County/checklist")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "checklist_ready"
    assert payload["checklist"]["source_ids"] == ["united_way_dane_county_211"]
    assert payload["application_submitted"] is False
    assert payload["eligibility_determined"] is False


def test_civic_janesville_service_api_uses_city_scoped_sources(client: TestClient) -> None:
    response = client.get(
        "/api/civic/jurisdiction/US-WI-ROCK-JANESVILLE/checklist?lane=community_support"
    )
    assert response.status_code == 200
    payload = response.json()
    assert "wi-janesville-services" in payload["checklist"]["source_ids"]
    assert "wi-janesville-service-directory" in payload["checklist"]["source_ids"]
    assert payload["application_submitted"] is False


def test_civic_rock_county_procurement_api_uses_county_sources(client: TestClient) -> None:
    response = client.get(
        "/api/civic/jurisdiction/US-WI-ROCK/checklist?lane=government_contracts"
    )
    assert response.status_code == 200
    assert "wi-rock-purchasing" in response.json()["checklist"]["source_ids"]
    assert "wi-rock-current-bids" in response.json()["checklist"]["source_ids"]


def test_civic_navigator_portal_is_read_only_and_uses_api_routes(client: TestClient) -> None:
    response = client.get("/api/civic/portal")
    assert response.status_code == 200
    assert "Buddy Civic Navigator" in response.text
    assert "/api/civic/coverage/" in response.text
    assert "/api/civic/hierarchy/checklist" in response.text
    assert "does not submit forms" in response.text


def test_civic_hierarchy_checklist_searches_explicit_local_to_global_chain(client: TestClient) -> None:
    response = client.get(
        "/api/civic/hierarchy/checklist"
        "?jurisdiction_ids=US-WI-ROCK-JANESVILLE"
        "&jurisdiction_ids=US-WI-ROCK"
        "&jurisdiction_ids=US-WI"
        "&jurisdiction_ids=US"
        "&jurisdiction_ids=MULTI"
        "&lane=grants_and_funding"
    )
    assert response.status_code == 200
    checklist = response.json()["checklist"]
    assert checklist["jurisdiction_chain"] == [
        "US-WI-ROCK-JANESVILLE", "US-WI-ROCK", "US-WI", "US", "MULTI",
    ]
    assert "wi-rock-community-funding" in checklist["source_ids"]
    assert "wi-dwd-funding" in checklist["source_ids"]
    assert "us-grants-gov" in checklist["source_ids"]
    assert "multi-eu-grants" in checklist["source_ids"]
    assert "US-WI-ROCK-JANESVILLE" in checklist["unmapped_jurisdictions"]
    assert checklist["application_submitted"] is False
    assert checklist["eligibility_determined"] is False


def test_civic_hierarchy_checklist_rejects_unmapped_only_chain(client: TestClient) -> None:
    response = client.get(
        "/api/civic/hierarchy/checklist"
        "?jurisdiction_ids=UNMAPPED-PLACE"
        "&lane=public_benefits"
    )
    assert response.status_code == 404
    assert "no curated" in response.json()["detail"]
