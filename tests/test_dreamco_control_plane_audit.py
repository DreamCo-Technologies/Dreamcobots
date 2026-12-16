from pathlib import Path

from tools.audit_dreamco_control_plane import (
    classify_workflow,
    inventory,
    workflow_inventory,
)


def test_workflow_classifier_groups_major_operating_systems():
    assert (
        classify_workflow("Buddy Model Training", ".github/workflows/model-train.yml")
        == "training_and_model_evaluation"
    )
    assert (
        classify_workflow("Security Scan", ".github/workflows/security-scan.yml")
        == "security_and_supply_chain"
    )
    assert (
        classify_workflow(
            "Deploy Production", ".github/workflows/deploy-production.yml"
        )
        == "release_and_deployment"
    )


def test_workflow_inventory_includes_hidden_github_directory(tmp_path: Path):
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "model-train.yml").write_text(
        "name: Buddy Model Training\non:\n  workflow_dispatch:\njobs: {}\n",
        encoding="utf-8",
    )
    report = workflow_inventory(tmp_path)
    assert report["workflow_count"] == 1
    assert report["workflows"][0]["path"] == ".github/workflows/model-train.yml"
    assert report["system_groups"]["training_and_model_evaluation"] == 1


def test_repository_inventory_hashes_files_and_reports_source_counts(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "module.py").write_text("print('hello')\n", encoding="utf-8")
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(
        "name: CI\n", encoding="utf-8"
    )
    report = inventory(tmp_path)
    assert report["file_count"] == 2
    assert report["source_file_count"] == 1
    assert len(report["inventory_sha256"]) == 64
