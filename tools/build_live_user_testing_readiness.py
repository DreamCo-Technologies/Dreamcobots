#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/live-user-testing-readiness.json").read_text())
CERT = ROOT / "config/generated/full-system-operational-certification.json"
SANDBOX = ROOT / "config/generated/maximum-sandbox-matrix.json"
SANDBOX_RUNTIME = ROOT / "config/generated/maximum-sandbox-runtime-audit.json"
SMOKE = ROOT / "config/generated/production-runtime-smoke.json"
TRUST = ROOT / "config/generated/trusted-code-delivery-audit.json"
OUT = ROOT / "config/generated/live-user-testing-readiness.json"


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def build_readiness_payload(cert, sandbox, sandbox_runtime, smoke, trust, config):
    """Keep internal sandbox readiness distinct from live-user/production readiness."""
    checks = {
        "core_certification": cert.get("core_operational_certified") is True,
        "code_trust": not trust.get("release_blockers", ["missing"]),
        "maximum_sandbox_generated": (
            sandbox.get("worker_count", 0) > 0
            and sandbox.get("minimum_test_dimensions_per_applicable_case", 0) >= 10
        ),
        "production_runtime_smoke": cert.get("checks", {}).get("production_runtime_smoke") is True,
        "speed_accuracy": cert.get("checks", {}).get("speed_accuracy") is True,
        "bot_accounting": cert.get("checks", {}).get("bot_accounting") is True,
    }
    blockers = [name for name, passed in checks.items() if not passed]
    sandbox_checks = {
        "production_verification": cert.get("checks", {}).get("production_verification") is True,
        "code_trust": checks["code_trust"],
        "maximum_sandbox_generated": checks["maximum_sandbox_generated"],
        "canonical_sandbox_runtime_evidence": (
            sandbox_runtime.get("all_canonical_workers_have_runtime_evidence") is True
            and sandbox_runtime.get("canonical_worker_runtime_coverage_percent", 0) >= 100
        ),
        "runtime_routes_and_database_smoke": (
            smoke.get("passed") is True
            and smoke.get("route_runtime_initialized") is True
            and smoke.get("database_healthy") is True
        ),
        "speed_accuracy": checks["speed_accuracy"],
        "bot_accounting": checks["bot_accounting"],
    }
    sandbox_blockers = [name for name, passed in sandbox_checks.items() if not passed]
    sandbox_ready = not sandbox_blockers
    stage = "owner_pilot" if not blockers else "internal_only"
    return {
        "schema": "dreamco.live_user_testing_readiness.generated.v2",
        "ready": not blockers,
        "recommended_stage": stage,
        "checks": checks,
        "blockers": blockers,
        "sandbox": {
            "ready": sandbox_ready,
            "recommended_stage": "internal_only" if sandbox_ready else "blocked",
            "max_users": 0,
            "purpose": "engineering/sandbox",
            "checks": sandbox_checks,
            "blockers": sandbox_blockers,
            "runtime_smoke": {
                "route_runtime_initialized": smoke.get("route_runtime_initialized") is True,
                "database_healthy": smoke.get("database_healthy") is True,
                "application_ready": smoke.get("application_ready") is True,
                "external_configuration": smoke.get("external_configuration", {}),
            },
            "truth_boundary": (
                "Sandbox readiness covers repository-controlled tests, canonical sandbox evidence, "
                "route registration, and database health. It does not authorize live users, "
                "external provider actions, or production deployment."
            ),
        },
        "rollout_stages": config["rollout_stages"],
        "success_metrics": config["success_metrics"],
        "automatic_pause_conditions": config["automatic_pause_conditions"],
        "truth_boundary": config["truth_rule"],
    }


def main() -> int:
    cert = load(CERT)
    sandbox = load(SANDBOX)
    sandbox_runtime = load(SANDBOX_RUNTIME)
    smoke = load(SMOKE)
    trust = load(TRUST)
    payload = build_readiness_payload(cert, sandbox, sandbox_runtime, smoke, trust, CFG)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({
        "ok": payload["ready"],
        "stage": payload["recommended_stage"],
        "sandbox_ready": payload["sandbox"]["ready"],
        "sandbox_blockers": payload["sandbox"]["blockers"],
        "blockers": payload["blockers"],
        "output": str(OUT.relative_to(ROOT)),
    }, indent=2))
    return 0 if payload["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
