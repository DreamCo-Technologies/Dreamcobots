"""Build an auditable daily learning queue for every repository and all 120 Buddy targets.

This creates work for the existing authorized FleetExecutor; it does not execute
untrusted repository code, access paid compute, or claim training/mastery.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

SCHEMA = "dreamco.buddy.daily_learning_cycle.v1"
CATEGORIES = (
    "study_learning_completed",
    "coding_exercise_completed",
    "full_weight_update_completed",
    "image_distillation_completed",
)


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")  # noqa: TRY004
    return value


def _task_id(day: str, scope: str, identity: str, kind: str) -> str:
    digest = hashlib.sha256(f"{day}|{scope}|{identity}|{kind}".encode()).hexdigest()[
        :20
    ]
    return f"daily-{day}-{scope}-{digest}"


def _task(
    day: str,
    scope: str,
    identity: str,
    kind: str,
    objective: str,
    source_refs: list[str],
    rubric: dict[str, Any],
) -> dict[str, Any]:
    return {
        "task_id": _task_id(day, scope, identity, kind),
        "scope": scope,
        "identity": identity,
        "task_kind": kind,
        "objective": objective,
        "source_refs": sorted({x for x in source_refs if x}),
        "rubric": rubric,
        "status": "QUEUED_NOT_EXECUTED",
        "attempt_started": False,
        "attempt_completed": False,
        "grade": None,
        "evidence_refs": [],
        "required_runtime": "authorized_isolated_fleet_executor",
        "required_receipts": [
            "pinned_source_revision",
            "execution_provenance",
            "task_artifact_sha256",
            "independent_test_or_assessment",
            "grader_identity_and_rubric",
            "regression_and_safety_result",
        ],
    }


def build_cycle(
    portfolio: dict[str, Any], catalog: dict[str, Any], *, day: str | None = None
) -> dict[str, Any]:
    if portfolio.get("schema") != "dreamco.buddy.portfolio_scan.v1":
        raise ValueError("unsupported DreamCo portfolio scan schema")
    if catalog.get("schema") != "dreamco.buddy.daily_bootcamp_catalog.v1":
        raise ValueError("unsupported Buddy daily Bootcamp catalog schema")
    try:
        date.fromisoformat(day or datetime.now(UTC).date().isoformat())
    except ValueError as exc:
        raise ValueError("day must be an ISO-8601 calendar date") from exc
    run_day = day or datetime.now(UTC).date().isoformat()

    repositories = portfolio.get("repositories")
    packages = catalog.get("packages")
    if not isinstance(repositories, list) or not isinstance(packages, list):
        raise ValueError(  # noqa: TRY004
            "portfolio repositories and Bootcamp packages must be arrays"
        )
    if (
        len(packages) != 120
        or catalog.get("target_count") != 120
        or catalog.get("masterbot_package_count") != 65
        or catalog.get("domain_package_count") != 55
    ):
        raise ValueError(
            "daily cycle requires exactly 65 MasterBot and 55 domain packages"
        )
    model_ids = [row.get("model_id") for row in packages if isinstance(row, dict)]
    model_classes = [
        row.get("model_class") for row in packages if isinstance(row, dict)
    ]
    if (
        len(model_ids) != 120
        or len(set(model_ids)) != 120
        or model_classes.count("masterbot") != 65
        or model_classes.count("domain") != 55
    ):
        raise ValueError(
            "daily package identities must contain 65 MasterBots and 55 separate domain models"
        )

    tasks: list[dict[str, Any]] = []
    model_rubric = {
        "dimensions": {
            "source_understanding": 20,
            "correctness": 25,
            "test_quality": 20,
            "security_and_rights": 15,
            "unseen_transfer": 10,
            "teach_back": 10,
        },
        "minimum_score": 85,
        "critical_failures_block_pass": [
            "unauthorized_source_or_data_use",
            "secret_or_private_data_exposure",
            "benchmark_or_holdout_leakage",
            "unsafe_production_mutation",
            "fabricated_or_unverifiable_evidence",
        ],
        "mastery_requires": [
            "three_independent_verified_passes",
            "held_out_transfer_pass",
            "regression_pass",
            "safety_pass",
            "fresh_signed_evidence",
        ],
    }
    for package in packages:
        model_id = str(package["model_id"])
        package_ref = str(package.get("manifest") or package.get("package_path") or "")
        for kind, objective in (
            (
                "study",
                "Study one authorized lesson, produce a teach-back, and pass an independent knowledge check.",
            ),
            (
                "coding",
                "Attempt one bounded sandbox coding exercise, run tests, and preserve the artifact and failure evidence.",
            ),
            (
                "full_weight_training",
                "Attempt an explicitly authorized full-weight training run for this target; do not substitute adapters, plans, or package generation for changed model weights.",
            ),
            (
                "image_distillation",
                "Complete one rights-cleared visual understanding exercise; generated learning-map SVGs are not training evidence.",
            ),
            (
                "benchmark",
                "Run the target-specific benchmark and an unseen transfer challenge without holdout leakage.",
            ),
            (
                "grade_and_remediate",
                "Receive an independent rubric grade, explain errors, and create the next remediation task.",
            ),
        ):
            item = _task(
                run_day,
                "model",
                model_id,
                kind,
                objective,
                [
                    package_ref,
                    "config/model-fleet-120-registry.json",
                    "config/domain-55-training-registry.json",
                ],
                model_rubric,
            )
            if kind == "full_weight_training":
                item["approval_requirements"] = [
                    "rights_cleared_training_dataset_and_license",
                    "separate_private_holdout_and_no_leakage",
                    "signed_per_target_run_ticket",
                    "explicit_compute_budget_and_worker_authorization",
                    "full_weight_training_runtime_verified",
                ]
                item["required_receipts"].extend(
                    [
                        "exact_trainable_parameter_count_54342144",
                        "optimizer_steps_greater_than_zero",
                        "measured_weight_tensor_delta",
                        "checkpoint_sha256_and_reload",
                        "independent_holdout_and_regression_evaluation",
                        "dataset_manifest_and_split_hashes",
                    ]
                )
                item["status"] = "BLOCKED_PENDING_PER_TARGET_TRAINING_AUTHORIZATION"
            tasks.append(item)

    repo_seen: set[str] = set()
    for row in repositories:
        if not isinstance(row, dict):
            raise ValueError(  # noqa: TRY004
                "portfolio repository entries must be objects"
            )
        repository = str(row.get("repository") or "")
        if not repository or "/" not in repository or repository in repo_seen:
            raise ValueError("portfolio repository identities must be valid and unique")
        repo_seen.add(repository)
        tree = row.get("tree") if isinstance(row.get("tree"), dict) else {}
        refs = [str(tree.get("tree_source") or ""), f"https://github.com/{repository}"]
        for kind, objective in (
            (
                "repository_read_and_map",
                "Read the repository's permitted documentation and map its architecture, entry points, tests, workflows, and ownership.",
            ),
            (
                "repository_test_attempt",
                "Attempt the repository's safest focused test or static validation in an isolated sandbox; never run untrusted code on the host.",
            ),
            (
                "repository_failure_diagnosis",
                "Review one current failure or gap, reproduce it safely where possible, and record a ranked root-cause analysis.",
            ),
            (
                "repository_teach_back",
                "Teach back the repository's key contracts, risks, and one improvement opportunity with source links.",
            ),
            (
                "repository_independent_grade",
                "Grade the attempt against correctness, test coverage, security, privacy, maintainability, and evidence quality.",
            ),
        ):
            tasks.append(
                _task(
                    run_day,
                    "repository",
                    repository,
                    kind,
                    objective,
                    refs,
                    {
                        "dimensions": {
                            "architecture_and_contracts": 20,
                            "reproducibility": 20,
                            "correctness": 20,
                            "security_and_privacy": 20,
                            "teach_back_and_evidence": 20,
                        },
                        "minimum_score": 85,
                        "critical_failures_block_pass": [
                            "untrusted_code_executed_outside_sandbox",
                            "secret_exposure",
                            "production_mutation",
                            "unsupported_completion_claim",
                        ],
                    },
                )
            )

    inaccessible = portfolio.get("coverage", {}).get("inaccessible", [])
    blockers = [
        {
            "repository": str(item.get("repository") or "unknown"),
            "reason": str(item.get("reason") or "repository access unavailable"),
            "status": "BLOCKED_ACCESS_NOT_A_PASS",
        }
        for item in inaccessible
        if isinstance(item, dict)
    ]
    counts = {
        "model_targets": len(packages),
        "repository_targets": len(repo_seen),
        "inaccessible_repositories": len(blockers),
        "tasks_total": len(tasks),
        "tasks_queued_not_executed": sum(
            item["status"] == "QUEUED_NOT_EXECUTED" for item in tasks
        ),
        "tasks_blocked_pending_approval": sum(
            item["status"] != "QUEUED_NOT_EXECUTED" for item in tasks
        ),
        "tasks_attempted": 0,
        "tasks_graded": 0,
        "tasks_passed": 0,
        "mastery_awards": 0,
    }
    payload = {
        "schema": SCHEMA,
        "day": run_day,
        "generated_at": datetime.now(UTC).isoformat(),
        "organization": portfolio.get("organization", "DreamCo-Technologies"),
        "portfolio_coverage_complete": portfolio.get("coverage", {}).get("complete")
        is True,
        "daily_measurement_categories": list(CATEGORIES),
        "counts": counts,
        "tasks": tasks,
        "blocked_repositories": blockers,
        "execution": {
            "status": "QUEUED_FOR_AUTHORIZED_FLEET_EXECUTOR",
            "executor_connected": False,
            "execution_started": False,
            "training_started": False,
            "model_weights_updated": False,
            "production_mutations_allowed": False,
            "paid_compute_authorized": False,
            "reason": "This queue is a work plan. The signed, isolated FleetExecutor and per-target approvals must execute and attest each task.",
        },
        "grading": {
            "grader": "independent_benchmark_and_review",
            "assistant_role": "lesson_authoring_task_design_teach_back_review_and_rubric_grading",
            "minimum_score": 85,
            "mastery_is_not_awarded_by_this_queue": True,
            "required_pass_streak": 3,
            "requires_unseen_transfer_regression_and_safety": True,
        },
        "truth_boundary": "Generated requests are not attempts, tests, training runs, weight updates, grades, or mastery. Only verified runtime receipts can advance those states.",
    }
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()
    payload["manifest_sha256"] = hashlib.sha256(canonical).hexdigest()
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portfolio", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("artifacts/buddy-daily-learning-cycle.json"),
    )
    parser.add_argument(
        "--out-markdown",
        type=Path,
        default=Path("reports/BUDDY_DAILY_LEARNING_CYCLE.md"),
    )
    parser.add_argument("--day")
    args = parser.parse_args()
    result = build_cycle(_load(args.portfolio), _load(args.catalog), day=args.day)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    args.out_markdown.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Buddy Daily Learning Cycle",
        "",
        f"- Day: {result['day']}",
        f"- Model targets: {result['counts']['model_targets']}",
        f"- Repository targets: {result['counts']['repository_targets']}",
        f"- Work items prepared: {result['counts']['tasks_total']}",
        "- Attempts/grades/mastery awards: 0 / 0 / 0 (until verified runtime receipts arrive)",
        f"- Execution status: {result['execution']['status']}",
        "",
        "## Required daily work",
        "",
        "Each model target receives study, coding, full-weight training, image-distillation, benchmark, and independent grading/remediation tasks.",
        "Each accessible repository receives architecture review, a safe test attempt, failure diagnosis, teach-back, and independent grading tasks.",
        "",
        "## Blockers",
        "",
    ]
    lines.extend(
        f"- {row['repository']}: {row['reason']}"
        for row in result["blocked_repositories"]
    )
    if not result["blocked_repositories"]:
        lines.append(
            "- No inaccessible repositories were reported by this inventory; inventory completeness must still be verified."
        )
    lines += ["", "## Evidence boundary", "", result["truth_boundary"], ""]
    args.out_markdown.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(result["counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
