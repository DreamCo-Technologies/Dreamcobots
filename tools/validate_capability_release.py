#!/usr/bin/env python3
"""Fail-closed release evidence aggregator for DreamCo model/capability candidates."""
from __future__ import annotations
import argparse, hashlib, hmac, json, os, re, subprocess, sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SHA256 = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")

class ReleaseValidationError(ValueError):
    pass

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def repo_file(root: Path, relative: str, label: str) -> Path:
    raw = Path(relative)
    if raw.is_absolute() or not raw.parts or ".." in raw.parts:
        raise ReleaseValidationError(f"{label}_path_must_be_repository_relative")
    path = (root / raw).resolve(strict=True)
    if root.resolve() not in path.parents or not path.is_file():
        raise ReleaseValidationError(f"{label}_missing_or_outside_repository")
    return path

def data_file(data_root: Path, relative: str, label: str) -> Path:
    raw = Path(relative)
    if raw.is_absolute() or not raw.parts or ".." in raw.parts:
        raise ReleaseValidationError(f"{label}_path_must_be_relative_to_private_data_root")
    path = (data_root / raw).resolve(strict=True)
    if data_root.resolve() not in path.parents or not path.is_file():
        raise ReleaseValidationError(f"{label}_missing_or_outside_private_data_root")
    return path

def read_json(path: Path, label: str) -> Any:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ReleaseValidationError(f"{label}_must_be_a_JSON_object")
        return value
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReleaseValidationError(f"{label}_invalid_json:{exc}") from exc

def validate_secret_scan(report: Any, expected_commit_sha: str | None = None) -> dict[str, Any]:
    if expected_commit_sha is not None:
        if (not isinstance(report, dict)
                or report.get("schema") != "dreamco.secret_scan_receipt.v1"
                or report.get("tested_commit_sha") != expected_commit_sha
                or report.get("tool") != "gitleaks"
                or not isinstance(report.get("tool_version"), str)
                or not report["tool_version"].strip()):
            raise ReleaseValidationError("secret_scan_receipt_must_bind_gitleaks_version_and_exact_tested_commit")
        findings = report.get("findings")
    else:
        findings = report.get("findings") if isinstance(report, dict) else report
    if not isinstance(findings, list):
        raise ReleaseValidationError("secret_scan_report_must_contain_a_gitleaks_findings_array")
    return {"status": "passed" if not findings else "blocked", "finding_count": len(findings),
            "tested_commit_sha": expected_commit_sha}

def validate_sbom(sbom: Any, expected_commit_sha: str | None = None) -> dict[str, Any]:
    if not isinstance(sbom, dict) or sbom.get("bomFormat") != "CycloneDX":
        raise ReleaseValidationError("SBOM_must_be_CycloneDX_JSON")
    if str(sbom.get("specVersion", "")) not in {"1.4", "1.5", "1.6"}:
        raise ReleaseValidationError("unsupported_CycloneDX_specVersion")
    components = sbom.get("components")
    if not isinstance(components, list) or not components:
        raise ReleaseValidationError("SBOM_must_contain_nonempty_components")
    if any(not isinstance(x, dict) or not x.get("name") or not x.get("type") for x in components):
        raise ReleaseValidationError("SBOM_component_missing_name_or_type")
    if expected_commit_sha is not None:
        properties = sbom.get("metadata", {}).get("properties", [])
        commit_properties = [item.get("value") for item in properties
                             if isinstance(item, dict) and item.get("name") == "dreamco:tested_commit_sha"]
        if commit_properties != [expected_commit_sha]:
            raise ReleaseValidationError("SBOM_must_bind_exact_tested_commit_sha")
    return {"status": "passed", "component_count": len(components), "format": "CycloneDX",
            "spec_version": sbom["specVersion"], "tested_commit_sha": expected_commit_sha}

def validate_grype_report(report: Any) -> dict[str, Any]:
    if not isinstance(report, dict):
        raise ReleaseValidationError("grype_report_must_be_a_JSON_object")
    descriptor = report.get("descriptor")
    source = report.get("source")
    matches = report.get("matches")
    if (not isinstance(descriptor, dict) or descriptor.get("name") != "grype"
            or not isinstance(descriptor.get("version"), str) or not descriptor["version"].strip()):
        raise ReleaseValidationError("grype_report_must_identify_tool_and_version")
    if not isinstance(source, dict) or source.get("type") != "sbom":
        raise ReleaseValidationError("grype_report_must_scan_a_CycloneDX_SBOM")
    if not isinstance(matches, list) or any(not isinstance(item, dict) for item in matches):
        raise ReleaseValidationError("grype_report_must_contain_a_matches_array")
    high_count = sum(
        1 for item in matches
        if str(((item.get("vulnerability") or {}).get("severity", ""))).strip().lower() == "high"
    )
    critical_count = sum(
        1 for item in matches
        if str(((item.get("vulnerability") or {}).get("severity", ""))).strip().lower() == "critical"
    )
    if high_count or critical_count:
        raise ReleaseValidationError("grype_high_or_critical_vulnerabilities_present")
    return {"status": "passed", "match_count": len(matches), "high_count": 0,
            "critical_count": 0, "tool_version": descriptor["version"]}


def add_check(checks: list[dict[str, Any]], name: str, passed: bool, detail: Any) -> None:
    checks.append({"id": name, "status": "pass" if passed else "fail", "detail": detail})

def require_verified_attestation(result: Any) -> dict[str, Any]:
    if not isinstance(result, dict) or result.get("status") != "verified":
        raise ReleaseValidationError("independent_ed25519_holdout_attestation_failed")
    return result


def require_release_hmac(release_channel: str, key: str | None) -> None:
    if release_channel == "commercial" and not key:
        raise ReleaseValidationError("commercial_release_evidence_requires_DREAMCO_RELEASE_EVIDENCE_HMAC_KEY")

def select_dataset_evidence(dataset_request: dict[str, Any], approved: list[dict[str, Any]]) -> tuple[list[str], list[dict[str, str]], str]:
    requested = dataset_request.get("dataset_ids")
    legacy_single = not requested
    if legacy_single:
        requested = [dataset_request.get("dataset_id")]
    if not isinstance(requested, list) or not requested or any(not isinstance(item, str) or not item.strip() for item in requested):
        raise ReleaseValidationError("dataset_id_or_nonempty_dataset_ids_required")
    if len(set(requested)) != len(requested):
        raise ReleaseValidationError("dataset_ids_must_be_unique")
    dataset_map = {row.get("dataset_id"): row for row in approved}
    selected = []
    for dataset_id in sorted(requested):
        row = dataset_map.get(dataset_id)
        if row is None:
            raise ReleaseValidationError(f"selected_dataset_not_rights_approved_or_integrity_verified:{dataset_id}")
        digest = str(row.get("sha256", "")).lower()
        if not SHA256.fullmatch(digest):
            raise ReleaseValidationError(f"selected_dataset_sha256_invalid:{dataset_id}")
        selected.append({"dataset_id": dataset_id, "sha256": digest})
    if legacy_single:
        aggregate = selected[0]["sha256"]
    else:
        canonical = json.dumps(selected, sort_keys=True, separators=(",", ":")).encode("utf-8")
        aggregate = hashlib.sha256(canonical).hexdigest()
    return sorted(requested), selected, aggregate


def validate_release(root: Path, manifest_path: Path, data_root: Path) -> dict[str, Any]:
    root = root.resolve()
    if manifest_path.is_absolute():
        resolved_manifest = manifest_path.resolve(strict=True)
    else:
        resolved_manifest = (root / manifest_path).resolve(strict=True)
    if root not in resolved_manifest.parents:
        raise ReleaseValidationError("release_request_manifest_must_be_inside_repository")
    request = read_json(resolved_manifest, "release_request")
    if request.get("schema") != "dreamco.capability_release_request.v1":
        raise ReleaseValidationError("unsupported_release_request_schema")
    if request.get("release_channel") not in {"private", "commercial"}:
        raise ReleaseValidationError("release_channel_must_be_private_or_commercial")
    if not isinstance(request.get("release_id"), str) or not request["release_id"].strip():
        raise ReleaseValidationError("release_id_required")
    if not COMMIT.fullmatch(str(request.get("tested_commit_sha", ""))):
        raise ReleaseValidationError("tested_commit_sha_must_be_full_git_sha")
    actual_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
    if actual_commit != request["tested_commit_sha"]:
        raise ReleaseValidationError("release_request_tested_commit_does_not_match_current_checkout")
    checks: list[dict[str, Any]] = []
    refs: dict[str, dict[str, str]] = {}

    # Dataset rights and immutable source evidence reuse the model-foundry validator.
    dataset_ref = repo_file(root, request["dataset"]["manifest_path"], "dataset_manifest")
    dataset_manifest = read_json(dataset_ref, "dataset_manifest")
    from buddy.learning.model_foundry import validate_manifest
    approved = validate_manifest(dataset_manifest, data_root.resolve())
    dataset_ids, selected_datasets, selected_dataset_sha256 = select_dataset_evidence(request["dataset"], approved)
    add_check(checks, "dataset_rights_hash_and_local_evidence", True,
              {"selected_dataset_ids": dataset_ids, "verified_local_files": True})
    refs["dataset_manifest"] = {"path": str(dataset_ref.relative_to(root)), "sha256": sha256_file(dataset_ref)}

    # Model candidate and binary hashes reuse the existing model release-candidate format.
    model_ref = repo_file(root, request["model"]["candidate_path"], "model_candidate")
    model = read_json(model_ref, "model_candidate")
    if model.get("schema") != "dreamco.model_release_candidate.v1":
        raise ReleaseValidationError("model_candidate_schema_mismatch")
    checkpoint_ref = data_file(data_root.resolve(), request["model"]["checkpoint_path"], "checkpoint")
    tokenizer_ref = data_file(data_root.resolve(), request["model"]["tokenizer_path"], "tokenizer")
    integrity = model.get("artifact_integrity", {})
    weights_hash, tokenizer_hash = sha256_file(checkpoint_ref), sha256_file(tokenizer_ref)
    provenance = model.get("dataset_provenance", {})
    has_dataset_ids = isinstance(provenance.get("dataset_ids"), list) and bool(provenance.get("dataset_ids"))
    has_legacy_dataset_id = isinstance(provenance.get("dataset_id"), str) and bool(provenance.get("dataset_id"))
    provenance_ids = sorted(provenance.get("dataset_ids", [])) if has_dataset_ids else ([provenance.get("dataset_id")] if has_legacy_dataset_id else [])
    model_ok = (
        integrity.get("checkpoint_sha256") == weights_hash == model.get("weights_sha256")
        and integrity.get("tokenizer_sha256") == tokenizer_hash == model.get("tokenizer_sha256")
        and has_dataset_ids != has_legacy_dataset_id
        and provenance_ids == dataset_ids
        and provenance.get("dataset_sha256") == selected_dataset_sha256
        and model.get("evaluation", {}).get("status") == "PASSED"
        and model.get("evaluation", {}).get("holdout_independent") is True
        and model.get("release_status") == "candidate_requires_human_release_review"
        and all(model.get("permissions", {}).get(k) is True for k in ("training", "commercial_model_use", "derivative_models", "redistribution"))
    )
    add_check(checks, "model_candidate_checkpoint_tokenizer_and_dataset_lineage", model_ok,
              "candidate hashes, rights, lineage and independent evaluation verified" if model_ok else "model candidate or artifact lineage mismatch")
    refs["model_candidate"] = {"path": str(model_ref.relative_to(root)), "sha256": sha256_file(model_ref)}
    refs["checkpoint"] = {"sha256": weights_hash, "storage": "private_data_root"}
    refs["tokenizer"] = {"sha256": tokenizer_hash, "storage": "private_data_root"}
    if not model_ok:
        raise ReleaseValidationError("model_candidate_artifact_or_rights_validation_failed")

    # Reuse the existing ten-check dataset license/provenance gate report.
    license_ref = repo_file(root, request["license_gate_report_path"], "license_gate_report")
    license_report = read_json(license_ref, "license_gate_report")
    accepted = {"approved_for_sale"} if request["release_channel"] == "commercial" else {"approved_for_sale", "approved_for_private_use"}
    license_ok = license_report.get("outcome") in accepted and not license_report.get("failed_checks")
    add_check(checks, "license_provenance_and_owner_approval", license_ok,
              {"outcome": license_report.get("outcome"), "failed_checks": license_report.get("failed_checks", [])})
    refs["license_gate_report"] = {"path": str(license_ref.relative_to(root)), "sha256": sha256_file(license_ref)}
    if not license_ok:
        raise ReleaseValidationError("license_provenance_gate_did_not_approve_release_channel")

    secret_ref = repo_file(root, request["secret_scan_report_path"], "secret_scan_report")
    secret_summary = validate_secret_scan(json.loads(secret_ref.read_text(encoding="utf-8")), request["tested_commit_sha"])
    add_check(checks, "secret_scan", secret_summary["finding_count"] == 0, secret_summary)
    refs["secret_scan_report"] = {"path": str(secret_ref.relative_to(root)), "sha256": sha256_file(secret_ref)}
    if secret_summary["finding_count"]:
        raise ReleaseValidationError("secret_scan_findings_block_release")

    sbom_ref = repo_file(root, request["sbom_path"], "sbom")
    sbom_summary = validate_sbom(read_json(sbom_ref, "sbom"), request["tested_commit_sha"])
    add_check(checks, "cyclonedx_sbom", True, sbom_summary)
    refs["sbom"] = {"path": str(sbom_ref.relative_to(root)), "sha256": sha256_file(sbom_ref)}

    # Require the existing repeated division benchmark contract and its separate Ed25519 holdout review.
    plan_ref = repo_file(root, request["benchmark"]["plan_path"], "benchmark_plan")
    evidence_ref = repo_file(root, request["benchmark"]["evidence_path"], "benchmark_evidence")
    plan, evidence = read_json(plan_ref, "benchmark_plan"), read_json(evidence_ref, "benchmark_evidence")
    from buddy.benchmarks.division_benchmark_contract import validate_benchmark_evidence
    benchmark_gate = validate_benchmark_evidence(plan, evidence)
    benchmark_ok = (benchmark_gate.get("passed") is True and benchmark_gate.get("certified") is False
        and plan.get("masterbot_id") == model.get("division_id")
        and plan.get("model_version") == model.get("version")
        and plan.get("weights_sha256") == model.get("weights_sha256"))
    add_check(checks, "division_benchmark_suites_and_repeated_runs", benchmark_ok,
              {"status": benchmark_gate.get("status"), "issues": benchmark_gate.get("issues", [])})
    refs["benchmark_plan"] = {"path": str(plan_ref.relative_to(root)), "sha256": sha256_file(plan_ref)}
    refs["benchmark_evidence"] = {"path": str(evidence_ref.relative_to(root)), "sha256": sha256_file(evidence_ref)}
    if not benchmark_ok:
        raise ReleaseValidationError("division_benchmark_evidence_failed")

    att = request["independent_attestation"]
    attestation_ref = repo_file(root, att["attestation_path"], "independent_attestation")
    signature_ref = repo_file(root, att["signature_path"], "independent_signature")
    public_key_ref = repo_file(root, att["public_key_path"], "independent_public_key")
    from tools.verify_capability_release_attestation import verify_attestation
    attestation_result = verify_attestation(attestation_ref, signature_ref, public_key_ref, model, evidence, evidence_ref)
    attestation_ok = require_verified_attestation(attestation_result).get("status") == "verified"
    add_check(checks, "independent_ed25519_holdout_attestation", attestation_ok,
              "signature, exact model identity, checkpoint, training/holdout split and benchmark evidence verified")
    if not attestation_ok:
        raise ReleaseValidationError("independent_ed25519_holdout_attestation_failed")
    for key, path in (("independent_attestation", attestation_ref), ("independent_signature", signature_ref),
                      ("independent_public_key", public_key_ref)):
        refs[key] = {"path": str(path.relative_to(root)), "sha256": sha256_file(path)}
    # Existing frontier verifier is the only authority for a claimable frontier comparison.
    frontier_bundle_ref = repo_file(root, request["frontier"]["bundle_path"], "frontier_bundle")
    frontier_suite_ref = repo_file(root, request["frontier"]["suite_path"], "frontier_suite")
    frontier_bundle = read_json(frontier_bundle_ref, "frontier_bundle")
    frontier_suite = read_json(frontier_suite_ref, "frontier_suite")
    frontier_suite["suite_hash"] = sha256_file(frontier_suite_ref)
    from tools.verify_frontier_evidence import assess
    frontier_result = assess(frontier_bundle, frontier_suite)
    frontier_ok = frontier_result.get("claimable") is True and frontier_result.get("independent_learning_proven") is True
    add_check(checks, "frontier_comparison_evidence", frontier_ok,
              {"status": frontier_result.get("status"), "run_count": frontier_result.get("run_count"), "errors": frontier_result.get("errors", [])})
    refs["frontier_bundle"] = {"path": str(frontier_bundle_ref.relative_to(root)), "sha256": sha256_file(frontier_bundle_ref)}
    refs["frontier_suite"] = {"path": str(frontier_suite_ref.relative_to(root)), "sha256": sha256_file(frontier_suite_ref)}
    if not frontier_ok:
        raise ReleaseValidationError("frontier_comparison_not_independently_verified")

    result = {
        "schema": "dreamco.capability_release_evidence.v1",
        "release_id": request["release_id"],
        "release_channel": request["release_channel"],
        "tested_commit_sha": request["tested_commit_sha"],
        "model_id": model["model_id"],
        "model_version": model["version"],
        "division_id": model["division_id"],
        "dataset_id": dataset_ids[0] if len(dataset_ids) == 1 else None,
        "dataset_ids": dataset_ids,
        "training_dataset_sha256": selected_dataset_sha256,
        "status": "eligible_for_human_release_review",
        "checks": checks,
        "artifact_refs": refs,
        "release_authorized": False,
        "deployment_performed": False,
        "storefront_listing": False,
        "mastery_claimed": False,
        "attestation_status": "unsigned",
    }
    key = os.environ.get("DREAMCO_RELEASE_EVIDENCE_HMAC_KEY")
    require_release_hmac(request["release_channel"], key)
    if key:
        result["attestation_status"] = "hmac_signed"
        canonical = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
        result["hmac_sha256"] = hmac.new(key.encode(), canonical, hashlib.sha256).hexdigest()
    return result

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True, help="private local data root; never copied into the evidence package")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = validate_release(ROOT, args.manifest, args.data_root)
    except (ReleaseValidationError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, ImportError, subprocess.CalledProcessError) as exc:
        if args.output.exists() or args.output.is_symlink():
            print("BLOCKED: refusing to overwrite release evidence", file=sys.stderr)
            return 2
        blocked = {"schema": "dreamco.capability_release_evidence.v1", "status": "blocked", "blocking_reason": str(exc), "release_authorized": False, "deployment_performed": False, "storefront_listing": False, "mastery_claimed": False}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(blocked, indent=2) + chr(10), encoding="utf-8")
        print(json.dumps(blocked, indent=2))
        return 1
    if args.output.exists() or args.output.is_symlink():
        print("BLOCKED: refusing to overwrite release evidence", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in {"checks", "artifact_refs", "hmac_sha256"}}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
