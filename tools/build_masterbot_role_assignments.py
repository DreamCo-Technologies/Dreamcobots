#!/usr/bin/env python3
"""Build 260 role-agent assignments for the 65 canonical MasterBot identities."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
MODELS = ROOT / "config/model-fleet-120-registry.json"
CROSSWALK = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
CONTRACTS = ROOT / "config/masterbot-role-contracts.json"
OUTPUT = ROOT / "config/generated/masterbot-role-assignments.json"
REPORT = ROOT / "reports/MASTERBOT_ROLE_ASSIGNMENT_STATUS.md"


def build_assignments(registry: dict[str, Any], models: dict[str, Any],
                      crosswalk: dict[str, Any], contracts: dict[str, Any]) -> dict[str, Any]:
    divisions, roles = registry.get("divisions", []), contracts.get("roles", [])
    model_rows, cross_rows = models.get("masterbot_models", []), crosswalk.get("masterbots", [])
    if registry.get("canonical_count") != 65 or len(divisions) != 65:
        raise ValueError("exactly 65 canonical MasterBot identities are required")
    required_roles = {"AI_LEAD", "ROBOT_LEAD", "HUMAN_LEAD", "COLLABORATIVE"}
    if len(roles) != 4 or {x.get("role_id") for x in roles} != required_roles:
        raise ValueError("exactly four unique role contracts are required")
    model_by_id = {x.get("masterbot_id"): x for x in model_rows}
    cross_by_id = {x.get("masterbot_id"): x for x in cross_rows}
    cross_counts = crosswalk.get("counts", {})
    if len(model_by_id) != 65 or len(cross_by_id) != 65:
        raise ValueError("model registry and crosswalk must each cover all 65 MasterBots")
    expected_cross_counts = {"masterbots": 65, "domain_divisions": 55,
        "approved_primary_domain_mappings": 45, "approved_collaborator_mappings": 10,
        "approved_shared_platform_services": 20, "unresolved_masterbots": 0,
        "unresolved_domain_divisions": 0}
    if any(cross_counts.get(key) != value for key, value in expected_cross_counts.items()):
        raise ValueError("role assignment builder requires the approved 65/55/45/10/20 zero-unresolved crosswalk")
    if sum(x.get("shared_platform_service") is True for x in cross_rows) != 20:
        raise ValueError("exactly 20 shared-platform MasterBots must be included")
    model_ids = [x.get("model_id") for x in model_rows]
    if len(set(model_ids)) != 65 or any(not isinstance(x, str) or not x for x in model_ids):
        raise ValueError("65 unique MasterBot model IDs are required")
    assignments = []
    for division in sorted(divisions, key=lambda x: x["id"]):
        mid, name = division["id"], division["name"]
        model, mapping = model_by_id.get(mid), cross_by_id.get(mid)
        if not model or not mapping or mapping.get("masterbot_name") != name:
            raise ValueError("MasterBot identity/model/crosswalk mismatch: " + str(mid))
        for role in roles:
            status = model.get("model_status", "MISSING")
            assignments.append({
                "assignment_id": "MASTERBOT-" + str(mid).zfill(3) + "::" + role["role_id"],
                "masterbot_id": mid, "masterbot_name": name,
                "masterbot_model_id": model["model_id"], "model_status": status,
                "role_id": role["role_id"], "role_contract_version": contracts["version"],
                "mapping": {
                    "primary_domain_id": mapping.get("primary_domain_id"),
                    "collaborator_domain_ids": mapping.get("collaborator_domain_ids", []),
                    "shared_platform_service": mapping.get("shared_platform_service") is True,
                    "available_to_all_domain_divisions": mapping.get("available_to_all_domain_divisions") is True,
                },
                "execution_status": "BLOCKED_MODEL_NOT_TRAINED" if status != "TRAINED" else "BLOCKED_RUNTIME_AND_SANDBOX_EVIDENCE_MISSING",
                "runtime_dispatch_enabled": False, "sandbox_execution_enabled": False,
            })
    counts = {role["role_id"]: sum(x["role_id"] == role["role_id"] for x in assignments) for role in roles}
    return {
        "schema": "dreamco.masterbot_role_assignments.v1",
        "status": "ASSIGNMENTS_CONFIGURED_EXECUTION_BLOCKED",
        "generated_from": {"masterbot_registry": "config/masterbot-65-registry.json",
            "crosswalk": "config/generated/masterbot-55-domain-crosswalk.json",
            "model_registry": "config/model-fleet-120-registry.json",
            "role_contracts": "config/masterbot-role-contracts.json"},
        "summary": {"masterbot_identities": len(divisions), "role_contracts": len(roles),
            "role_assignments": len(assignments), "assignments_per_masterbot": len(roles),
            "role_counts": counts,
            "shared_platform_masterbots": sum(x.get("shared_platform_service") is True for x in cross_rows),
            "trained_masterbots": sum(x.get("model_status") == "TRAINED" for x in model_rows),
            "runtime_dispatch_enabled": sum(x["runtime_dispatch_enabled"] for x in assignments),
            "sandbox_execution_enabled": sum(x["sandbox_execution_enabled"] for x in assignments)},
        "policy": {"role_assignment_scope": "65 canonical MasterBot identities, including 20 shared-platform services",
            "assignments_per_masterbot": 4, "role_ids": [x["role_id"] for x in roles],
            "execution_blocked_until": ["model_status=TRAINED with independent full-weight evidence",
                "verified runtime and sandbox evidence", "owner-approved permissions and human approval"],
            "never_enable_dispatch_from_registry_alone": True},
        "assignments": assignments,
    }


def render_report(payload: dict[str, Any]) -> str:
    s = payload["summary"]
    lines = ["# MasterBot Four-Role Assignment Status", "",
        "- Structural status: " + payload["status"],
        "- Canonical MasterBot identities: " + str(s["masterbot_identities"]),
        "- Role contracts: " + str(s["role_contracts"]),
        "- Configured role assignments: " + str(s["role_assignments"]),
        "- Assignments per MasterBot: " + str(s["assignments_per_masterbot"]),
        "- Shared-platform MasterBots included: " + str(s["shared_platform_masterbots"]),
        "- Trained MasterBots: " + str(s["trained_masterbots"]),
        "- Runtime dispatch enabled: " + str(s["runtime_dispatch_enabled"]),
        "- Sandbox execution enabled: " + str(s["sandbox_execution_enabled"]), "",
        "| Role | Assignments |", "|---|---:|"]
    for role, count in sorted(s["role_counts"].items()):
        lines.append("| " + role + " | " + str(count) + " |")
    lines.extend(["", "All 260 assignments are distinct role-agent slots bound to the existing 65 independent MasterBot model identities. The four roles do not create 260 new model identities or alter the 65+55 training fleet.", "",
        "Execution is intentionally blocked: all current MasterBot models remain SPECIFIED_NOT_TRAINED, and runtime dispatch and sandbox execution are disabled. These records are configured assignments, not evidence of trained agents or production-ready behavior.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build_assignments(json.loads(REGISTRY.read_text(encoding="utf-8")),
        json.loads(MODELS.read_text(encoding="utf-8")),
        json.loads(CROSSWALK.read_text(encoding="utf-8")),
        json.loads(CONTRACTS.read_text(encoding="utf-8")))
    outputs = {OUTPUT: json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
        REPORT: render_report(payload)}
    stale = []
    for path, content in outputs.items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(path.relative_to(ROOT).as_posix())
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if stale:
        raise SystemExit("stale MasterBot role assignment outputs: " + ", ".join(stale))
    print(json.dumps({"status": payload["status"], **payload["summary"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
