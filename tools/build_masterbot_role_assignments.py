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
    if not isinstance(divisions, list) or any(not isinstance(row, dict) for row in divisions):
        raise ValueError("MasterBot division registry rows must be objects")
    division_ids = [row.get("id") for row in divisions]
    division_names = [row.get("name") for row in divisions]
    if any(isinstance(value, bool) or not isinstance(value, int) for value in division_ids):
        raise ValueError("MasterBot IDs must be integers")
    if registry.get("canonical_count") != 65 or len(division_ids) != 65 or set(division_ids) != set(range(1, 66)):
        raise ValueError("exactly the 65 unique canonical MasterBot IDs are required")
    if any(not isinstance(name, str) or not name.strip() for name in division_names) or len(set(division_names)) != 65:
        raise ValueError("all 65 MasterBot names must be non-empty and unique")
    required_roles = {"AI_LEAD", "ROBOT_LEAD", "HUMAN_LEAD", "COLLABORATIVE"}
    if not isinstance(roles, list) or len(roles) != 4 or any(not isinstance(row, dict) for row in roles):
        raise ValueError("exactly four role contract objects are required")
    if any(not isinstance(x.get("role_id"), str) for x in roles):
        raise ValueError("role IDs must be strings")
    if {x.get("role_id") for x in roles} != required_roles or not isinstance(contracts.get("version"), str) or not contracts["version"].strip():
        raise ValueError("exactly four unique role contracts and a version are required")
    if not isinstance(model_rows, list) or len(model_rows) != 65 or any(not isinstance(row, dict) for row in model_rows):
        raise ValueError("model registry must contain exactly 65 object rows")
    if not isinstance(cross_rows, list) or len(cross_rows) != 65 or any(not isinstance(row, dict) for row in cross_rows):
        raise ValueError("crosswalk must contain exactly 65 object rows")
    if any(isinstance(row.get("masterbot_id"), bool) or not isinstance(row.get("masterbot_id"), int) for row in model_rows + cross_rows):
        raise ValueError("model and crosswalk MasterBot IDs must be integers")
    model_by_id = {x.get("masterbot_id"): x for x in model_rows}
    cross_by_id = {x.get("masterbot_id"): x for x in cross_rows}
    if len(model_by_id) != 65 or set(model_by_id) != set(range(1, 66)):
        raise ValueError("model registry must contain each MasterBot ID exactly once")
    if len(cross_by_id) != 65 or set(cross_by_id) != set(range(1, 66)):
        raise ValueError("crosswalk must contain each MasterBot ID exactly once")
    model_ids = [row.get("model_id") for row in model_rows]
    if any(not isinstance(value, str) or not value.strip() for value in model_ids) or len(set(model_ids)) != 65:
        raise ValueError("65 unique non-empty MasterBot model IDs are required")
    division_by_id = {row["id"]: row for row in divisions}
    for model in model_rows:
        mid = model["masterbot_id"]
        if model.get("masterbot_name") != division_by_id[mid]["name"]:
            raise ValueError("MasterBot model name does not match the canonical division registry")
        status = model.get("model_status")
        if not isinstance(status, str) or not status.strip():
            raise ValueError("every MasterBot model must have an explicit lifecycle status")
    cross_counts = crosswalk.get("counts", {})
    expected_cross_counts = {"masterbots": 65, "domain_divisions": 55,
        "approved_primary_domain_mappings": 45, "approved_collaborator_mappings": 10,
        "approved_shared_platform_services": 20, "unresolved_masterbots": 0,
        "unresolved_domain_divisions": 0}
    if any(cross_counts.get(key) != value for key, value in expected_cross_counts.items()):
        raise ValueError("role assignment builder requires the approved 65/55/45/10/20 zero-unresolved crosswalk")
    primary_mappings = sum(bool(row.get("primary_domain_id")) for row in cross_rows)
    collaborator_mappings = sum(len(row.get("collaborator_domain_ids", [])) for row in cross_rows
                                 if isinstance(row.get("collaborator_domain_ids", []), list))
    shared_services = sum(row.get("shared_platform_service") is True for row in cross_rows)
    if (primary_mappings, collaborator_mappings, shared_services) != (45, 10, 20):
        raise ValueError("crosswalk rows must prove 45 primary, 10 collaborator, and 20 shared-platform mappings")
    if any(row.get("review_required") is not False for row in cross_rows):
        raise ValueError("all 65 crosswalk rows must be approved and not review-required")
    primary_domain_ids = []
    collaborator_domain_ids = []
    for row in cross_rows:
        primary = row.get("primary_domain_id")
        shared = row.get("shared_platform_service") is True
        available = row.get("available_to_all_domain_divisions")
        if available is not shared:
            raise ValueError("shared-platform availability must match the shared-service classification")
        if primary:
            if row.get("mapping_status") != "approved_primary_domain_owner" or shared:
                raise ValueError("primary domain mappings must carry the approved primary-owner status")
            if not isinstance(primary, str) or not primary.strip():
                raise ValueError("primary domain IDs must be non-empty strings")
            primary_domain_ids.append(primary)
        elif shared:
            if row.get("mapping_status") != "approved_shared_platform_service":
                raise ValueError("shared services must carry the approved shared-platform status")
        else:
            raise ValueError("every MasterBot must have an approved primary-domain or shared-platform mapping")
        collaborator_domain_ids.extend(row.get("collaborator_domain_ids", []))
    if len(set(primary_domain_ids)) != 45:
        raise ValueError("45 primary domain mappings must point to 45 unique domains")
    if len(set(collaborator_domain_ids)) != 10:
        raise ValueError("10 collaborator mappings must point to 10 unique domains")
    if any(not isinstance(row.get("collaborator_domain_ids", []), list)
           or any(not isinstance(item, str) or not item for item in row.get("collaborator_domain_ids", []))
           for row in cross_rows):
        raise ValueError("collaborator mappings must be arrays of non-empty domain IDs")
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
