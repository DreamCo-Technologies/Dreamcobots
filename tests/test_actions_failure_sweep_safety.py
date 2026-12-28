"""Regression tests for bounded, read-only catch-all failure evidence."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_failure_sweep_is_main_only_and_serialized():
    workflow_text = (ROOT / ".github/workflows/actions-failure-sweep.yml").read_text(
        encoding="utf-8"
    )
    workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
    assert workflow["on"]["push"]["branches"] == ["main"]
    assert "github.ref == 'refs/heads/main'" in workflow["jobs"]["sweep"]["if"]
    assert workflow["concurrency"]["cancel-in-progress"] == "false"


def test_failure_sweep_has_no_issue_creation_retry_or_dispatch_permissions():
    workflow_text = (ROOT / ".github/workflows/actions-failure-sweep.yml").read_text(
        encoding="utf-8"
    )
    workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
    assert workflow["permissions"] == {"actions": "read", "contents": "read"}
    assert "gh issue create" not in workflow_text
    assert "gh api --paginate" not in workflow_text
    assert "gh workflow run" not in workflow_text
    assert "actions-failure-sweep-checkpoint-v1" in workflow_text
    assert "sweep/current/checkpoint.json" in workflow_text
    assert "sweep/current/report.json" in workflow_text
    assert "--expect-checkpoint" in workflow_text
    assert "artifact-ids:" in workflow_text
    assert "steps.previous.outputs.artifact_id" in workflow_text
    assert "if: always()" in workflow_text
