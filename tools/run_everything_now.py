#!/usr/bin/env python3
"""Run the complete DreamCo verification and evidence-generation pipeline."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/run-everything-now.json").read_text(encoding="utf-8"))
OUT = ROOT / "config/generated/run-everything-now-latest.json"
REPORT = ROOT / "reports/RUN_EVERYTHING_NOW.md"


def py_step(name: str, *arguments: str) -> tuple[str, list[str]]:
    return name, [sys.executable, *arguments]


def node_step(name: str, *arguments: str) -> tuple[str, list[str]]:
    return name, ["node", *arguments]


def npm_step(name: str, *arguments: str) -> tuple[str, list[str]]:
    return name, ["npm", "run", *arguments]


MAX_STEPS = [
    py_step(
        "control_plane_repository_and_actions_audit",
        "tools/audit_dreamco_control_plane.py",
        "--output",
        "artifacts/run-all/control-plane-audit.json",
    ),
    py_step(
        "dual_teacher_consent_and_receipt_tests",
        "-m",
        "pytest",
        "tests/test_dual_teacher_studio.py",
        "-q",
    ),
    py_step(
        "adaptive_learning_evidence_tests",
        "-m",
        "pytest",
        "tests/test_adaptive_learning.py",
        "-q",
    ),
    py_step(
        "control_plane_audit_regression_tests",
        "-m",
        "pytest",
        "tests/test_dreamco_control_plane_audit.py",
        "-q",
    ),
    py_step(
        "actions_workflow_inventory",
        "tools/workflow_inventory.py",
        "--report",
        "artifacts/workflow-inventory.json",
    ),
    py_step("actions_static_audit", "tools/audit_actions_health.py"),
    py_step("actions_live_audit", "tools/audit_actions_live.py"),
    py_step("bootcamp_coverage_audit", "tools/audit_buddy_bootcamp_coverage.py"),
    py_step(
        "bootcamp_contract_tests",
        "-m",
        "pytest",
        "tests/test_bootcamp_*.py",
        "tests/test_ai_college_course_router.py",
        "tests/test_ai_college_graduation_evidence.py",
        "tests/test_audit_65_divisions_readiness.py",
        "tests/test_65_division_recipe_contract_workflow.py",
        "tests/test_65_division_topic_matrix.py",
        "tests/test_65_lane_benchmark_plan.py",
        "buddy/bootcamp/*_test.py",
        "buddy/learning/*_test.py",
        "-q",
    ),
    py_step("masterbot_division_readiness", "scripts/audit_65_divisions_readiness.py"),
    py_step(
        "division_mastery_orchestrator_plan",
        "tools/dreamco_division_mastery_orchestrator.py",
    ),
    py_step(
        "division_markdown_capability_compile",
        "tools/dreamco_division_mastery_orchestrator.py",
        "--compile-markdown",
    ),
    py_step(
        "division_contract_benchmark_plan",
        "tools/dreamco_division_mastery_orchestrator.py",
        "--benchmark-plan",
    ),
    py_step(
        "training_recipe_120_generation",
        "tools/generate_120_target_training_recipes.py",
        "--write",
    ),
    py_step(
        "training_recipe_120_contract_tests",
        "-m",
        "unittest",
        "tests.test_120_target_training_recipes",
    ),
    py_step(
        "model_fleet_120_checkpoint_audit",
        "tools/verify_model_fleet_120_checkpoints.py",
        "--output",
        "config/generated/model-fleet-120-checkpoint-audit.json",
    ),
    py_step(
        "buddy_learning_evidence_evaluation",
        "tools/evaluate_buddy_learning.py",
        "--output",
        "config/generated/buddy-learning-evaluation.json",
    ),
    py_step(
        "buddy_learning_evaluator_tests",
        "-m",
        "pytest",
        "tests/test_evaluate_buddy_learning.py",
        "-q",
    ),
    node_step(
        "division_capability_contract_benchmarks",
        "--import",
        "tsx",
        "tools/run_daily_division_benchmarks.ts",
        "--concurrency=16",
    ),
    py_step("legacy_recovery", "tools/recover_legacy_bots.py"),
    py_step(
        "legacy_capability_merge_proposals",
        "tools/build_legacy_capability_merge_proposals.py",
    ),
    py_step("legacy_promotion_backlog", "tools/build_legacy_promotion_backlog.py"),
    py_step("unified_bot_system", "tools/build_unified_bot_system.py"),
    py_step("runtime_sync_plan", "tools/build_runtime_sync_plan.py"),
    py_step("bot_accounting", "tools/audit_all_bots_categories_and_agents.py"),
    py_step(
        "universal_capability_benchmark",
        "tools/build_universal_capability_benchmark.py",
    ),
    py_step(
        "universal_app_computer_use_benchmarks",
        "tools/build_universal_app_computer_use_benchmarks.py",
    ),
    py_step(
        "buddy_211_government_service_benchmarks",
        "tools/build_buddy_211_government_service_benchmarks.py",
    ),
    py_step(
        "public_sector_ai_work_roles",
        "tools/build_public_sector_ai_work_roles.py",
    ),
    py_step(
        "business_lifecycle_benchmarks",
        "tools/build_business_lifecycle_benchmarks.py",
    ),
    py_step(
        "creative_mastery_benchmarks",
        "tools/build_creative_mastery_benchmarks.py",
    ),
    py_step(
        "government_public_sector_benchmarks",
        "tools/build_government_public_sector_benchmarks.py",
    ),
    py_step(
        "global_government_benchmarks",
        "tools/build_global_government_benchmarks.py",
    ),
    py_step(
        "government_department_improvement",
        "tools/build_government_department_improvement_backlog.py",
    ),
    py_step(
        "public_fiscal_refresh",
        "tools/refresh_public_fiscal_data.py",
        "--allow-offline",
    ),
    py_step(
        "government_needs_spending_watch",
        "tools/build_government_needs_spending_watch.py",
    ),
    py_step(
        "government_signal_gap_backlog",
        "tools/build_government_signal_gap_backlog.py",
    ),
    py_step("public_money_transparency", "tools/build_public_money_transparency.py"),
    py_step(
        "continuous_value_discovery",
        "tools/build_continuous_value_discovery_backlog.py",
    ),
    py_step("work_platform_benchmarks", "tools/build_work_platform_benchmarks.py"),
    py_step(
        "manufacturing_productivity_benchmarks",
        "tools/build_manufacturing_productivity_benchmarks.py",
    ),
    py_step(
        "parallel_benchmark_gap_registry",
        "tools/build_parallel_benchmark_gap_registry.py",
    ),
    py_step("universal_task_sandbox", "tools/build_universal_human_ai_task_sandbox.py"),
    py_step("full_potential_sandbox", "tools/build_full_potential_sandbox_catalog.py"),
    py_step("bot_sandbox_curriculum", "tools/build_bot_sandbox_curriculum.py"),
    py_step(
        "business_owner_curriculum",
        "tools/build_bot_business_owner_curriculum.py",
    ),
    py_step("github_parity", "tools/build_github_platform_benchmark.py"),
    py_step("engineering_gap_plan", "tools/build_engineering_gap_closure_plan.py"),
    py_step("notes_to_code", "tools/build_notes_to_code_backlog.py"),
    py_step("resource_matrix", "tools/build_resource_sandbox_matrix.py"),
    py_step("connection_truth", "tools/audit_runtime_connections.py"),
    py_step("repository_connections", "tools/audit_repository_connections.py"),
    py_step("ontology_snapshot", "tools/build_ontology_snapshot.py"),
    py_step("trusted_code", "tools/audit_trusted_code_delivery.py"),
    py_step("maximum_sandbox", "tools/build_maximum_sandbox_matrix.py"),
    node_step(
        "production_verification",
        "--import",
        "tsx",
        "tools/run_universal_verification.ts",
        "--production",
    ),
    npm_step("fleet_e2e", "buddy:fleet:e2e"),
    py_step("maximum_sandbox_runtime", "tools/audit_maximum_sandbox_runtime.py"),
    py_step("speed_accuracy", "tools/run_system_speed_accuracy_benchmarks.py"),
    py_step("production_smoke", "tools/smoke_production_runtime.py"),
    py_step("full_certification", "tools/build_full_system_certification.py"),
    py_step("live_user_readiness", "tools/build_live_user_testing_readiness.py"),
    py_step("system_progress", "tools/build_system_progress_status.py"),
]

STEP_DEPENDENCIES = {
    "full_certification": (
        "production_verification",
        "speed_accuracy",
        "production_smoke",
        "trusted_code",
        "maximum_sandbox",
        "maximum_sandbox_runtime",
        "fleet_e2e",
        "bootcamp_coverage_audit",
        "bootcamp_contract_tests",
        "masterbot_division_readiness",
        "model_fleet_120_checkpoint_audit",
        "buddy_learning_evidence_evaluation",
        "division_capability_contract_benchmarks",
        "division_mastery_orchestrator_plan",
        "division_markdown_capability_compile",
        "division_contract_benchmark_plan",
        "training_recipe_120_contract_tests",
    ),
    "live_user_readiness": ("full_certification",),
    "system_progress": ("full_certification", "live_user_readiness"),
    "training_recipe_120_contract_tests": ("training_recipe_120_generation",),
    "division_markdown_capability_compile": ("division_mastery_orchestrator_plan",),
    "division_contract_benchmark_plan": ("division_mastery_orchestrator_plan",),
}


def validate_plan(steps: list[tuple[str, list[str]]]) -> list[tuple[str, list[str]]]:
    """Reject plans that execute a certification consumer before its evidence producers."""
    positions = {name: index for index, (name, _command) in enumerate(steps)}
    for name, dependencies in STEP_DEPENDENCIES.items():
        if name not in positions:
            continue
        for dependency in dependencies:
            if dependency not in positions:
                raise ValueError(
                    f"run plan includes {name} without required step {dependency}"
                )
            if positions[dependency] >= positions[name]:
                raise ValueError(
                    f"run plan schedules {name} before required step {dependency}"
                )
    return steps


def select_steps(mode: str) -> list[tuple[str, list[str]]]:
    """Quick is diagnostic; standard and maximum execute the complete readiness pipeline."""
    if mode == "quick":
        return validate_plan(MAX_STEPS[:23])
    if mode in {"standard", "maximum"}:
        return validate_plan(MAX_STEPS)
    raise ValueError(f"unsupported run mode: {mode}")


def run(name: str, command: list[str], timeout_seconds: int = 1800) -> dict:
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        exit_code = proc.returncode
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        stdout = (
            exc.stdout.decode(errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        stderr = (
            exc.stderr.decode(errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
        exit_code = 124
        timed_out = True
        stderr += f"\nTimed out after {timeout_seconds} seconds."
    except OSError as exc:
        exit_code = 127
        stdout = ""
        stderr = f"{type(exc).__name__}: {exc}"
        timed_out = False
    return {
        "name": name,
        "command": command,
        "exit_code": exit_code,
        "status": (
            "timed_out" if timed_out else ("passed" if exit_code == 0 else "failed")
        ),
        "timed_out": timed_out,
        "timeout_seconds": timeout_seconds,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": round(time.perf_counter() - started, 3),
        "stdout_tail": stdout[-4000:],
        "stderr_tail": stderr[-4000:],
    }


def write_snapshot(
    mode: str,
    step_count: int,
    results: list[dict],
    in_progress: bool,
) -> dict:
    failures = [result for result in results if result["exit_code"] != 0]
    run_id = os.environ.get("GITHUB_RUN_ID")
    repository = os.environ.get("GITHUB_REPOSITORY", "local")
    server_url = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    payload = {
        "schema": "dreamco.run_everything_now_result.v17",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": repository,
        "commit_sha": os.environ.get("GITHUB_SHA", "UNVERIFIED_LOCAL_COMMIT"),
        "workflow_run_id": run_id,
        "workflow_run_url": (
            f"{server_url}/{repository}/actions/runs/{run_id}" if run_id else None
        ),
        "mode": mode,
        "step_count": step_count,
        "total_planned_steps": step_count,
        "completed_steps": len(results),
        "pending_steps": max(step_count - len(results), 0),
        "in_progress": in_progress,
        "passed": sum(result["exit_code"] == 0 for result in results),
        "failed": len(failures),
        "results": results,
        "first_failure": failures[0] if failures else None,
        "truth_boundary": CFG["truth_rule"],
        "result_status": (
            "failed" if failures else ("running" if in_progress else "passed")
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Run Everything Now",
        "",
        f"- Mode: **{mode}**",
        f"- Completed: **{len(results)}/{step_count}**",
        f"- Passed: **{payload['passed']}/{len(results)}**",
        f"- Failed: **{len(failures)}**",
        f"- In progress: **{in_progress}**",
        "",
        "| Step | Seconds | Result |",
        "| --- | ---: | --- |",
    ]
    for result in results:
        status = "PASS" if result["exit_code"] == 0 else "FAIL"
        lines.append(f"| {result['name']} | {result['duration_seconds']} | {status} |")
    if failures:
        failure = failures[0]
        detail = (failure["stderr_tail"] or failure["stdout_tail"])[-3000:]
        lines.extend(
            [
                "",
                "## First root-cause candidate",
                "",
                f"`{failure['name']}`",
                "",
                "```text",
                detail,
                "```",
            ]
        )
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode", choices=["quick", "standard", "maximum"], default="maximum"
    )
    args = parser.parse_args()
    steps = select_steps(args.mode)
    results = []
    write_snapshot(args.mode, len(steps), results, True)

    for index, (name, command) in enumerate(steps, start=1):
        print(f"\n[run-everything] {name}: {' '.join(command)}", flush=True)
        results.append(run(name, command))
        write_snapshot(args.mode, len(steps), results, index < len(steps))

    failures = [result for result in results if result["exit_code"] != 0]
    payload = write_snapshot(args.mode, len(steps), results, False)
    print(
        json.dumps(
            {
                "ok": not failures,
                "passed": payload["passed"],
                "failed": len(failures),
                "first_failure": failures[0]["name"] if failures else None,
                "output": str(OUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
