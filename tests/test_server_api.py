from __future__ import annotations

import io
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
    response = client.get("/api/vibe/download/software/safe_project")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        names = bundle.namelist()
        assert "safe_project/README.md" in names
        assert all(".env" not in name and not name.endswith(".pem") for name in names)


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
