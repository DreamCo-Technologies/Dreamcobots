"""Prevent scheduled/manual Actions runs from being cancelled by commit-triggered runs."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = (
    ".github/workflows/codeql.yml",
    ".github/workflows/repository-test-matrix.yml",
    ".github/workflows/dreamco-free-ci.yml",
    ".github/workflows/pr-quality-gate.yml",
)
EXPECTED_CANCEL_POLICY = "${{ github.event_name == 'push' || github.event_name == 'pull_request' }}"


def test_commit_concurrency_isolated_from_other_event_types():
    for relative in WORKFLOWS:
        workflow = yaml.load((ROOT / relative).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        concurrency = workflow["concurrency"]
        assert "github.workflow" in concurrency["group"], relative
        assert "github.event_name" in concurrency["group"], relative
        assert concurrency["cancel-in-progress"] == EXPECTED_CANCEL_POLICY, relative
