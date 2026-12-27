from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_sandbox_soak_uses_cache_for_history_without_api_run_listing():
    workflow = (ROOT / ".github/workflows/buddy-24h-sandbox-soak.yml").read_text(encoding="utf-8")
    assert "actions/cache/restore@v4" in workflow
    assert "actions/cache/save@v4" in workflow
    assert "buddy-24h-soak-${{ github.run_id }}" in workflow
    assert "gh run list --workflow buddy-24h-sandbox-soak.yml" not in workflow
    assert "cancel-in-progress: false" in workflow
