"""Tests for Workstream 6 capability profiles, evidence lifecycle and stack matching."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import pytest
from buddy.knowledge.capability_library import CapabilityEvidenceError, CapabilityLibrary, TechnologyProfile, seed_core_capability_library


def profile(tech_id="pkg-demo", category="package", stage="researched", **overrides):
    values = dict(
        tech_id=tech_id, name="Demo Toolkit", category=category,
        description="Offline Python backend API toolkit for data validation",
        human_use_cases=["backend APIs", "data validation"], buildable_software=["REST API"],
        compatible_with=["Python"], strengths=["simple"], weaknesses=["limited ecosystem"],
        performance_notes="Must be benchmarked on target workload.",
        security_notes="Pin dependencies and review advisories.", dependencies=[],
        license_spdx="MIT", learning_difficulty="beginner", install_command="pip install demo-toolkit",
        hardware_requirements="Any", cost_model="Free", alternatives=[],
        official_docs_url="https://example.org/docs", examples=["validation example"],
        verification_stage=stage, offline_capable=True, tags=["python", "api", "offline"],
        supported_platforms=["linux"], min_ram_gb=1.0)
    values.update(overrides)
    return TechnologyProfile(**values)


def write_receipt(root: Path, tech_id: str, stage: str, result="passed") -> str:
    artifact = root / f"{tech_id}-{stage}.artifact"
    artifact.write_bytes(f"artifact:{tech_id}:{stage}".encode())
    path = root / f"{tech_id}-{stage}.json"
    path.write_text(json.dumps({
        "schema": "dreamco.capability_evidence.v1", "tech_id": tech_id, "stage": stage,
        "result": result, "run_id": f"ci-{stage}-001", "commit_sha": "a" * 40,
        "artifact_ref": artifact.name, "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
    }), encoding="utf-8")
    return path.name


def promote_all(lib: CapabilityLibrary, root: Path, tech_id: str) -> None:
    for stage in ("documented", "installed", "tested", "benchmarked", "verified"):
        ref = write_receipt(root, tech_id, stage)
        lib.record_verification(tech_id=tech_id, new_stage=stage, evidence_ref=ref,
                                tested_capabilities=["api_validation"] if stage == "tested" else [])


def test_registration_cannot_claim_tested_or_verified(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    with pytest.raises(ValueError, match="only researched"):
        lib.register_technology(profile(stage="verified", evidence_ref="tests/pass.json"))
    with pytest.raises(ValueError, match="only researched"):
        lib.register_technology(profile(stage="tested", evidence_ref="tests/pass.json"))


def test_evidence_receipts_gate_monotonic_one_step_promotions(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    lib.register_technology(profile())
    with pytest.raises(CapabilityEvidenceError):
        lib.record_verification(tech_id="pkg-demo", new_stage="documented", evidence_ref="missing.json")
    promote_all(lib, tmp_path, "pkg-demo")
    saved = lib.get_technology("pkg-demo")
    assert saved["verification_stage"] == "verified"
    assert saved["verified_at"] is not None
    assert saved["tested_capabilities"] == ["api_validation"]
    with pytest.raises(ValueError, match="exactly one stage"):
        lib.record_verification(tech_id="pkg-demo", new_stage="tested",
                                evidence_ref=write_receipt(tmp_path, "pkg-demo", "tested"))


def test_failed_or_mismatched_receipts_never_promote(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    lib.register_technology(profile())
    bad = write_receipt(tmp_path, "pkg-demo", "documented", result="failed")
    with pytest.raises(CapabilityEvidenceError, match="passing"):
        lib.record_verification(tech_id="pkg-demo", new_stage="documented", evidence_ref=bad)
    mismatch = write_receipt(tmp_path, "other-tech", "documented")
    with pytest.raises(CapabilityEvidenceError, match="does not match"):
        lib.record_verification(tech_id="pkg-demo", new_stage="documented", evidence_ref=mismatch)
    assert lib.get_technology("pkg-demo")["verification_stage"] == "researched"


def test_evidence_path_traversal_is_rejected(tmp_path):
    evidence_root = tmp_path / "receipts"
    evidence_root.mkdir()
    (tmp_path / "outside.json").write_text("{}", encoding="utf-8")
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=evidence_root)
    lib.register_technology(profile())
    with pytest.raises(CapabilityEvidenceError, match="inside the evidence root"):
        lib.record_verification(tech_id="pkg-demo", new_stage="documented", evidence_ref="../outside.json")


def test_stack_matcher_applies_license_offline_hardware_constraints(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    assert seed_core_capability_library(lib) == 6
    seeded_ids = {row["tech_id"] for row in lib.search()}
    assert {"lang-python", "lang-typescript", "db-sqlite", "fw-fastapi", "pkg-pytorch", "pkg-playwright"} <= seeded_ids
    lib.register_technology(profile("fw-fastapi", "framework", name="FastAPI",
        description="Python backend REST API framework", license_spdx="MIT", min_ram_gb=0.5))
    lib.register_technology(profile("pkg-pytorch", "package", name="PyTorch",
        description="Python AI neural network model training package", license_spdx="BSD-3-Clause",
        min_ram_gb=4.0))
    result = lib.match_project_stack(
        project_brief="Build an offline Python backend REST API with a local database and AI neural training",
        offline_only=True, allowed_licenses={"PSF-2.0", "MIT", "Public-Domain", "BSD-3-Clause"},
        platform="linux", available_ram_gb=8.0)
    stack = result["recommended_stack"]
    assert stack["language"]["profile"]["tech_id"] == "lang-python"
    assert stack["framework"]["profile"]["tech_id"] == "fw-fastapi"
    assert stack["database"]["profile"]["tech_id"] == "db-sqlite"
    package_ids = [entry["profile"]["tech_id"] for entry in stack["packages"]]
    assert "pkg-pytorch" in package_ids
    assert result["stack_complete"] is True
    assert result["catalog_scope"] == "registered_profiles_only_not_worldwide_complete"
    constrained = lib.match_project_stack(
        project_brief="Build an offline Python backend REST API with local SQL database and PyTorch AI neural training",
        offline_only=True, allowed_licenses={"PSF-2.0", "MIT", "Public-Domain", "BSD-3-Clause"},
        platform="linux", available_ram_gb=2.0)
    constrained_package_ids = [entry["profile"]["tech_id"] for entry in constrained["recommended_stack"]["packages"]]
    assert "pkg-pytorch" not in constrained_package_ids
    assert constrained["excluded_by_constraints"]["hardware"] >= 1


def test_stack_matcher_rejects_incompatible_frameworks(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    lib.register_technology(profile("lang-python", "language", name="Python",
        description="Python programming language for backend APIs",
        compatible_with=["FastAPI", "SQLite"]))
    lib.register_technology(profile("fw-django-ruby", "framework", name="Django",
        description="Django Python backend API framework",
        compatible_with=["Ruby"]))
    lib.register_technology(profile("db-sqlite", "database", name="SQLite",
        description="Local SQL database for Python applications",
        compatible_with=["Python"]))
    result = lib.match_project_stack(project_brief="Python Django backend API with SQLite")
    assert result["recommended_stack"]["framework"] is None
    assert "framework" in result["missing_core_layers"]
    assert result["excluded_by_constraints"]["incompatible"] >= 1


def test_existing_531_seed_candidates_remain_separate_and_unverified(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    assert lib.import_seed_candidates() == 531
    assert lib.candidate_count() == 531
    matches = lib.search_candidates("React")
    assert matches
    assert all(row["status"] == "seed_candidate_unverified" for row in matches)
    assert all(row["rights"]["execution"] == "prohibited_by_seed_catalog" for row in matches)
    assert all(row["rights"]["download"] == "pending" for row in matches)
    assert all(row["rights"]["evaluation"] == "pending" for row in matches)
    assert all(row["rights"]["training"] == "pending" for row in matches)
    assert lib.search(category="package") == []


def test_require_verified_means_verified_not_merely_tested(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    lib.register_technology(profile("pkg-demo", stage="researched"))
    result = lib.match_project_stack(project_brief="Python backend API", require_verified=True)
    assert result["matched_total"] == 0
    assert result["stack_complete"] is False


def test_metadata_update_does_not_erase_existing_evidence(tmp_path):
    lib = CapabilityLibrary(tmp_path / "catalog.sqlite3", evidence_root=tmp_path)
    lib.register_technology(profile())
    promote_all(lib, tmp_path, "pkg-demo")
    updated = profile(description="Updated description while preserving verification")
    saved = lib.register_technology(updated)
    assert saved["verification_stage"] == "verified"
    current = lib.get_technology("pkg-demo")
    assert current["verification_stage"] == "verified"
    assert current["evidence_ref"].endswith("verified.json")
    assert lib.search(query="updated", min_stage="verified")[0]["tech_id"] == "pkg-demo"
