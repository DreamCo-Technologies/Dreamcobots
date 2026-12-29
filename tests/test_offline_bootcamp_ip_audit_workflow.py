from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/offline-bootcamp-ip-audit.yml"


def test_push_audit_runs_full_cleanroom_only_when_curriculum_or_references_change():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert 'git diff --name-only "${GITHUB_EVENT_BEFORE}" "${GITHUB_SHA}"' in source
    assert "^(data/bootcamp/|data/external_refs/)" in source
    assert "make audit-ip-offline" in source
    assert "python scripts/run_ip_audit.py --skip-hub --tests-only" in source


def test_manual_dispatch_keeps_full_cleanroom_audit_fail_closed():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "workflow_dispatch:" in source
    audit_step = source.split("- name: Run offline IP audit", 1)[1].split("\n      - name:", 1)[0]
    # Without a base ref or a previous SHA (manual dispatch), the full audit must run.
    assert audit_step.rstrip().endswith("else\n            make audit-ip-offline\n          fi")
    assert "continue-on-error" not in audit_step
