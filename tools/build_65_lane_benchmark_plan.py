#!/usr/bin/env python3
"""Build an honest 65-MasterBot benchmark, holdout and frontier-comparison readiness plan."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def read_json(root: Path, relative: str) -> dict[str, Any]:
    value = json.loads((root / relative).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"{relative} must contain a JSON object")
    return value


def _sha256(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _sha1(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def _verified_adapter(
    adapter_map: dict[str, Any], route: dict[str, Any] | None
) -> bool:
    if not route or adapter_map.get("adapter_status") != "verified":
        return False
    required = (
        "adapter_id",
        "source",
        "task_generator",
        "sandbox_runner",
        "scorer",
        "evidence_writer",
        "review_record_id",
    )
    if any(
        not isinstance(route.get(key), str) or not route[key].strip()
        for key in required
    ):
        return False
    return (
        _sha1(route.get("tested_commit_sha"))
        and bool(route.get("contract_test_run_id"))
        and bool(route.get("verified_at"))
    )


def _valid_frontier_run(
    row: dict[str, Any],
    masterbot_id: int,
    suite_id: str,
    suite_hash: str,
    verified_model_keys: set[tuple[str, str]],
    score_threshold: float,
) -> bool:
    if row.get("masterbot_id") != masterbot_id:
        return False
    subject = row.get("subject_id")
    revision = row.get("model_revision") or row.get("exact_subject_version")
    if (
        not isinstance(subject, str)
        or (subject, str(revision)) not in verified_model_keys
    ):
        return False
    if (
        row.get("suite_id") != suite_id
        or (row.get("suite_hash") or row.get("suite_sha256")) != suite_hash
    ):
        return False
    if (
        not _sha256(row.get("fixture_hash"))
        or not isinstance(row.get("grader_version"), str)
        or not row["grader_version"].strip()
        or not _sha256(row.get("conditions_sha256"))
        or not _sha256(row.get("evaluation_dataset_sha256"))
        or type(row.get("sample_count")) is not int
        or row["sample_count"] < 1
        or row.get("dataset_rights_status") != "APPROVED"
        or not isinstance(row.get("rights_review_record_id"), str)
        or not row["rights_review_record_id"].strip()
        or row.get("evaluation_authorized") is not True
    ):
        return False
    if (
        row.get("same_conditions") is not True
        or row.get("license_review_status") != "APPROVED"
    ):
        return False
    if row.get("safety_passed") is not True or row.get("regression_passed") is not True:
        return False
    score = row.get("score")
    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(float(score))
        or not score_threshold <= float(score) <= 1
    ):
        return False
    for key, allow_zero in (
        ("latency_ms", False),
        ("memory_mb", False),
        ("cost_usd", True),
    ):
        value = row.get(key)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
        ):
            return False
        if float(value) < 0 or (not allow_zero and float(value) == 0):
            return False
    if not isinstance(row.get("timestamp"), str) or not row["timestamp"].strip():
        return False
    if type(row.get("external_assistance")) is not bool:
        return False
    return isinstance(row.get("run_id"), str) and bool(row["run_id"].strip())


def build_plan(root: Path = ROOT) -> dict[str, Any]:
    training_policy = read_json(root, "config/division-model-training-policy.json")
    training_section = training_policy.get("training") or {}
    student_section = training_policy.get("student_size") or {}
    adapter_section = training_section.get("adapter_methods") or {}
    tokenizer_section = training_policy.get("tokenizer") or {}
    architecture_decision = read_json(root, "config/model-architecture-decision.json")
    resolution = architecture_decision.get("resolution") or {}
    architecture = resolution.get("architecture") or {}
    family_targets = student_section.get("parameter_targets_by_family") or {}
    qualifying_targets = (
        training_section.get("qualifying_parameter_counts_by_family") or {}
    )
    training_policy_ok = (
        architecture_decision.get("status")
        == "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE"
        and architecture_decision.get("training_execution_allowed") is False
        and resolution.get("decision_id") == "APR-021"
        and resolution.get("status") == "OWNER_APPROVED"
        and resolution.get("derived_parameter_count") == 54342144
        and resolution.get("training_authorized") is False
        and architecture.get("vocab_size") == 32000
        and architecture.get("hidden_size") == 512
        and architecture.get("layers") == 12
        and architecture.get("attention_heads") == 8
        and architecture.get("intermediate_size") == 1376
        and family_targets.get("masterbot") == 54342144
        and family_targets.get("domain_model") == 45038208
        and qualifying_targets.get("masterbot") == 54342144
        and qualifying_targets.get("domain_model") == 45038208
        and student_section.get("scope") == "55_domain_models_only"
        and training_section.get("qualifying_parameter_count_scope")
        == "domain_models_only"
        and tokenizer_section.get("scope") == "55_domain_models_only"
        and tokenizer_section.get("vocab_size") == 512
        and training_section.get("qualifying_training_scope")
        == "all_model_parameters_full_weight"
        and adapter_section.get("qualifies_as_independent_45m_model") is False
        and tokenizer_section.get("default_mode")
        == "division_owned_native_byte_fallback"
        and tokenizer_section.get("fit_split") == "train"
        and tokenizer_section.get("shared_across_divisions") is False
        and "full-weight" in str(training_section.get("strategy", "")).lower()
    )
    resource_map = read_json(
        root, "config/generated/division-resource-readiness-map.json"
    )
    resource_strategy = str(
        (resource_map.get("resource_contract") or {}).get("model_strategy", "")
    )
    resource_strategy_ok = (
        "65 canonical MasterBots" in resource_strategy
        and "54,342,144-parameter full-weight model under APR-021" in resource_strategy
        and "55 Domain Models remain a separate 45,038,208-parameter target family"
        in resource_strategy
        and "No shared trainable weights" in resource_strategy
        and "adapter-only substitutes count toward the 65 MasterBots"
        in resource_strategy
        and "APR-021 32,000-token tokenizer" in resource_strategy
        and "separately scoped 512-token tokenizer" in resource_strategy
    )
    global_blockers = []
    if not training_policy_ok:
        global_blockers.append("model_training_policy_not_65_apr021_full_weight")
    if not resource_strategy_ok:
        global_blockers.append("division_resource_strategy_not_65_apr021_full_weight")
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
    if len(route_by_id) != len(routes) or any(
        i not in range(1, 66) for i in route_by_id
    ):
        raise ValueError(
            "benchmark adapter map contains duplicate or noncanonical division IDs"
        )
    models = model_inventory.get("models", [])
    if not isinstance(models, list):
        raise TypeError("verified model inventory models must be an array")
    evidence_index_path = (
        root / "config/generated/division-benchmark-evidence-index.json"
    )
    evidence_index = (
        json.loads(evidence_index_path.read_text(encoding="utf-8"))
        if evidence_index_path.is_file()
        else {"records": []}
    )
    evidence_rows = evidence_index.get("records", [])
    if not isinstance(evidence_rows, list):
        raise TypeError("division benchmark evidence index records must be an array")
    evidence_by_id = {int(row["masterbot_id"]): row for row in evidence_rows}
    if len(evidence_by_id) != len(evidence_rows):
        raise ValueError(
            "division benchmark evidence index contains duplicate MasterBot IDs"
        )
    suite_id = frontier_suite.get("suite_id")
    minimum_repetitions = frontier_suite.get("minimum_repetitions")
    score_threshold = frontier_suite.get("score_threshold")
    if (
        isinstance(score_threshold, bool)
        or not isinstance(score_threshold, (int, float))
        or not math.isfinite(float(score_threshold))
        or not 0 <= float(score_threshold) <= 1
    ):
        raise ValueError(
            "frontier suite score_threshold must be a finite value between zero and one"
        )
    if not isinstance(suite_id, str) or not suite_id.strip():
        raise ValueError("frontier suite must declare a non-empty suite_id")
    if (
        isinstance(minimum_repetitions, bool)
        or not isinstance(minimum_repetitions, int)
        or minimum_repetitions < 1
    ):
        raise ValueError(
            "frontier suite minimum_repetitions must be a positive integer"
        )
    verified_models = [
        row
        for row in models
        if isinstance(row, dict)
        and isinstance(row.get("benchmark_suites"), list)
        and isinstance(row.get("model_id"), str)
        and row.get("model_id")
        and _sha1(row.get("model_revision"))
        and row.get("adapter_id")
        and isinstance(row.get("model_card_uri"), str)
        and row["model_card_uri"].startswith("https://")
        and row.get("access_status") == "AVAILABLE"
        and row.get("license_review_status") == "APPROVED"
        and row.get("evaluation_authorized") is True
        and row.get("review_record_id")
        and suite_id in (row.get("benchmark_suites") or [])
    ]
    verified_model_keys = {
        (str(row["model_id"]), str(row["model_revision"])) for row in verified_models
    }
    suite_hash = hashlib.sha256(frontier_suite_path.read_bytes()).hexdigest()
    frontier_runs = frontier_bundle.get("runs", [])
    if not isinstance(frontier_runs, list):
        raise TypeError("frontier evidence bundle runs must be an array")
    if frontier_bundle.get("suite_id") != suite_id:
        raise ValueError(
            "frontier evidence bundle suite_id does not match pinned suite"
        )
    if frontier_bundle.get("suite_hash") != suite_hash:
        raise ValueError(
            "frontier evidence bundle suite_hash does not match pinned suite bytes"
        )
    lanes = []
    for division in sorted(divisions, key=lambda row: int(row["id"])):
        ident = int(division["id"])
        route = route_by_id.get(ident)
        blockers = list(global_blockers)
        benchmark_ids = route.get("benchmarks", []) if route else []
        adapter_ok = _verified_adapter(adapter_map, route)
        adapter_status = (
            "verified"
            if adapter_ok
            else ("missing" if route is None else "planned_or_incomplete")
        )
        if route is None:
            blockers.append("no_benchmark_adapter_mapping")
        elif not adapter_ok:
            blockers.append("benchmark_adapter_contract_not_verified")
        if (
            not isinstance(benchmark_ids, list)
            or not benchmark_ids
            or any(
                isinstance(x, bool) or not isinstance(x, int) or x <= 0
                for x in benchmark_ids
            )
        ):
            blockers.append("no_valid_benchmark_ids_mapped")
            benchmark_ids = []
        evidence = evidence_by_id.get(ident, {})
        independent_run_ids = evidence.get("independent_run_ids", [])
        holdout_ok = (
            evidence.get("benchmark_execution_verified") is True
            and evidence.get("holdout_pass") is True
            and evidence.get("transfer_pass") is True
            and evidence.get("regression_pass") is True
            and evidence.get("safety_pass") is True
            and isinstance(evidence.get("independent_run_count"), int)
            and not isinstance(evidence.get("independent_run_count"), bool)
            and evidence.get("independent_run_count", 0) >= 3
            and isinstance(independent_run_ids, list)
            and all(isinstance(x, str) and x.strip() for x in independent_run_ids)
            and len(set(independent_run_ids)) >= 3
            and len(set(independent_run_ids)) == evidence.get("independent_run_count")
            and evidence.get("dataset_rights_status") == "APPROVED"
            and bool(evidence.get("rights_review_record_id"))
            and evidence.get("evaluation_authorized") is True
            and bool(evidence.get("model_id"))
            and _sha1(evidence.get("model_revision"))
            and (str(evidence.get("model_id")), str(evidence.get("model_revision")))
            in verified_model_keys
            and _sha256(evidence.get("training_dataset_sha256"))
            and _sha256(evidence.get("holdout_dataset_sha256"))
            and _sha256(evidence.get("validation_dataset_sha256"))
            and len(
                {
                    evidence.get("training_dataset_sha256"),
                    evidence.get("validation_dataset_sha256"),
                    evidence.get("holdout_dataset_sha256"),
                }
            )
            == 3
            and evidence.get("evaluation_split") == "test"
            and evidence.get("test_used_for_tuning") is False
            and type(evidence.get("cross_split_duplicate_count")) is int
            and evidence["cross_split_duplicate_count"] == 0
            and _sha256(evidence.get("split_manifest_sha256"))
            and all(
                type(evidence.get(key)) is int and evidence[key] > 0
                for key in (
                    "training_sample_count",
                    "validation_sample_count",
                    "holdout_sample_count",
                )
            )
            and _sha256(evidence.get("independent_attestation_sha256"))
            and _sha1(evidence.get("tested_commit_sha"))
            and bool(evidence.get("independent_evaluator_id"))
        )
        if not holdout_ok:
            blockers.append(
                "missing_verified_domain_holdout_transfer_regression_and_independent_attestation"
            )
        if not verified_models:
            blockers.append("no_verified_license_reviewed_frontier_reference_models")
        lane_frontier_runs = [
            row
            for row in frontier_runs
            if isinstance(row, dict)
            and _valid_frontier_run(
                row,
                ident,
                suite_id,
                suite_hash,
                verified_model_keys,
                float(score_threshold),
            )
        ]
        distinct_frontier_runs = {str(row["run_id"]) for row in lane_frontier_runs}
        # Repetitions must remain within one comparable subject/fixture/condition cohort.
        cohorts: dict[tuple[Any, ...], set[str]] = {}
        for row in lane_frontier_runs:
            key = (
                row["subject_id"],
                row.get("model_revision") or row.get("exact_subject_version"),
                row["fixture_hash"],
                row["grader_version"],
                row["conditions_sha256"],
                row["evaluation_dataset_sha256"],
                row["sample_count"],
                row["external_assistance"],
            )
            cohorts.setdefault(key, set()).add(row["run_id"])
        max_comparable_runs = max(map(len, cohorts.values()), default=0)
        if sum(map(len, cohorts.values())) != len(distinct_frontier_runs):
            max_comparable_runs = 0
        if max_comparable_runs < minimum_repetitions:
            blockers.append(
                "insufficient_independent_frontier_repetitions_for_this_masterbot"
            )
        lanes.append(
            {
                "masterbot_id": ident,
                "masterbot_name": division["name"],
                "benchmark_ids": benchmark_ids,
                "adapter_status": adapter_status,
                "required_exams": [
                    "domain",
                    "general",
                    "safety",
                    "privacy",
                    "robustness",
                    "regression",
                    "performance",
                    "independent_holdout",
                    "transfer",
                    "frontier_comparison",
                ],
                "holdout_policy": {
                    "data_plane": "evaluation_only_holdout",
                    "training_use": False,
                    "minimum_independent_runs": 3,
                    "requires_distinct_train_holdout_hashes": True,
                    "requires_distinct_train_validation_holdout_hashes": True,
                    "requires_duplicate_free_split_manifest_and_nonzero_sample_counts": True,
                    "requires_rights_evidence": True,
                    "requires_independent_evaluator_attestation": True,
                },
                "frontier_policy": {
                    "suite_id": frontier_suite["suite_id"],
                    "suite_sha256": suite_hash,
                    "verified_reference_model_count": len(verified_models),
                    "live_comparison_run_count": len(distinct_frontier_runs),
                    "max_comparable_repetitions": max_comparable_runs,
                    "requires_same_tasks_prompts_tools_decoding_and_hardware_class": True,
                    "requires_model_revision_and_license_evidence": True,
                    "requires_quality_safety_latency_memory_cost_and_reliability": True,
                },
                "status": "blocked_pending_real_adapter_and_evidence"
                if blockers
                else "ready_for_owner_review",
                "blockers": blockers,
                "benchmark_execution_verified": False,
                "independent_holdout_verified": False,
                "frontier_comparison_verified": False,
                "mastery_claimed": False,
            }
        )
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
        "holdout_evidence_complete_lane_count": sum(
            not any(
                "holdout" in b or "rights" in b or "attestation" in b
                for b in row["blockers"]
            )
            for row in lanes
        ),
        "independent_holdout_verified_lane_count": 0,
        "frontier_evidence_complete_lane_count": sum(
            not any("frontier" in b for b in row["blockers"]) for row in lanes
        ),
        "frontier_comparison_verified_lane_count": 0,
        "frontier_bundle_record_count": len(frontier_runs),
        "verified_frontier_comparison_run_count": 0,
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
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/benchmark-mastery/65-lane-readiness-plan.json"),
    )
    args = parser.parse_args(argv)
    try:
        result = build_plan()
        output = args.output if args.output.is_absolute() else ROOT / args.output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in result.items() if k != "lanes"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
