#!/usr/bin/env python3
"""Build an honest 65-MasterBot benchmark, holdout and frontier-comparison readiness plan."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

def read_json(root: Path, relative: str) -> dict[str, Any]:
    value = json.loads((root / relative).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{relative} must contain a JSON object")
    return value

def build_plan(root: Path = ROOT) -> dict[str, Any]:
    training_policy = read_json(root, "config/division-model-training-policy.json")
    training_section = training_policy.get("training") or {}
    student_section = training_policy.get("student_size") or {}
    adapter_section = training_section.get("adapter_methods") or {}
    training_policy_ok = (
        student_section.get("initial_parameter_target") == 45000000
        and training_section.get("qualifying_parameter_count") == 45000000
        and training_section.get("qualifying_training_scope") == "all_model_parameters_full_weight"
        and adapter_section.get("qualifies_as_independent_45m_model") is False
        and "full-weight" in str(training_section.get("strategy", "")).lower()
    )
    resource_map = read_json(root, "config/generated/division-resource-readiness-map.json")
    resource_strategy = str((resource_map.get("resource_contract") or {}).get("model_strategy", ""))
    resource_strategy_ok = (
        "65 canonical MasterBots" in resource_strategy
        and "45,000,000-parameter full-weight model" in resource_strategy
        and "No shared trainable weights" in resource_strategy
        and "adapter-only substitutes count toward the 65" in resource_strategy
    )
    global_blockers = []
    if not training_policy_ok:
        global_blockers.append("model_training_policy_not_65_independent_45m_full_weight")
    if not resource_strategy_ok:
        global_blockers.append("division_resource_strategy_not_65_independent_45m_full_weight")
    registry = read_json(root, "config/masterbot-65-registry.json")
    adapter_map = read_json(root, "config/benchmark-adapter-map.json")
    model_inventory = read_json(root, "config/verified-model-inventory.json")
    frontier_suite_path = root / "config/frontier-evidence-suite.json"
    frontier_suite = json.loads(frontier_suite_path.read_text(encoding="utf-8"))
    frontier_bundle = read_json(root, "evidence/frontier/current-status.bundle.json")
    divisions = registry.get("divisions", [])
    if registry.get("canonical_count") != 65 or len(divisions) != 65:
        raise ValueError("canonical MasterBot registry must contain exactly 65 entries")
    ids = [row.get("id") for row in divisions]
    names = [row.get("name") for row in divisions]
    if set(ids) != set(range(1, 66)) or len(set(names)) != 65:
        raise ValueError("canonical MasterBot registry identity mismatch")
    routes = adapter_map.get("routing", [])
    route_by_id = {int(row["division"]): row for row in routes}
    if len(route_by_id) != len(routes) or any(i not in range(1, 66) for i in route_by_id):
        raise ValueError("benchmark adapter map contains duplicate or noncanonical division IDs")
    models = model_inventory.get("models", [])
    if not isinstance(models, list):
        raise ValueError("verified model inventory models must be an array")
    evidence_index_path = root / "config/generated/division-benchmark-evidence-index.json"
    evidence_index = json.loads(evidence_index_path.read_text(encoding="utf-8")) if evidence_index_path.is_file() else {"records": []}
    evidence_rows = evidence_index.get("records", [])
    if not isinstance(evidence_rows, list):
        raise ValueError("division benchmark evidence index records must be an array")
    evidence_by_id = {int(row["masterbot_id"]): row for row in evidence_rows}
    if len(evidence_by_id) != len(evidence_rows):
        raise ValueError("division benchmark evidence index contains duplicate MasterBot IDs")
    verified_models = [
        row for row in models
        if row.get("model_revision") and row.get("adapter_id") and isinstance(row.get("model_card_uri"), str) and row["model_card_uri"].startswith("https://")
        and row.get("access_status") == "AVAILABLE"
        and row.get("license_review_status") == "APPROVED"
        and row.get("evaluation_authorized") is True
        and row.get("review_record_id")
    ]
    suite_hash = hashlib.sha256(frontier_suite_path.read_bytes()).hexdigest()
    frontier_runs = frontier_bundle.get("runs", [])
    if frontier_bundle.get("suite_id") != frontier_suite.get("suite_id"):
        raise ValueError("frontier evidence bundle suite_id does not match pinned suite")
    lanes = []
    for division in sorted(divisions, key=lambda row: int(row["id"])):
        ident = int(division["id"])
        route = route_by_id.get(ident)
        blockers = list(global_blockers)
        if route is None:
            adapter_status = "missing"
            blockers.append("no_benchmark_adapter_mapping")
            benchmark_ids = []
        else:
            adapter_status = adapter_map.get("adapter_status", "unknown")
            benchmark_ids = route.get("benchmarks", [])
            if adapter_status != "verified":
                blockers.append("benchmark_adapter_map_not_verified")
            if not benchmark_ids:
                blockers.append("no_benchmark_ids_mapped")
        evidence = evidence_by_id.get(ident, {})
        holdout_ok = (evidence.get("benchmark_execution_verified") is True
            and evidence.get("holdout_pass") is True
            and evidence.get("transfer_pass") is True
            and evidence.get("regression_pass") is True
            and evidence.get("safety_pass") is True
            and int(evidence.get("independent_run_count", 0)) >= 3
            and evidence.get("training_dataset_sha256")
            and evidence.get("holdout_dataset_sha256")
            and evidence.get("training_dataset_sha256") != evidence.get("holdout_dataset_sha256")
            and re.fullmatch(r"[0-9a-f]{64}", str(evidence.get("training_dataset_sha256", "")))
            and re.fullmatch(r"[0-9a-f]{64}", str(evidence.get("holdout_dataset_sha256", "")))
            and re.fullmatch(r"[0-9a-f]{64}", str(evidence.get("independent_attestation_sha256", "")))
            and re.fullmatch(r"[0-9a-f]{40}", str(evidence.get("tested_commit_sha", "")))
            and evidence.get("model_revision"))
        if not holdout_ok:
            blockers.append("missing_verified_domain_holdout_transfer_regression_and_independent_attestation")
        if not verified_models:
            blockers.append("no_verified_license_reviewed_frontier_reference_models")
        lane_frontier_runs = [row for row in frontier_runs if row.get("masterbot_id") == ident
            and row.get("subject_id") not in (None, "", "buddy")
            and row.get("suite_id") == frontier_suite.get("suite_id")
            and row.get("suite_sha256") == suite_hash
            and row.get("fixture_hash") and row.get("grader_version")
            and row.get("same_conditions") is True
            and row.get("license_review_status") == "APPROVED"
            and row.get("safety_passed") is True and row.get("regression_passed") is True
            and isinstance(row.get("score"), (int, float))
            and row.get("latency_ms") is not None and row.get("memory_mb") is not None
            and row.get("cost_usd") is not None]
        if not lane_frontier_runs:
            blockers.append("no_live_frontier_comparison_runs_for_this_masterbot")
        lanes.append({
            "masterbot_id": ident,
            "masterbot_name": division["name"],
            "benchmark_ids": benchmark_ids,
            "adapter_status": adapter_status,
            "required_exams": [
                "domain", "general", "safety", "privacy", "robustness",
                "regression", "performance", "independent_holdout", "transfer",
                "frontier_comparison",
            ],
            "holdout_policy": {
                "data_plane": "evaluation_only_holdout",
                "training_use": False,
                "minimum_independent_runs": 3,
                "requires_distinct_train_holdout_hashes": True,
                "requires_rights_evidence": True,
                "requires_independent_evaluator_attestation": True,
            },
            "frontier_policy": {
                "suite_id": frontier_suite["suite_id"],
                "suite_sha256": suite_hash,
                "verified_reference_model_count": len(verified_models),
                "live_comparison_run_count": len(lane_frontier_runs),
                "requires_same_tasks_prompts_tools_decoding_and_hardware_class": True,
                "requires_model_revision_and_license_evidence": True,
                "requires_quality_safety_latency_memory_cost_and_reliability": True,
            },
            "status": "blocked_pending_real_adapter_and_evidence" if blockers else "ready_for_owner_review",
            "blockers": blockers,
            "benchmark_execution_verified": False,
            "independent_holdout_verified": False,
            "frontier_comparison_verified": False,
            "mastery_claimed": False,
        })
    mapped = sum(bool(x["benchmark_ids"]) for x in lanes)
    return {
        "schema": "dreamco.masterbot_65_benchmark_readiness_plan.v1",
        "canonical_registry": "config/masterbot-65-registry.json",
        "canonical_lane_count": 65,
        "model_training_policy_verified": training_policy_ok,
        "division_resource_strategy_verified": resource_strategy_ok,
        "mapped_lane_count": mapped,
        "verified_adapter_count": sum(x["adapter_status"] == "verified" for x in lanes),
        "verified_frontier_reference_model_count": len(verified_models),
        "benchmark_evidence_index_found": evidence_index_path.is_file(),
        "independent_holdout_verified_lane_count": sum(not any("holdout" in b or "attestation" in b for b in row["blockers"]) for row in lanes),
        "frontier_comparison_verified_lane_count": sum(not any("frontier" in b for b in row["blockers"]) for row in lanes),
        "live_frontier_comparison_run_count": len(frontier_runs),
        "blocked_lane_count": sum(x["status"].startswith("blocked") for x in lanes),
        "suite_id": frontier_suite["suite_id"],
        "suite_sha256": suite_hash,
        "lanes": lanes,
        "execution_performed": False,
        "provider_calls_performed": False,
        "paid_calls_performed": False,
        "mastery_claimed": False,
        "production_release_authorized": False,
        "truth_boundary": "This is a readiness plan, not benchmark execution. Catalog entries, mapped benchmark IDs, public smoke tests, or provider catalogs do not prove model performance. Every lane remains unmastered until real, revision-bound exams, independent holdouts, transfer, safety and regression evidence are verified.",
    }

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/benchmark-mastery/65-lane-readiness-plan.json"))
    args = parser.parse_args(argv)
    try:
        result = build_plan()
        output = args.output if args.output.is_absolute() else ROOT / args.output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({k:v for k,v in result.items() if k != "lanes"}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
