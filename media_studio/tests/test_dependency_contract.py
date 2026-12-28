from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[2]


def test_media_studio_api_extra_declares_fastapi():
    project = tomllib.loads((ROOT / "media_studio/pyproject.toml").read_text(encoding="utf-8"))
    assert "fastapi>=0.115,<1" in project["project"]["optional-dependencies"]["api"]


def test_media_studio_test_requirements_include_testclient_transport():
    requirements = (ROOT / "media_studio/requirements-dev.txt").read_text(encoding="utf-8").splitlines()
    normalized = [line.strip().lower() for line in requirements if line.strip() and not line.lstrip().startswith("#")]
    assert any(line.startswith("pytest") for line in normalized)
    assert any(line.startswith("httpx") for line in normalized)
