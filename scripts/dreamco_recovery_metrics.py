"""Read-only GitHub recovery inventory for Buddy and the DreamCo Command Center."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

try:
    from .coding_agent_coordination import public_summary
    from .dreamco_recovery_failures import (
        DEFAULT_JOB_PAGES,
        DEFAULT_RUN_PAGES,
        collect_failure_inventory,
        is_public_repository,
        read_pages,
    )
except ImportError:
    from coding_agent_coordination import public_summary
    from dreamco_recovery_failures import (
        DEFAULT_JOB_PAGES,
        DEFAULT_RUN_PAGES,
        collect_failure_inventory,
        is_public_repository,
        read_pages,
    )

REPOSITORIES = (
    "DreamCo-Technologies/Dreamcobots",
    "ireanjordan24/Dreamcobots-frontier-trust",
    "DreamCo-Technologies/dreamco-swift-platform",
)
API = "https://api.github.com"


class GitHub:
    """Small authenticated GitHub REST client."""

    def __init__(self, token: str) -> None:
        self.token = token

    def get(self, path: str) -> dict:
        request = urllib.request.Request(
            API + path,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "DreamCo-Buddy-Recovery-Audit",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            # Never copy raw provider errors into public snapshots.
            raise RuntimeError(f"GitHub API {exc.code}") from exc

    def pages(self, path: str, per_page: int = 100):
        page = 1
        while True:
            separator = "&" if "?" in path else "?"
            values = self.get(f"{path}{separator}per_page={per_page}&page={page}")
            if not isinstance(values, list):
                raise TypeError(f"Expected list from {path}")
            yield from values
            if len(values) < per_page:
                break
            page += 1


def read_repository_json(api: GitHub, repo: str, path: str, ref: str) -> dict:
    payload = api.get(f"/repos/{repo}/contents/{path}?ref={ref}")
    if payload.get("type") != "file" or payload.get("encoding") != "base64":
        raise RuntimeError(f"Expected a base64 repository file: {repo}/{path}")
    try:
        encoded = "".join(payload.get("content", "").split())
        raw = base64.b64decode(encoded, validate=True)
        value = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not parse repository JSON: {repo}/{path}") from exc
    if not isinstance(value, dict):
        raise TypeError(f"Expected a JSON object: {repo}/{path}")
    return value


def summarize_model_evidence(
    fleet: dict,
    domains: dict,
    architecture: dict,
    ledger: dict,
    runtime_connections: dict,
    architecture_approval: dict | None = None,
) -> dict:
    masterbots = fleet.get("masterbot_models", [])
    domain_models = domains.get("domains", [])
    if not isinstance(masterbots, list) or not isinstance(domain_models, list):
        raise TypeError("Model registries must contain model arrays")

    all_models = masterbots + domain_models
    status_counts = Counter(
        str(row.get("model_status", "UNKNOWN")) for row in all_models
    )
    masterbot_targets = Counter(
        str(row.get("parameter_count_target", "unknown")) for row in masterbots
    )
    domain_targets = Counter(
        str(row.get("parameter_count_target", "unknown")) for row in domain_models
    )
    planned_artifacts = sum(
        row.get("artifacts", {}).get("status") == "PLANNED_PATHS_NOT_CREATED"
        for row in all_models
        if isinstance(row.get("artifacts", {}), dict)
    )
    ledger_summary = ledger.get("summary", {})
    gates = ledger.get("global_gates", [])
    connections = runtime_connections.get("evidence", [])
    if not isinstance(connections, list):
        raise TypeError("Runtime connection evidence must be a list")
    connection_statuses = Counter(
        str(row.get("status", "unknown"))
        for row in connections
        if isinstance(row, dict)
    )
    architecture_target = architecture.get(
        "parameter_count_target_currently_registered"
    )
    approval = architecture_approval or {}
    approved_target = approval.get("approved_parameter_target")
    comparison_target = (
        approved_target if approved_target is not None else architecture_target
    )
    registered_masterbot_targets = {
        int(value) for value in masterbot_targets if value.isdigit()
    }
    registry_conflict = bool(
        comparison_target is not None
        and registered_masterbot_targets
        and registered_masterbot_targets != {int(comparison_target)}
    )
    return {
        "masterbot_targets": len(masterbots),
        "domain_targets": len(domain_models),
        "total_independent_targets": len(all_models),
        "model_status_counts": dict(status_counts),
        "specified_not_trained": status_counts.get("SPECIFIED_NOT_TRAINED", 0),
        "masterbot_parameter_targets": dict(masterbot_targets),
        "domain_parameter_targets": dict(domain_targets),
        "planned_artifact_roots_not_created": planned_artifacts,
        "training_receipt_paths_declared": sum(
            bool(row.get("artifacts", {}).get("training_receipt"))
            for row in all_models
            if isinstance(row.get("artifacts", {}), dict)
        ),
        "architecture_decision_status": architecture.get("status", "unknown"),
        "architecture_decision_parameter_target": architecture_target,
        "training_execution_allowed": architecture.get(
            "training_execution_allowed", False
        ),
        "architecture_registry_conflict": registry_conflict,
        "owner_approved_masterbot_parameter_target": approved_target,
        "architecture_approval_pr_number": approval.get("pr_number"),
        "architecture_approval_pr_state": approval.get("pr_state", "unknown"),
        "architecture_approval_status": approval.get("resolution_status", "unknown"),
        "architecture_approval_training_authorized": approval.get(
            "training_authorized", False
        ),
        "trained_weight_artifacts": ledger_summary.get("trained_weight_artifacts", 0),
        "production_ready_divisions": ledger_summary.get(
            "production_ready_divisions", 0
        ),
        "global_gates_passed": sum(gate.get("passed") is True for gate in gates),
        "global_gates_total": len(gates),
        "connection_evidence_records": len(connections),
        "runtime_verified_connections": connection_statuses.get("runtime_verified", 0),
        "sandbox_verified_connections": connection_statuses.get("sandbox_verified", 0),
        "truth_rule": (
            "Registry targets and planned artifact paths are not training evidence. "
            "Only committed, hash-bound training and evaluation receipts count."
        ),
    }


def summarize_business_evidence(success_program: dict, revenue_readiness: dict) -> dict:
    summary = success_program.get("summary", {})
    bots = revenue_readiness.get("bots", [])
    if not isinstance(bots, list):
        raise TypeError("Live revenue readiness must contain a bot list")
    state_counts = Counter(
        str(row.get("state", "unknown")) for row in bots if isinstance(row, dict)
    )
    live_enabled = sum(
        row.get("state") == "live_enabled" and row.get("live_checkout_allowed") is True
        for row in bots
        if isinstance(row, dict)
    )
    return {
        "profiles_routed": summary.get("profiles_routed"),
        "referenced_resource_hosts": summary.get("referenced_resource_hosts"),
        "verified_live_resource_hosts": summary.get("verified_live_resource_hosts"),
        "model_benchmark_targets": summary.get("model_benchmark_targets"),
        "production_ready_divisions": summary.get("production_ready_divisions"),
        "revenue_readiness_bot_count": len(bots),
        "revenue_state_counts": dict(state_counts),
        "live_enabled_revenue_bots": live_enabled,
        "event_runtime_evidence_records": None,
        "event_runtime_status": "not_verified_in_repository_inventory",
        "truth_rule": (
            "Catalog profiles, resource references, and benchmark targets are not "
            "live revenue, verified provider connections, or completed benchmarks."
        ),
    }


def read_masterbot_architecture_approval(api: GitHub) -> dict:
    repo = "DreamCo-Technologies/Dreamcobots"
    pull = api.get(f"/repos/{repo}/pulls/20057")
    merged_at = pull.get("merged_at")
    branch = "main" if merged_at else pull.get("head", {}).get("ref")
    if not branch:
        raise RuntimeError("Architecture approval PR has no readable head branch")
    decision = read_repository_json(
        api, repo, "config/model-architecture-decision.json", branch
    )
    resolution = decision.get("resolution") or {}
    return {
        "pr_number": 20057,
        "pr_state": pull.get("state", "unknown"),
        "merged": bool(merged_at),
        "resolution_status": resolution.get("status", "unknown"),
        "approved_parameter_target": resolution.get("derived_parameter_count"),
        "training_authorized": resolution.get("training_authorized", False),
    }


def check_state(api: GitHub, repo: str, sha: str) -> tuple[str, dict]:
    """Return fail-closed exact-SHA check state, including legacy statuses."""
    runs = []
    page = 1
    while True:
        payload = api.get(
            f"/repos/{repo}/commits/{sha}/check-runs?per_page=100&page={page}"
        )
        page_runs = payload.get("check_runs", [])
        runs.extend(page_runs)
        if len(page_runs) < 100:
            break
        page += 1

    status_payload = api.get(f"/repos/{repo}/commits/{sha}/status")
    statuses = status_payload.get("statuses", [])
    combined_state = status_payload.get("state", "unknown")
    counts = Counter(
        (
            run.get("status", "unknown")
            if run.get("status") != "completed"
            else run.get("conclusion") or "unknown"
        )
        for run in runs
    )
    counts.update(f"commit_status:{item.get('state', 'unknown')}" for item in statuses)

    if not runs and not statuses:
        return "no_check_runs", dict(counts)
    if any(run.get("status") != "completed" for run in runs):
        return "checks_pending", dict(counts)
    if (statuses and combined_state == "pending") or any(
        item.get("state") == "pending" for item in statuses
    ):
        return "checks_pending", dict(counts)

    # An action-required check is blocked on manual action, not a test failure.
    # Only explicit success is green; actual failures and other non-passing
    # conclusions take precedence over the separate action-required state.
    if any(run.get("conclusion") not in {"success", "action_required"} for run in runs):
        return "checks_failing", dict(counts)
    if statuses and any(item.get("state") != "success" for item in statuses):
        return "checks_failing", dict(counts)
    if statuses and combined_state != "success":
        return "checks_failing", dict(counts)
    if any(run.get("conclusion") == "action_required" for run in runs):
        return "checks_action_required", dict(counts)
    return "checks_completed_successfully_review_required", dict(counts)


def collect(
    api: GitHub,
    *,
    max_run_pages: int = DEFAULT_RUN_PAGES,
    max_job_pages: int = DEFAULT_JOB_PAGES,
    root: Path | None = None,
) -> dict:
    repositories = []
    portfolio = Counter()
    errors = []
    observations = {}
    root = root or Path(__file__).resolve().parents[1]

    for name in REPOSITORIES:
        try:
            metadata = api.get(f"/repos/{name}")
            if not is_public_repository(metadata):
                observations[name] = {"error": "visibility_not_public"}
                errors.append({"repository": name, "error": "visibility_not_public"})
                repositories.append(
                    {
                        "name": name,
                        "error": "visibility_not_public",
                        "pull_requests": [],
                    }
                )
                continue
            # Retain run evidence even if branch and PR pagination later fails.
            runs, run_coverage = read_pages(
                api, f"/repos/{name}/actions/runs", "workflow_runs", max_run_pages
            )
            observations[name] = {
                "metadata": metadata,
                "pulls": [],
                "runs": runs,
                "run_coverage": run_coverage,
                "open_pr_coverage": "not_collected",
            }
            if run_coverage["state"] != "complete":
                errors.append(
                    {
                        "repository": name,
                        "error": "workflow_run_coverage_incomplete",
                        "coverage": run_coverage,
                    }
                )
            pulls = list(api.pages(f"/repos/{name}/pulls?state=open"))
            observations[name]["pulls"] = pulls
            observations[name]["open_pr_coverage"] = "observed"
            branches = list(api.pages(f"/repos/{name}/branches"))

            pr_rows = []
            for pr in pulls:
                sha = pr["head"]["sha"]
                try:
                    readiness, counts = check_state(api, name, sha)
                except (RuntimeError, OSError, TypeError, ValueError):
                    readiness, counts = "checks_unavailable", {}
                    errors.append(
                        {
                            "repository": name,
                            "pr": pr["number"],
                            "error": "exact_head_checks_unavailable",
                        }
                    )

                pr_rows.append(
                    {
                        "number": pr["number"],
                        "title": pr["title"],
                        "html_url": pr["html_url"],
                        "draft": pr["draft"],
                        "head_branch": pr["head"]["ref"],
                        "base_branch": pr["base"]["ref"],
                        "base_sha": pr["base"].get("sha"),
                        "head_sha": sha,
                        "updated_at": pr["updated_at"],
                        "readiness": readiness,
                        "check_counts": counts,
                    }
                )
                portfolio[readiness] += 1

            workflow_counts = Counter(
                run.get("conclusion") or run.get("status") or "unknown" for run in runs
            )
            workflow_run_count = (
                len(runs) if run_coverage["state"] == "complete" else None
            )
            observed_counts = (
                dict(workflow_counts)
                if run_coverage["observed_count"] is not None
                else None
            )
            repositories.append(
                {
                    "name": name,
                    "default_branch": metadata["default_branch"],
                    "default_branch_sha": next(
                        (
                            b.get("commit", {}).get("sha")
                            for b in branches
                            if b.get("name") == metadata["default_branch"]
                        ),
                        None,
                    ),
                    "open_pr_count": len(pulls),
                    "branch_count": len(branches),
                    "workflow_run_count": workflow_run_count,
                    "workflow_runs_observed": run_coverage["observed_count"],
                    "workflow_run_coverage": run_coverage,
                    "workflow_counts": observed_counts,
                    "pull_requests": pr_rows,
                }
            )
            portfolio["repositories"] += 1
            portfolio["open_pull_requests"] += len(pulls)
            portfolio["branches"] += len(branches)
            portfolio["workflow_runs"] += len(runs)
        except (RuntimeError, OSError, TypeError, ValueError):
            observations.setdefault(name, {"error": "repository_inventory_unavailable"})
            errors.append(
                {"repository": name, "error": "repository_inventory_unavailable"}
            )
            repositories.append(
                {
                    "name": name,
                    "error": "repository_inventory_unavailable",
                    "pull_requests": [],
                }
            )

    model_evidence = None
    business_evidence = None
    try:
        model_evidence = summarize_model_evidence(
            read_repository_json(
                api,
                "DreamCo-Technologies/Dreamcobots",
                "config/model-fleet-120-registry.json",
                "main",
            ),
            read_repository_json(
                api,
                "DreamCo-Technologies/Dreamcobots",
                "config/domain-55-training-registry.json",
                "main",
            ),
            read_repository_json(
                api,
                "DreamCo-Technologies/Dreamcobots",
                "config/model-architecture-decision.json",
                "main",
            ),
            read_repository_json(
                api,
                "DreamCo-Technologies/Dreamcobots",
                "config/generated/production-evidence-ledger.json",
                "main",
            ),
            read_repository_json(
                api,
                "DreamCo-Technologies/Dreamcobots",
                "config/runtime-connection-evidence.json",
                "main",
            ),
            read_masterbot_architecture_approval(api),
        )
    except (RuntimeError, OSError, TypeError, ValueError):
        errors.append(
            {
                "repository": "DreamCo-Technologies/Dreamcobots",
                "model_evidence_error": "model_evidence_unavailable",
            }
        )

    try:
        business_evidence = summarize_business_evidence(
            read_repository_json(
                api,
                "DreamCo-Technologies/Dreamcobots",
                "config/generated/buddy_success_program.json",
                "main",
            ),
            read_repository_json(
                api,
                "DreamCo-Technologies/Dreamcobots",
                "config/generated/live-revenue-readiness.json",
                "main",
            ),
        )
    except (RuntimeError, OSError, TypeError, ValueError):
        errors.append(
            {
                "repository": "DreamCo-Technologies/Dreamcobots",
                "business_evidence_error": "business_evidence_unavailable",
            }
        )

    failure_inventory = collect_failure_inventory(
        api,
        REPOSITORIES,
        root,
        observations=observations,
        max_run_pages=max_run_pages,
        max_job_pages=max_job_pages,
    )
    observed_run_totals = [
        item["run_coverage"]["observed_count"]
        for item in observations.values()
        if item.get("run_coverage", {}).get("observed_count") is not None
    ]
    workflow_runs_observed = sum(observed_run_totals) if observed_run_totals else None
    full_run_coverage = all(
        observations.get(name, {}).get("run_coverage", {}).get("state") == "complete"
        for name in REPOSITORIES
    )

    return {
        "schema": "dreamco.buddy.repository_recovery.v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "source": "GitHub REST API",
        "mode": "read_only_inventory",
        "repositories": repositories,
        "summary": {
            "repository_count": portfolio["repositories"],
            "open_pull_requests": portfolio["open_pull_requests"],
            "branches": portfolio["branches"],
            "workflow_runs": workflow_runs_observed if full_run_coverage else None,
            "workflow_runs_observed": workflow_runs_observed,
            "checks_failing": portfolio["checks_failing"],
            "checks_action_required": portfolio["checks_action_required"],
            "checks_pending": portfolio["checks_pending"],
            "checks_unavailable": portfolio["checks_unavailable"],
            "no_check_runs": portfolio["no_check_runs"],
            "checks_completed_successfully_review_required": portfolio[
                "checks_completed_successfully_review_required"
            ],
            "coverage_errors": len(errors),
            "merge_ready": 0,
            "merge_ready_note": (
                "Read-only inventory; merge eligibility requires separate "
                "policy, review, protection, conflict, and exact-head validation."
            ),
        },
        "coverage_errors": errors,
        "model_evidence": model_evidence,
        "business_evidence": business_evidence,
        "failure_inventory": failure_inventory,
        "coding_agent_coordination": public_summary(),
        "safety": {
            "mutations_performed": False,
            "automatic_merge": False,
            "branch_deletion": False,
            "secrets_in_output": False,
            "unknown_is_pass": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        default="website/data/recovery/repository-recovery-status.json",
    )
    parser.add_argument("--max-run-pages", type=int, default=DEFAULT_RUN_PAGES)
    parser.add_argument("--max-job-pages", type=int, default=DEFAULT_JOB_PAGES)
    args = parser.parse_args()
    if not 1 <= args.max_run_pages <= 100 or not 0 <= args.max_job_pages <= 1000:
        parser.error("run page budget must be 1–100 and job page budget 0–1000")
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is required; no data was written.", file=sys.stderr)
        return 2

    try:
        report = collect(
            GitHub(token),
            max_run_pages=args.max_run_pages,
            max_job_pages=args.max_job_pages,
        )
    except (RuntimeError, OSError, TypeError, ValueError):
        print("Recovery inventory failed before snapshot generation.", file=sys.stderr)
        return 1

    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], sort_keys=True))
    if report["summary"]["coverage_errors"]:
        print(
            "Inventory completed with partial coverage; unknown values and "
            "coverage errors are recorded in the report.",
            file=sys.stderr,
        )
    return 0 if report["summary"]["repository_count"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
