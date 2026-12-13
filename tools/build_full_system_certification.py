#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / "config/full-system-operational-certification.json"
OUT = ROOT / "config/generated/full-system-operational-certification.json"
REPORT = ROOT / "reports/FULL_SYSTEM_OPERATIONAL_CERTIFICATION.md"
LIVE_RUNTIME_SMOKE = ROOT / "config/generated/live-production-runtime-smoke.json"

SOURCES = {
    "verification": ROOT / "tmp/dreamco-verification/latest.json",
    "speed_accuracy": ROOT / "config/generated/system-speed-accuracy-benchmarks.json",
    "runtime_smoke": ROOT / "config/generated/production-runtime-smoke.json",
    "connections": ROOT / "config/generated/runtime-connection-readiness.json",
    "repository_connections": ROOT / "config/generated/repository-system-connections.json",
    "code_trust": ROOT / "config/generated/trusted-code-delivery-audit.json",
    "bot_accounting": ROOT / "config/generated/bot-accounting-placement-audit.json",
    "legacy_recovery": ROOT / "config/generated/legacy-bot-recovery-manifest.json",
    "unified_bots": ROOT / "config/generated/unified-bot-system.json",
    "maximum_sandbox": ROOT / "config/generated/maximum-sandbox-matrix.json",
    "sandbox_runtime": ROOT / "config/generated/maximum-sandbox-runtime-audit.json",
    "ontology": ROOT / "config/generated/dreamco-ontology-snapshot.json",
    "work_benchmarks": ROOT / "config/generated/work-platform-benchmark-backlog.json",
    "manufacturing": ROOT / "config/generated/manufacturing-productivity-benchmarks.json",
    "universal_benchmark": ROOT / "config/generated/universal-capability-benchmark.json",
    "business_benchmarks": ROOT / "config/generated/business-lifecycle-benchmarks.json",
    "creative_benchmarks": ROOT / "config/generated/creative-studio-mastery-benchmarks.json",
    "government_benchmarks": ROOT / "config/generated/government-public-sector-benchmarks.json",
    "benchmark_gap_registry": ROOT / "config/generated/parallel-benchmark-gap-registry.json",
    "value_discovery": ROOT / "config/generated/continuous-value-discovery-backlog.json",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def runtime_connection_evidence_valid(document):
    """Validate typed, timestamped, internally consistent runtime probe evidence."""
    if not isinstance(document, dict):
        return False
    rows = document.get("connections")
    connection_count = document.get("connection_count")
    verified_count = document.get("runtime_verified_count")
    all_verified_claim = document.get("all_declared_runtime_connections_verified")
    if not isinstance(rows, list):
        return False
    if type(connection_count) is not int or connection_count != len(rows):
        return False
    if type(verified_count) is not int:
        return False
    if type(all_verified_claim) is not bool:
        return False

    allowed_states = {
        "declared", "adapter_ready", "credentials_required",
        "sandbox_verified", "runtime_verified", "blocked", "not_applicable",
    }
    ids = []
    verified_rows = []
    for row in rows:
        if not isinstance(row, dict):
            return False
        connection_id = row.get("connection_id")
        state = row.get("state")
        runtime_verified = row.get("runtime_verified")
        if not isinstance(connection_id, str) or not connection_id.strip():
            return False
        if not isinstance(state, str) or state not in allowed_states:
            return False
        if type(runtime_verified) is not bool or runtime_verified is not (state == "runtime_verified"):
            return False
        ids.append(connection_id.strip())
        if state == "runtime_verified":
            evidence_reference = row.get("evidence_reference")
            tested_at = row.get("tested_at")
            if not isinstance(evidence_reference, str) or not evidence_reference.strip():
                return False
            if not isinstance(tested_at, str) or not tested_at.strip():
                return False
            try:
                parsed_at = datetime.fromisoformat(tested_at.strip().replace("Z", "+00:00"))
            except ValueError:
                return False
            if parsed_at.tzinfo is None or parsed_at.utcoffset() is None:
                return False
            verified_rows.append(row)

    if len(ids) != len(set(ids)) or verified_count != len(verified_rows):
        return False
    all_verified = bool(rows) and len(verified_rows) == len(rows)
    return all_verified_claim is all_verified


def ci_production_mode_runtime_smoke_ready(document):
    """A local CI smoke proves core runtime behavior, not live production readiness."""
    return (
        isinstance(document, dict)
        and document.get("smoke_scope") == "isolated_ci_production_mode"
        and document.get("core_smoke_passed") is True
        and document.get("passed") is True
        and document.get("health_status") == 200
        and document.get("route_runtime_initialized") is True
        and document.get("database_configured") is True
        and document.get("database_healthy") is True
    )


def external_provider_configuration_ready(document):
    """Require the configured production providers reported by the live readiness probe."""
    if not isinstance(document, dict):
        return False
    providers = document.get("external_configuration")
    return isinstance(providers, dict) and all(
        providers.get(key) is True for key in ("stripe", "stripe_webhook", "openai")
    )


def live_production_runtime_smoke_ready(document):
    """Validate a read-only live-production probe bound to a workflow run and commit."""
    if not isinstance(document, dict):
        return False
    if document.get("schema") != "dreamco.live_production_runtime_smoke.v1":
        return False
    if document.get("environment") != "production" or document.get("passed") is not True:
        return False
    if document.get("health_status") != 200 or document.get("readiness_status") != 200:
        return False
    if document.get("application_ready") is not True:
        return False
    if document.get("read_only") is not True:
        return False
    if document.get("writes_performed") is not False or document.get("deployment_performed") is not False:
        return False
    for key in ("probe_id", "target_host", "evidence_reference"):
        if not isinstance(document.get(key), str) or not document[key].strip():
            return False
    if document.get("evidence_reference") != "config/generated/live-production-runtime-smoke.json":
        return False
    if not isinstance(document.get("run_id"), int) or document["run_id"] <= 0:
        return False
    if not isinstance(document.get("run_attempt"), int) or document["run_attempt"] <= 0:
        return False
    if not re.fullmatch(r"[0-9a-f]{40}", str(document.get("commit_sha", ""))):
        return False
    for key in ("target_url_sha256", "health_payload_sha256", "readiness_payload_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", str(document.get(key, ""))):
            return False
    try:
        tested_at = datetime.fromisoformat(str(document.get("tested_at", "")).replace("Z", "+00:00"))
    except ValueError:
        return False
    if tested_at.tzinfo is None or tested_at.utcoffset() is None:
        return False
    checks = document.get("checks")
    if not isinstance(checks, dict) or not all(
        checks.get(key) is True for key in ("database_configured", "database_healthy", "route_runtime_initialized")
    ):
        return False
    return external_provider_configuration_ready(document)


def runtime_connections_fully_verified(document):
    """A valid inventory is not enough: every declared runtime connection needs a probe."""
    return (
        runtime_connection_evidence_valid(document)
        and document.get("connection_count", 0) > 0
        and document.get("runtime_verified_count") == document.get("connection_count")
        and document.get("all_declared_runtime_connections_verified") is True
    )


def production_runtime_smoke_ready(document):
    """Backward-compatible strict predicate for application readiness."""
    return (
        isinstance(document, dict)
        and document.get("passed") is True
        and document.get("health_status") == 200
        and document.get("readiness_status") == 200
        and document.get("application_ready") is True
    )


def work_platform_benchmarks_ready(document):
    """A missing work catalog or empty generated backlog is a certification failure."""
    cases = document.get("cases")
    count = document.get("benchmark_case_count")
    return (
        document.get("status") == "generated"
        and isinstance(cases, list)
        and isinstance(count, int)
        and count > 0
        and len(cases) == count
        and document.get("task_count", 0) > 0
    )


def main() -> int:
    program = json.loads(PROGRAM.read_text(encoding="utf-8"))
    docs = {name: load(path) for name, path in SOURCES.items()}
    docs["live_runtime_smoke"] = load(LIVE_RUNTIME_SMOKE)
    d = docs
    blockers = [f"missing evidence:{name}" for name, path in SOURCES.items() if not path.exists()]
    checks = {
        "universal_verification_expectations": (
            d["verification"].get("scope") == "universal_verification_expectations_only"
            and d["verification"].get("productionReady") is True
        ),
        "speed_accuracy": d["speed_accuracy"].get("ok") is True,
        "ci_production_mode_runtime_smoke": ci_production_mode_runtime_smoke_ready(d["runtime_smoke"]),
        "live_production_runtime_smoke": live_production_runtime_smoke_ready(d["live_runtime_smoke"]),
        "external_provider_configuration": external_provider_configuration_ready(d["live_runtime_smoke"]),
        "trusted_code_static_audit": not d["code_trust"].get("release_blockers", ["missing"]),
        "bot_accounting": d["bot_accounting"].get("accounting_complete") is True,
        "legacy_recovery_inventory": d["legacy_recovery"].get("file_count", 0) > 0,
        "unified_bot_system": d["unified_bots"].get("canonical_bot_count") == 1051,
        "maximum_sandbox_matrix": (
            d["maximum_sandbox"].get("worker_count", 0) >= 1051
            and d["maximum_sandbox"].get("minimum_test_dimensions_per_applicable_case", 0) >= 40
        ),
        "canonical_sandbox_runtime_evidence": d["sandbox_runtime"].get("all_canonical_workers_have_runtime_evidence") is True,
        "ontology_snapshot": d["ontology"].get("object_count", 0) > 0 and d["ontology"].get("link_count", 0) > 0,
        "runtime_connection_truth": runtime_connection_evidence_valid(d["connections"]),
        "runtime_connections_fully_verified": runtime_connections_fully_verified(d["connections"]),
        "repository_connection_integrity": d["repository_connections"].get("ok") is True,
        "work_platform_benchmarks": work_platform_benchmarks_ready(d["work_benchmarks"]),
        "manufacturing_productivity_benchmarks": d["manufacturing"].get("benchmark_case_count", 0) > 0,
        "universal_human_computer_ai_benchmark": d["universal_benchmark"].get("case_count", 0) > 0,
        "business_lifecycle_benchmarks": d["business_benchmarks"].get("case_count", 0) > 0,
        "creative_mastery_benchmarks": d["creative_benchmarks"].get("case_count", 0) > 0,
        "government_public_sector_benchmarks": d["government_benchmarks"].get("case_count", 0) > 0,
        "all_benchmarks_have_gap_workers": d["benchmark_gap_registry"].get("benchmark_case_count", 0) > 0,
        "continuous_value_discovery": d["value_discovery"].get("candidate_count", 0) > 0,
    }
    blockers += [name for name, passed in checks.items() if not passed]
    connections = d["connections"]
    all_connections = connections.get("all_declared_runtime_connections_verified") is True
    core = not blockers
    status = "certified" if core and all_connections else (
        "core_certified_external_connection_gaps" if core else "blocked"
    )
    payload = {
        "schema": "dreamco.full_system_operational_certification.generated.v5",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "core_operational_certified": core,
        "all_declared_runtime_connections_verified": all_connections,
        "fully_operational_and_connected_claim_allowed": core and all_connections,
        "checks": checks,
        "release_blockers": sorted(set(blockers)),
        "connection_summary": {
            "declared": connections.get("connection_count", 0),
            "runtime_verified": connections.get("runtime_verified_count", 0),
            "unverified": max(0, connections.get("connection_count", 0) - connections.get("runtime_verified_count", 0)),
            "internal_references": d["repository_connections"].get("reference_count", 0),
            "internal_blockers": d["repository_connections"].get("release_blocker_count", 0),
        },
        "speed_summary": {
            "passed": d["speed_accuracy"].get("speed_passed", 0),
            "total": d["speed_accuracy"].get("speed_total", 0),
        },
        "accuracy_summary": {
            "passed": d["speed_accuracy"].get("accuracy_passed", 0),
            "total": d["speed_accuracy"].get("accuracy_total", 0),
        },
        "runtime_summary": {
            "ci_smoke_scope": d["runtime_smoke"].get("smoke_scope"),
            "ci_core_smoke_passed": d["runtime_smoke"].get("core_smoke_passed") is True,
            "live_smoke_passed": d["live_runtime_smoke"].get("passed") is True,
            "live_smoke_run_id": d["live_runtime_smoke"].get("run_id"),
            "live_smoke_commit_sha": d["live_runtime_smoke"].get("commit_sha"),
            "live_smoke_tested_at": d["live_runtime_smoke"].get("tested_at"),
            "application_ready": d["live_runtime_smoke"].get("application_ready") is True,
            "external_configuration": d["live_runtime_smoke"].get("external_configuration", {}),
        },
        "recovery_summary": {
            "legacy_files": d["legacy_recovery"].get("file_count", 0),
            "recoverable_candidates": d["legacy_recovery"].get("recoverable_candidate_file_count", 0),
            "canonical_bots": d["unified_bots"].get("canonical_bot_count", 0),
        },
        "sandbox_summary": {
            "workers": d["maximum_sandbox"].get("worker_count", 0),
            "overlays": d["maximum_sandbox"].get("minimum_test_dimensions_per_applicable_case", 0),
            "canonical_runtime_coverage_percent": d["sandbox_runtime"].get("canonical_worker_runtime_coverage_percent", 0),
            "noncanonical_workers_requiring_explicit_evidence": d["sandbox_runtime"].get("noncanonical_workers_requiring_explicit_evidence", 0),
        },
        "ontology_summary": {
            "objects": d["ontology"].get("object_count", 0),
            "links": d["ontology"].get("link_count", 0),
        },
        "benchmark_summary": {
            "universal": d["universal_benchmark"].get("case_count", 0),
            "business": d["business_benchmarks"].get("case_count", 0),
            "creative": d["creative_benchmarks"].get("case_count", 0),
            "government": d["government_benchmarks"].get("case_count", 0),
            "manufacturing": d["manufacturing"].get("benchmark_case_count", 0),
            "parallel_gap_workers": d["benchmark_gap_registry"].get("benchmark_case_count", 0),
            "value_candidates": d["value_discovery"].get("candidate_count", 0),
        },
        "verification_summary": d["verification"].get("totals", {}),
        "verification_scope": d["verification"].get("scope"),
        "truth_boundary": program["truth_rule"],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Full System Operational Certification", "",
        f"Status: **{status}**",
        f"Core operationally certified: **{core}**",
        f"Fully operational + connected claim allowed: **{payload['fully_operational_and_connected_claim_allowed']}**",
        "", "## Evidence", "",
    ]
    lines += [f"- {name}: {'PASS' if passed else 'FAIL'}" for name, passed in checks.items()]
    lines += [
        "",
        f"- Runtime connections verified: {payload['connection_summary']['runtime_verified']}/{payload['connection_summary']['declared']}",
        f"- Runtime connections unverified: {payload['connection_summary']['unverified']}",
        f"- CI production-mode smoke passed: {payload['runtime_summary']['ci_core_smoke_passed']}",
        f"- Live production smoke passed: {payload['runtime_summary']['live_smoke_passed']}",
        f"- Live application ready: {payload['runtime_summary']['application_ready']}",
        f"- Sandbox overlays: {payload['sandbox_summary']['overlays']}",
        f"- Universal/business/creative/government/manufacturing cases: {payload['benchmark_summary']['universal']}/{payload['benchmark_summary']['business']}/{payload['benchmark_summary']['creative']}/{payload['benchmark_summary']['government']}/{payload['benchmark_summary']['manufacturing']}",
        f"- Parallel benchmark gap workers: {payload['benchmark_summary']['parallel_gap_workers']}",
        f"- Continuous value candidates: {payload['benchmark_summary']['value_candidates']}",
    ]
    if blockers:
        lines += ["", "## Blockers", ""] + [f"- {blocker}" for blocker in sorted(set(blockers))]
    lines += [
        "",
        "> The isolated CI production-mode smoke is not a live production probe. Live production evidence must be an explicit, read-only, commit-bound probe. External integrations require authorized runtime evidence.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = {
        "status": status,
        "core_operational_certified": core,
        "connection_summary": payload["connection_summary"],
        "runtime_summary": payload["runtime_summary"],
        "blockers": sorted(set(blockers)),
    }
    print(json.dumps(summary, indent=2))
    return 0 if core else 1


if __name__ == "__main__":
    raise SystemExit(main())
