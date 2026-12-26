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
    assert "-r requirements-ci-tools.txt" in install
    assert "jsonschema>=4.22,<5" in (ROOT / "requirements-ci-tools.txt").read_text(encoding="utf-8")
    assert "-r requirements-buddy-learning.txt" in install
    assert "soundfile>=0.12,<1" in install
    assert "Pillow>=10,<12" in install
    assert "scipy>=1.11,<2" in requirements
    assert "cryptography>=50.0.0,<51" in requirements


def test_all_declared_cryptography_install_paths_exclude_vulnerable_versions():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/fleet-runtime-truth.yml").read_text(encoding="utf-8")
    )
    steps = workflow["jobs"]["full-audit"]["steps"]
    install_commands = [
        str(step.get("run", ""))
        for step in steps
        if "pip install" in str(step.get("run", ""))
    ]
    assert install_commands
    assert all("-r requirements-ci-tools.txt" in command for command in install_commands)
    assert all("-r requirements-buddy-learning.txt" in command for command in install_commands)
    assert all("-r requirements-buddy-os.txt" in command for command in install_commands)
    dependency_files = [
        "requirements-ci-tools.txt",
        "requirements-media.txt",
        "requirements-vibe-studio.txt",
        "media_studio/pyproject.toml",
        ".github/workflows/media-voice-studio-phase2.yml",
        ".github/workflows/cap11-media-studio-phase1.yml",
        ".github/workflows/media-creator-pipeline.yml",
        "requirements-tools.txt",
        "requirements-foundry.txt",
        "requirements-buddy-learning.txt",
        "stages/05_model_foundry/requirements-foundry.txt",
        "study_packs/career_pathways/requirements.txt",
        ".github/workflows/buddy-dreamco-learning.yml",
        ".github/workflows/release-supply-chain-evidence.yml",
        ".github/workflows/foundry-training-preflight.yml",
        ".github/workflows/bootcamp-completion-stages.yml",
        ".github/workflows/foundry-distillation-cpu-tests.yml",
        ".github/workflows/secret-store-security.yml",
    ]
    for optional in [
        "stages/05_model_foundry/requirements-foundry-local.txt",
        "stages/05_model_foundry/requirements-foundry-local-worker.txt",
        "stages/05_model_foundry/requirements-foundry-preparation.txt",
    ]:
        if (ROOT / optional).exists():
            dependency_files.append(optional)

    for relative in dependency_files:
        path = ROOT / relative
        lines = [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if "cryptography" in line.lower() and not line.lstrip().startswith("#")
        ]
        assert lines, f"{relative} must declare its cryptography dependency"
        for line in lines:
            assert ">=50.0.0" in line and "<51" in line, f"{relative} has an unsafe cryptography range: {line}"

    ticketed_workflows = {
        ".github/workflows/foundry-ticketed-preparation.yml": [
            "stages/05_model_foundry/requirements-foundry-preparation.txt",
        ],
        ".github/workflows/foundry-ticketed-weight-training.yml": [
            "stages/05_model_foundry/requirements-foundry-local-worker.txt",
            "stages/05_model_foundry/requirements-foundry-local.txt",
        ],
    }
    for workflow_relative, candidates in ticketed_workflows.items():
        workflow_text = (ROOT / workflow_relative).read_text(encoding="utf-8")
        referenced = [item for item in candidates if f"-r {item}" in workflow_text]
        if referenced:
            assert all(item in dependency_files for item in referenced)
        else:
            inline = [
                line.strip()
                for line in workflow_text.splitlines()
                if "cryptography" in line.lower() and not line.lstrip().startswith("#")
            ]
            assert inline, f"{workflow_relative} must pin cryptography directly or use a declared requirements file"
            for line in inline:
                assert ">=50.0.0" in line and "<51" in line, f"{workflow_relative} has an unsafe cryptography range: {line}"

    audit_source = (ROOT / "tools/fleet_runtime_audit.py").read_text(encoding="utf-8")
    assert "deferred_generated_artifact_tests" in audit_source
    assert '"deferred_tests"' in audit_source
    assert "python_tests_fully_run" in audit_source
    workflow_text = (ROOT / ".github/workflows/fleet-runtime-truth.yml").read_text(encoding="utf-8")
    assert "deferred_only = row.get(\"verdict\") == \"partial\" and bool(row.get(\"deferred_tests\"))" in workflow_text
    assert "tests/test_run_prospectus.py" in audit_source
    assert "tests/test_file_prospectus.py" in audit_source
    assert any(
        step.get("name") == "Rebuild generated catalogs after full-audit status is written"
        for step in steps
    )
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    governed = package["scripts"]["test:governed"]
    assert governed.index("npx tsx tools/generate_bot_fleet_catalog.ts") < governed.index("node --import tsx --test")


def test_fleet_runtime_workflow_generates_public_engineering_catalog_before_link_checks():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/fleet-runtime-truth.yml").read_text(encoding="utf-8")
    )
    gate_steps = workflow["jobs"]["gate"]["steps"]
    generator_index = next(
        index for index, step in enumerate(gate_steps)
        if "python3 tools/build_engineering_scan_catalog.py" in str(step.get("run", ""))
    )
    link_index = next(
        index for index, step in enumerate(gate_steps)
        if step.get("name") == "All internal Pages links (regression vs baseline)"
    )
    assert generator_index < link_index

    full_steps = workflow["jobs"]["full-audit"]["steps"]
    refresh_names = {
        "Refresh generated evidence before the full folder audit",
        "Refresh generated evidence in isolated full-audit checkout",
        "Rebuild generated catalogs after full-audit status is written",
    }
    refresh_runs = [
        str(step.get("run", ""))
        for step in full_steps
        if step.get("name") in refresh_names
    ]
    assert len(refresh_runs) == len(refresh_names)
    assert all("python3 tools/build_engineering_scan_catalog.py" in run for run in refresh_runs)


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
    assert "ref: ${{ github.event.pull_request.head.sha || github.sha }}" in workflow_text
    assert "github.event.pull_request.head.ref" not in workflow_text


def test_buddy_success_generated_artifact_branch_workflow_is_manual_and_review_only():
    workflow_path = ROOT / ".github/workflows/buddy-success-generated-artifact-pr.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    workflow_text = workflow_path.read_text(encoding="utf-8")
    assert "workflow_dispatch:" in workflow_text
    assert workflow["permissions"]["contents"] == "read"
    publish = workflow["jobs"]["publish-generated-branch"]
    assert publish["if"] == "github.ref == 'refs/heads/main'"
    assert publish["permissions"]["contents"] == "write"
    assert "git push origin" in workflow_text
    assert "gh pr create" not in workflow_text
    assert "git push origin main" not in workflow_text
    assert "No merge or deployment was performed" in workflow_text
    assert "python tools/build_buddy_bootcamp_curriculum.py" in workflow_text
    assert "python tools/build_division_huggingface_taxonomy_map.py" in workflow_text
    assert "config/generated/buddy-bootcamp-curriculum.json" in workflow_text
    assert "config/generated/division-huggingface-taxonomy-map.json" in workflow_text
