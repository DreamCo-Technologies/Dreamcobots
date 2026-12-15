from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_continuous_repair_uses_supported_github_cli_run_fields():
    workflow = (ROOT / ".github/workflows/buddy-continuous-repair.yml").read_text(encoding="utf-8")
    assert "--json databaseId,name,conclusion,headSha,url,jobs" in workflow
    assert "htmlUrl" not in workflow
    assert "actions: read" in workflow
    assert "FAILED_RUN_ID" in workflow
