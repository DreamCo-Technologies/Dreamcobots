"""Fail-closed six-workstream production closure audit for DreamCo.

This command audits existing evidence and writes a report. It deliberately does
not scaffold fake courses/runtimes, mark clean-room reviews complete, create
training receipts, change SQLite state, or mutate sibling repositories.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SPECIALIST_REPOS = [
    "dreamco-buddy-core",
    "dreamco-onet-classifier",
    "dreamco-curriculum-forge",
    "dreamco-fcc-delta-sync",
    "dreamco-reverse-architect",
    "dreamco-data-foundry",
    "dreamco-model-foundry",
    "dreamco-division-evaluator",
    "dreamco-edge-runner",
    "dreamco-repo-sentinel",
    "dreamco-ci-autofixer",
    "dreamco-pr-auditor",
    "dreamco-sandbox-executor",
    "dreamco-portal-gateway",
    "dreamco-media-studio",
]


@dataclass
class WorkstreamReceipt:
    workstream: str
    status: str
    items_checked: int
    items_passed: int
    evidence_sha256: str
    details: dict[str, Any]


def digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode(
        "utf-8"
    )
    return hashlib.sha256(raw).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(  # noqa: TRY004
            f"{path.relative_to(ROOT)} must contain a JSON object"
        )
    return payload


def receipt(
    name: str, details: dict[str, Any], checked: int, passed: int, complete: bool
) -> WorkstreamReceipt:
    return WorkstreamReceipt(
        workstream=name,
        status="PASS" if complete else "BLOCKED",
        items_checked=checked,
        items_passed=passed,
        evidence_sha256=digest(details),
        details=details,
    )


def audit_curriculum() -> WorkstreamReceipt:
    from buddy.learning.course_track_registry import (
        resources_for_division,
        resources_for_masterbot,
    )

    domains = read_json(ROOT / "config/domain-55-training-registry.json").get(
        "domains", []
    )
    bots = read_json(ROOT / "config/masterbot-65-registry.json").get("divisions", [])
    crosswalk = read_json(ROOT / "config/generated/masterbot-55-domain-crosswalk.json")
    domain_results = []
    bot_results = []
    for domain in domains:
        name = domain["domain_name"]
        try:
            count = len(resources_for_division(name, ROOT))
            domain_results.append(
                {
                    "domain": name,
                    "authored_internal_lessons": count,
                    "status": "PASS" if count else "MISSING_COURSEWARE",
                }
            )
        except Exception as exc:  # noqa: BLE001
            domain_results.append(
                {"domain": name, "status": "ERROR", "reason": str(exc)}
            )
    for bot in bots:
        name = bot["name"]
        try:
            count = len(resources_for_masterbot(name, ROOT))
            bot_results.append(
                {
                    "masterbot": name,
                    "authored_internal_lessons": count,
                    "status": "PASS" if count else "MISSING_COURSEWARE",
                }
            )
        except Exception as exc:  # noqa: BLE001
            bot_results.append(
                {"masterbot": name, "status": "ERROR", "reason": str(exc)}
            )
    approved = (
        crosswalk.get("status") == "owner_approved_github_identity_attested"
        and crosswalk.get("counts", {}).get("unresolved_domain_divisions") == 0
        and crosswalk.get("counts", {}).get("unresolved_masterbots") == 0
    )
    passed = sum(
        row.get("status") == "PASS" for row in domain_results + bot_results
    ) + int(approved)
    total = len(domain_results) + len(bot_results) + 1
    details = {
        "domain_profiles": len(domains),
        "masterbot_lanes": len(bots),
        "approved_crosswalk": approved,
        "unresolved_domain_mappings": crosswalk.get("counts", {}).get(
            "unresolved_domain_divisions"
        ),
        "unresolved_masterbot_mappings": crosswalk.get("counts", {}).get(
            "unresolved_masterbots"
        ),
        "domain_lesson_coverage": domain_results,
        "masterbot_lesson_coverage": bot_results,
        "note": "Lesson routing coverage is not proof of complete G0-G6 course depth or model training.",
    }
    return receipt(
        "1_curriculum_and_bootcamp_completion", details, total, passed, passed == total
    )


def audit_runtimes() -> WorkstreamReceipt:
    domains = read_json(ROOT / "config/domain-55-training-registry.json").get(
        "domains", []
    )
    required = [
        ROOT / "buddy/learning/runtime_bridge.py",
        ROOT / "buddy/fleet_runtime/router.py",
        ROOT / "dreamco_platform/automation/task_runner.py",
        ROOT / "tools/smoke_commandcore_bootcamp.py",
    ]
    missing_shared = [
        str(path.relative_to(ROOT)) for path in required if not path.is_file()
    ]
    division_configs = []
    for row in domains:
        config = ROOT / "config" / "divisions" / f"{row['domain_id']}.json"
        division_configs.append(
            {"domain_id": row["domain_id"], "config_present": config.is_file()}
        )
    smoke = {"status": "NOT_RUN"}
    if not missing_shared:
        run = subprocess.run(  # noqa: PLW1510
            [sys.executable, str(ROOT / "tools/smoke_commandcore_bootcamp.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        smoke = {
            "status": "PASS" if run.returncode == 0 else "FAIL",
            "returncode": run.returncode,
            "stdout_tail": run.stdout[-2000:],
            "stderr_tail": run.stderr[-2000:],
        }
    passed = (
        sum(x["config_present"] for x in division_configs)
        + sum(path.is_file() for path in required)
        + int(smoke["status"] == "PASS")
    )
    total = len(division_configs) + len(required) + 1
    details = {
        "domain_runtime_config_coverage": division_configs,
        "missing_shared_runtime_files": missing_shared,
        "commandcore_bootcamp_smoke": smoke,
        "note": "A CommandCore smoke test does not certify all 55 domain runtimes; each domain still needs sandbox and integration evidence.",
    }
    return receipt(
        "2_division_runtime_implementation", details, total, passed, passed == total
    )


def audit_training() -> WorkstreamReceipt:
    from tools.verify_model_fleet_120_checkpoints import audit_fleet

    report = audit_fleet()
    passed = report["verified_artifact_count"]
    details = {
        "fleet_status": report["fleet_status"],
        "masterbot_model_count": report["masterbot_model_count"],
        "domain_model_count": report["domain_model_count"],
        "canonical_model_count": report["canonical_model_count"],
        "verified_artifact_count": passed,
        "blocked_model_count": report["blocked_model_count"],
        "results": report["results"],
        "note": "Structural receipts are not independent training audits or production-release evidence.",
    }
    return receipt("3_real_training_evidence", details, 120, passed, passed == 120)


def audit_security() -> WorkstreamReceipt:
    workflow_dir = ROOT / ".github/workflows"
    workflows = sorted(path.name for path in workflow_dir.glob("*.yml")) + sorted(
        path.name for path in workflow_dir.glob("*.yaml")
    )
    codeql = any("codeql" in name.lower() for name in workflows)
    supply_chain = any(
        "supply-chain" in name.lower() or "dependency" in name.lower()
        for name in workflows
    )
    secret_scan = any(
        "secret" in name.lower() or "gitleaks" in name.lower() for name in workflows
    )
    security_md = (ROOT / "SECURITY.md").is_file()
    checks = {
        "codeql_workflow": codeql,
        "supply_chain_or_dependency_workflow": supply_chain,
        "secret_scan_workflow": secret_scan,
        "security_policy": security_md,
    }
    passed = sum(checks.values())
    details = {
        "checks": checks,
        "workflow_files": workflows,
        "note": "Workflow presence is not a substitute for successful current CI runs, dependency remediation, or a clean secret scan.",
    }
    return receipt(
        "4_security_hardening", details, len(checks), passed, passed == len(checks)
    )


def audit_integrations() -> WorkstreamReceipt:
    runtime_map = ROOT / "buddy_os/integration/runtime_map.yaml"
    fleet_runtime = ROOT / "server/fleet-runtime.ts"
    health_receipt = ROOT / "artifacts/telemetry/integration-health.json"
    details: dict[str, Any] = {
        "runtime_map_present": runtime_map.is_file(),
        "fleet_runtime_present": fleet_runtime.is_file(),
        "live_health_receipt_present": health_receipt.is_file(),
        "live_health_receipt": None,
    }
    if health_receipt.is_file():
        try:
            details["live_health_receipt"] = read_json(health_receipt)
        except Exception as exc:  # noqa: BLE001
            details["live_health_receipt_error"] = str(exc)
    verified = bool(
        details["runtime_map_present"]
        and details["fleet_runtime_present"]
        and isinstance(details["live_health_receipt"], dict)
        and details["live_health_receipt"].get("status") == "PASS"
        and details["live_health_receipt"].get("live_probe") is True
    )
    passed = sum(
        (details["runtime_map_present"], details["fleet_runtime_present"], verified)
    )
    return receipt(
        "5_integrations_registry_and_live_health", details, 3, passed, verified
    )


def audit_cross_repo_adoption() -> WorkstreamReceipt:
    workspace = ROOT.parent
    results = []
    for name in SPECIALIST_REPOS:
        path = workspace / name
        accessible = path.is_dir() and (path / ".git").exists()
        required = [
            "AGENTS.md",
            "CONTRIBUTING.md",
            ".dreamco/capability.json",
            ".github/workflows/dreamco-universal-gate.yml",
        ]
        missing = (
            [item for item in required if not (path / item).is_file()]
            if accessible
            else required
        )
        results.append(
            {
                "repository": name,
                "workspace_checkout_present": accessible,
                "missing_standard_files": missing,
                "status": (
                    "PASS" if accessible and not missing else "PENDING_PR_ROLLOUT"
                ),
            }
        )
    passed = sum(row["status"] == "PASS" for row in results)
    details = {
        "repositories_expected": len(SPECIALIST_REPOS),
        "repositories_adopted_and_locally_verifiable": passed,
        "repositories": results,
        "remote_mutation_performed": False,
        "note": "This audit never writes to sibling repositories. Each remote adoption must be delivered through a reviewable PR and verified CI.",
    }
    return receipt(
        "6_cross_repository_standard_adoption",
        details,
        len(results),
        passed,
        passed == len(results),
    )


def run_closure_audit() -> dict[str, Any]:
    receipts = [
        audit_curriculum(),
        audit_runtimes(),
        audit_training(),
        audit_security(),
        audit_integrations(),
        audit_cross_repo_adoption(),
    ]
    return {
        "schema": "dreamco.production_closure_audit.v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "repository": "DreamCo-Technologies/Dreamcobots",
        "canonical_model_fleet": {
            "masterbots": 65,
            "domain_models": 55,
            "total": 120,
            "parameters_each": 54_342_144,
        },
        "overall_status": (
            "PRODUCTION_CLOSURE_VERIFIED"
            if all(row.status == "PASS" for row in receipts)
            else "BLOCKED_OPEN_WORKSTREAMS"
        ),
        "workstreams": [asdict(row) for row in receipts],
        "mutations": {
            "training_performed": False,
            "weights_created": False,
            "courseware_scaffolded": False,
            "runtime_stubs_created": False,
            "sibling_repositories_modified": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "artifacts/telemetry/production_closure_report.json",
    )
    args = parser.parse_args()
    report = run_closure_audit()
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["overall_status"] == "PRODUCTION_CLOSURE_VERIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
