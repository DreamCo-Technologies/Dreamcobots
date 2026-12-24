from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/dreamco-safe-formatter.yml"


def test_formatter_push_dispatches_exact_head_verification():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "Dispatch exact-head formatter verification" in source
    assert "gh workflow run dreamco-safe-formatter.yml" in source
    assert "actions: write" in source
    assert "format-check-dispatched-head:" in source
    assert (
        "github.event_name == 'workflow_dispatch' && inputs.pr_number != ''" in source
    )
    assert '--ref "$HEAD_REF"' in source
    assert "ref: ${{ steps.target.outputs.head_sha }}" in source
    assert "ruff check" in source
    assert "ruff format --check" in source
    assert "black --check" in source
