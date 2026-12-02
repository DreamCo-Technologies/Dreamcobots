import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_fleet_runtime_full_audit_installs_scipy_from_declared_learning_requirements():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/fleet-runtime-truth.yml").read_text(encoding="utf-8")
    )
    steps = workflow["jobs"]["full-audit"]["steps"]
    install = next(
        str(step["run"])
        for step in steps
        if "pip install" in str(step.get("run", ""))
    )
    requirements = (ROOT / "requirements-buddy-learning.txt").read_text(encoding="utf-8")
    assert "-r requirements-buddy-learning.txt" in install
    assert "soundfile>=0.12,<1" in install
    assert "Pillow>=10,<12" in install
    assert "scipy>=1.11,<2" in requirements
    assert "cryptography>=42,<50" in requirements
    audit_source = (ROOT / "tools/fleet_runtime_audit.py").read_text(encoding="utf-8")
    assert "deferred_generated_artifact_tests" in audit_source
    assert '"deferred_tests"' in audit_source
    assert "python_tests_fully_run" in audit_source
    workflow_text = (ROOT / ".github/workflows/fleet-runtime-truth.yml").read_text(encoding="utf-8")
    assert "deferred_only = row.get(\"verdict\") == \"partial\" and bool(row.get(\"deferred_tests\"))" in workflow_text
    assert "tests/test_run_prospectus.py" in audit_source
    assert "tests/test_file_prospectus.py" in audit_source
    assert any(
        step.get("name") == "Rebuild and verify prospectuses after full-audit status is written"
        for step in steps
    )
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    governed = package["scripts"]["test:governed"]
    assert governed.index("npx tsx tools/generate_bot_fleet_catalog.ts") < governed.index("node --import tsx --test")



def test_repository_test_matrix_keeps_generated_registry_read_only_on_prs():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/repository-test-matrix.yml").read_text(encoding="utf-8")
    )
    assert workflow["permissions"]["contents"] == "read"
    steps = workflow["jobs"]["governed-local-tests"]["steps"]
    names = [step.get("name", "") for step in steps]
    assert "Commit regenerated repository registry to this PR branch" not in names
    assert any(step.get("name") == "Keep generated repository registry as inspectable CI evidence" for step in steps)
    workflow_text = (ROOT / ".github/workflows/repository-test-matrix.yml").read_text(encoding="utf-8")
    assert "git push origin" not in workflow_text
