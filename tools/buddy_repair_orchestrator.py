#!/usr/bin/env python3
"""Unify Actions, Issues, PR checks, and builder-agent audits into one incident queue.

This is the read-only coordinator described by BUDDY_REPAIR_EVENT_SCHEMA and
BUDDY_REPAIR_ORCHESTRATOR_SPEC. It creates normalized, evidence-linked incidents
and repair routes; it never edits source, reruns workflows, closes issues, merges,
deletes branches, resolves conflicts, or claims a root cause without proof.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
UNCLASSIFIED = "UNCLASSIFIED"


def stable_incident_id(source: str, source_id: str, family: str, commit_sha: str = "") -> str:
    material = "|".join((source, source_id, family, commit_sha))
    return "inc-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:24]


def _incident(
    source: str,
    source_id: str,
    title: str,
    family: str,
    evidence: list[str],
    affected_components: list[str],
    next_action: str,
    *,
    severity: str = UNCLASSIFIED,
    priority: str = UNCLASSIFIED,
    state: str = "detected",
    ref: str = "",
    related: list[str] | None = None,
    confidence: float = 0.0,
    commit_sha: str = "",
) -> dict[str, Any]:
    incident_id = stable_incident_id(source, source_id, family, commit_sha)
    occurred_at = datetime.now(timezone.utc).isoformat()
    event_id = "evt-" + hashlib.sha256(f"{incident_id}|{occurred_at}".encode("utf-8")).hexdigest()[:24]
    return {
        "event_id": event_id,
        "incident_id": incident_id,
        "source": source,
        "actor": "buddy-hourly-reconciliation",
        "source_id": source_id,
        "event_type": "detected",
        "occurred_at": occurred_at,
        "repository": "DreamCo-Technologies/Dreamcobots",
        "ref": ref or commit_sha or "unknown",
        "commit_sha": commit_sha or None,
        "status": "blocked" if state == "blocked_owner" else "failure" if source == "actions" else "unknown",
        "title": title,
        "failure_family": family or UNCLASSIFIED,
        "severity": severity,
        "priority": priority,
        "state": state,
        "confidence": confidence,
        "root_cause_status": "NOT_ESTABLISHED",
        "evidence_attestation": sorted(set(item for item in evidence if item)),
        "affected_components": sorted(set(item for item in affected_components if item)),
        "related": sorted(set(related or [])),
        "next_action": next_action,
        "repair_route": "GOVERNED_TRIAGE_THEN_APPROVED_REPAIR",
        "automatic_mutation_allowed": False,
        "human_approval_required": True,
    }


def _read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Required source report is missing: {path.relative_to(ROOT)}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Source report must be a JSON object: {path.relative_to(ROOT)}")
    return value


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_orchestration(
    reconciliation: dict[str, Any],
    actions: dict[str, Any],
    bots: dict[str, Any],
    taxonomy: dict[str, Any],
    source_commit: str = "unknown",
    source_report_hashes: dict[str, str] | None = None,
) -> dict[str, Any]:
    incidents: list[dict[str, Any]] = []
    pending_verifications: list[dict[str, Any]] = []

    for run in reconciliation.get("recent_failed_workflow_runs", []):
        run_id = str(run.get("id", "unknown"))
        incidents.append(_incident(
            "actions", run_id, f"Workflow failed: {run.get('name', 'unknown')}",
            "ci_configuration", [run.get("url", "")],
            [run.get("ci_configuration", ""), run.get("name", "")],
            "inspect_failed_job_logs_and_classify_root_cause",
            ref=run.get("head_sha") or run.get("branch", ""),
            commit_sha=run.get("head_sha", ""),
        ))

    for pr in reconciliation.get("open_pull_requests", []):
        number = int(pr.get("number", 0))
        head_sha = str(pr.get("head_sha") or "")
        pr_url = str(pr.get("url") or "")
        for check in pr.get("failed_exact_head_checks", []):
            check_name = str(check.get("name") or "unknown-check")
            incidents.append(_incident(
                "actions", f"pr:{number}:{head_sha}:{check_name}",
                f"PR #{number} exact-head check failed: {check_name}",
                "ci_configuration", [pr_url, str(check.get("url") or "")],
                [f"PR #{number}", check_name],
                "inspect_failed_check_logs_for_the_exact_head_sha",
                ref=head_sha, related=[f"PR #{number}"], commit_sha=head_sha,
            ))
        for check in pr.get("pending_exact_head_checks", []):
            pending_verifications.append({
                "pull_request": number,
                "head_sha": head_sha or None,
                "check": check.get("name"),
                "status": check.get("status"),
                "disposition": "NOT_VERIFIED_PENDING_EXACT_HEAD_RESULT",
                "url": pr_url,
            })
        if pr.get("mergeable_state") in {"dirty", "conflicting"}:
            incidents.append(_incident(
                "monitor", f"pr-conflict:{number}:{head_sha}",
                f"PR #{number} has a merge conflict",
                "merge_conflict_branch_drift", [pr_url],
                [f"PR #{number}", str(pr.get("head_branch") or "")],
                "preserve_branch_and_request_semantic_conflict_resolution",
                ref=head_sha, related=[f"PR #{number}"], commit_sha=head_sha,
            ))

    for issue in reconciliation.get("open_issues", []):
        number = int(issue.get("number", 0))
        family = str(issue.get("failure_family") or UNCLASSIFIED)
        confidence = {"high": 0.9, "medium": 0.55}.get(issue.get("classification_confidence"), 0.0)
        incidents.append(_incident(
            "issue", str(number), f"Issue #{number}: {issue.get('title', '')}",
            family, [str(issue.get("url") or "")],
            [f"Issue #{number}", *issue.get("labels", [])],
            str(issue.get("next_action") or "triage_issue_root_cause"),
            severity=str(issue.get("severity") or UNCLASSIFIED),
            priority=str(issue.get("priority") or UNCLASSIFIED),
            state=str(issue.get("triage_state") or "detected"),
            related=[f"PR #{n}" for n in issue.get("linked_pull_requests", [])],
            confidence=confidence,
        ))

    for finding in actions.get("findings", []):
        errors = finding.get("errors") or []
        for error in errors:
            path = str(finding.get("ci_configuration") or "unknown-workflow")
            incidents.append(_incident(
                "actions", f"static:{path}:{error}",
                f"Static Actions workflow finding: {finding.get('display_name', path)}",
                "ci_configuration", [f"https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/{path}"],
                [path], "repair_workflow_only_after_root_cause_and_owner_review",
                state="detected", ref=source_commit, commit_sha=source_commit,
            ))

    for blocker in bots.get("release_blockers", []):
        incidents.append(_incident(
            "agent", f"bot-audit:{blocker}", f"Builder-agent inventory blocker: {blocker}",
            "owner_external_blocker", ["config/generated/bot-accounting-placement-audit.json"],
            ["App_bots", ".github/agents", "division placement registry"],
            "inspect_bot_accounting_and_placement_evidence",
            state="blocked_owner", ref=source_commit, commit_sha=source_commit,
        ))
    for error in taxonomy.get("validation_errors", []):
        incidents.append(_incident(
            "agent", f"taxonomy:{error}", f"Builder taxonomy validation: {error}",
            "evidence_attestation", ["config/generated/builder-bot-taxonomy-index.json"],
            ["builder bot taxonomy", "120-model fleet registry"],
            "repair_registry_contract_or_source_metadata_without_promoting_readiness",
            state="blocked_owner", ref=source_commit, commit_sha=source_commit,
        ))

    coverage = reconciliation.get("coverage_status", "UNKNOWN")
    if coverage != "COMPLETE":
        incidents.append(_incident(
            "monitor", "hourly-inventory-coverage",
            "Hourly reconciliation inventory is incomplete",
            "evidence_attestation", [],
            ["open pull requests", "open issues", "workflow runs", "exact-head checks"],
            "inspect_pagination_coverage_and_complete_the_missing_inventory",
            state="blocked_owner", ref=source_commit, commit_sha=source_commit,
        ))
    incidents.sort(key=lambda item: (item["source"], item["incident_id"]))
    by_source = Counter(item["source"] for item in incidents)
    by_family = Counter(item["failure_family"] for item in incidents)
    by_priority = Counter(item["priority"] for item in incidents)
    by_state = Counter(item["state"] for item in incidents)
    source_counts = {
        "open_issues": reconciliation.get("summary", {}).get("open_issues_scanned", 0),
        "open_pull_requests": reconciliation.get("summary", {}).get("open_pull_requests_scanned", 0),
        "failed_workflow_runs": reconciliation.get("summary", {}).get("failed_or_cancelled_runs_scanned", 0),
        "builder_bot_profiles": bots.get("total_profile_count", 0),
        "specialist_agents": bots.get("specialist_agent_count", 0),
        "model_targets": taxonomy.get("summary", {}).get("independent_model_targets", 0),
        "masterbot_models": taxonomy.get("summary", {}).get("masterbot_models", 0),
        "domain_models": taxonomy.get("summary", {}).get("domain_models", 0),
    }
    return {
        "schema": "dreamco.buddy_incident_orchestration.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": "DreamCo-Technologies/Dreamcobots",
        "source_commit": source_commit,
        "source_report_sha256": source_report_hashes or {},
        "coverage_status": "COMPLETE" if coverage == "COMPLETE" and taxonomy.get("index_status") == "PASS" else "INCOMPLETE",
        "source_inventory": source_counts,
        "readiness_truth": {
            "builder_records": taxonomy.get("summary", {}).get("builder_bot_records", 0),
            "production_ready_claims_from_inventory": taxonomy.get("summary", {}).get("production_ready_claims_from_this_inventory", 0),
            "independent_model_targets": taxonomy.get("summary", {}).get("independent_model_targets", 0),
            "model_targets_claimed_trained": taxonomy.get("summary", {}).get("model_targets_claimed_trained", 0),
            "model_fleet_registry_status": "OWNER_APPROVED_TARGET_NOT_TRAINED",
        },
        "summary": {
            "incident_count": len(incidents),
            "pending_exact_head_verifications": len(pending_verifications),
            "by_source": dict(sorted(by_source.items())),
            "by_failure_family": dict(sorted(by_family.items())),
            "by_priority": dict(sorted(by_priority.items())),
            "by_state": dict(sorted(by_state.items())),
            "open_issue_duplicate_candidates": len(reconciliation.get("issue_duplicate_candidates", [])),
            "pr_overlap_candidates": len(reconciliation.get("overlap_candidates", [])),
        },
        "incidents": incidents,
        "pending_verifications": pending_verifications,
        "issue_duplicate_candidates": reconciliation.get("issue_duplicate_candidates", []),
        "pr_overlap_candidates": reconciliation.get("overlap_candidates", []),
        "source_truth": {
            "actions_static_critical_errors": actions.get("critical_error_count", 0),
            "actions_static_warnings": actions.get("warning_count", 0),
            "bot_accounting_release_blockers": len(bots.get("release_blockers", [])),
            "taxonomy_validation_errors": len(taxonomy.get("validation_errors", [])),
            "raw_logs_included": False,
            "issue_bodies_included": False,
        },
        "policy": {
            "read_only_orchestration": True,
            "no_source_edits": True,
            "no_workflow_reruns_from_this_script": True,
            "no_issue_closure": True,
            "no_branch_deletion": True,
            "no_force_push": True,
            "no_merge": True,
            "no_conflict_autoresolution": True,
            "no_training_or_production_readiness_claim_without_independent_evidence": True,
            "human_approval_required_for_mutations": True,
        },
        "truth_boundary": (
            "This report unifies observations and routes the next diagnosis. It is not a repair receipt. "
            "Root cause remains NOT_ESTABLISHED until logs/tests prove it; code changes require the governed repair path, "
            "exact-head verification, and owner review. Inventory presence, passing static checks, and model specifications "
            "do not establish live operation, trained weights, or production readiness."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reconciliation", default="reports/buddy-hourly-reconciliation.json")
    parser.add_argument("--actions", default="config/generated/actions-health-report.json")
    parser.add_argument("--bots", default="config/generated/bot-accounting-placement-audit.json")
    parser.add_argument("--taxonomy", default="config/generated/builder-bot-taxonomy-index.json")
    parser.add_argument("--json-output", default="reports/buddy-incident-orchestrator.json")
    parser.add_argument("--markdown-output", default="reports/BUDDY_INCIDENT_ORCHESTRATOR.md")
    args = parser.parse_args()
    read = lambda value: _read(ROOT / value)
    reconciliation, actions, bots, taxonomy = (
        read(args.reconciliation), read(args.actions), read(args.bots), read(args.taxonomy)
    )
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip() or "unknown"
    source_paths = {
        "hourly_reconciliation": ROOT / args.reconciliation,
        "actions_health": ROOT / args.actions,
        "bot_accounting": ROOT / args.bots,
        "builder_taxonomy": ROOT / args.taxonomy,
    }
    source_hashes = {name: _sha256(path) for name, path in source_paths.items()}
    report = build_orchestration(reconciliation, actions, bots, taxonomy, commit, source_hashes)
    json_path, md_path = ROOT / args.json_output, ROOT / args.markdown_output
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# Buddy Unified Incident Orchestrator", "",
        f"- Coverage: **{report['coverage_status']}**",
        f"- Incidents: **{report['summary']['incident_count']}**",
        f"- Pending exact-head checks: **{report['summary']['pending_exact_head_verifications']}**",
        f"- Builder bot profiles: **{report['source_inventory']['builder_bot_profiles']}**",
        f"- Specialist agents: **{report['source_inventory']['specialist_agents']}**",
        f"- Independent model targets: **{report['source_inventory']['model_targets']}** (65 MasterBots + 55 domain models)",
        f"- Production-ready claims from inventory: **{report['readiness_truth']['production_ready_claims_from_inventory']}**",
        f"- Trained model claims from inventory: **{report['readiness_truth']['model_targets_claimed_trained']}**", "",
        "## Incidents by source", "",
    ]
    lines.extend(f"- {key}: {value}" for key, value in report["summary"]["by_source"].items())
    lines += ["", "## Incidents by failure family", ""]
    lines.extend(f"- {key}: {value}" for key, value in report["summary"]["by_failure_family"].items())
    lines += ["", "## Owner / repair boundaries", "", report["truth_boundary"], ""]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"coverage_status": report["coverage_status"], **report["summary"]}, sort_keys=True))
    return 0 if report["coverage_status"] == "COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
