"""Read-only MasterBot role-assignment resolver with fail-closed execution checks."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "config/generated/masterbot-role-assignments.json"
REQUIRED_ROLES = {"AI_LEAD", "ROBOT_LEAD", "HUMAN_LEAD", "COLLABORATIVE"}


class RoleAssignmentError(ValueError):
    pass


def validate_assignment_registry(payload: dict[str, Any]) -> None:
    if payload.get("schema") != "dreamco.masterbot_role_assignments.v1":
        raise RoleAssignmentError("unsupported MasterBot role assignment schema")
    rows = payload.get("assignments")
    if not isinstance(rows, list) or len(rows) != 260:
        raise RoleAssignmentError("role assignment registry must contain exactly 260 assignments")
    if any(not isinstance(row, dict) for row in rows):
        raise RoleAssignmentError("every role assignment must be an object")
    ids = [row.get("assignment_id") for row in rows]
    if any(not isinstance(value, str) or not value.strip() for value in ids) or len(set(ids)) != 260:
        raise RoleAssignmentError("role assignment IDs must be 260 unique non-empty strings")
    by_masterbot: dict[int, set[str]] = {}
    model_ids_by_masterbot: dict[int, str] = {}
    names_by_masterbot: dict[int, str] = {}
    versions_by_masterbot: dict[int, str] = {}
    mappings_by_masterbot: dict[int, dict[str, Any]] = {}
    trained_masterbots: set[int] = set()
    shared_masterbots: set[int] = set()
    for row in rows:
        mid, role = row.get("masterbot_id"), row.get("role_id")
        if not isinstance(row.get("mapping"), dict):
            raise RoleAssignmentError("assignment mapping must be an object")
        if isinstance(mid, bool) or not isinstance(mid, int) or not 1 <= mid <= 65:
            raise RoleAssignmentError("assignment contains invalid MasterBot identity")
        if role not in REQUIRED_ROLES:
            raise RoleAssignmentError("assignment contains unsupported role")
        model_id, name, version = row.get("masterbot_model_id"), row.get("masterbot_name"), row.get("role_contract_version")
        if not isinstance(model_id, str) or not model_id.strip():
            raise RoleAssignmentError("assignment requires a non-empty model identity")
        if not isinstance(name, str) or not name.strip():
            raise RoleAssignmentError("assignment requires a non-empty MasterBot name")
        if not isinstance(version, str) or not version.strip():
            raise RoleAssignmentError("assignment requires a role contract version")
        if mid in model_ids_by_masterbot and model_ids_by_masterbot[mid] != model_id:
            raise RoleAssignmentError("one MasterBot cannot map to multiple model identities")
        if mid in names_by_masterbot and names_by_masterbot[mid] != name:
            raise RoleAssignmentError("one MasterBot cannot map to multiple names")
        if mid in versions_by_masterbot and versions_by_masterbot[mid] != version:
            raise RoleAssignmentError("one MasterBot cannot map to multiple role contract versions")
        model_ids_by_masterbot[mid], names_by_masterbot[mid], versions_by_masterbot[mid] = model_id, name, version
        status = row.get("model_status")
        if not isinstance(status, str) or not status.strip():
            raise RoleAssignmentError("assignment requires an explicit model lifecycle status")
        if row.get("model_status") == "TRAINED":
            trained_masterbots.add(mid)
        mapping = row["mapping"]
        if mid in mappings_by_masterbot and mappings_by_masterbot[mid] != mapping:
            raise RoleAssignmentError("all four roles for a MasterBot must share one canonical mapping")
        collaborators = mapping.get("collaborator_domain_ids", [])
        if not isinstance(collaborators, list) or any(not isinstance(x, str) or not x.strip() for x in collaborators):
            raise RoleAssignmentError("collaborator domain IDs must be non-empty strings")
        if len(set(collaborators)) != len(collaborators):
            raise RoleAssignmentError("collaborator domain IDs must be unique within an assignment")
        if mapping.get("shared_platform_service") is True:
            shared_masterbots.add(mid)
        if not isinstance(mapping.get("shared_platform_service"), bool) or not isinstance(mapping.get("available_to_all_domain_divisions"), bool):
            raise RoleAssignmentError("shared-platform mapping flags must be booleans")
        if mapping["available_to_all_domain_divisions"] is not mapping["shared_platform_service"]:
            raise RoleAssignmentError("shared-platform availability must match the mapping classification")
        primary = mapping.get("primary_domain_id")
        if primary is not None and (not isinstance(primary, str) or not primary.strip()):
            raise RoleAssignmentError("primary domain ID must be a non-empty string or null")
        mappings_by_masterbot[mid] = mapping
        by_masterbot.setdefault(mid, set()).add(role)
        if row.get("runtime_dispatch_enabled") is not False or row.get("sandbox_execution_enabled") is not False:
            raise RoleAssignmentError("registry-only role assignments cannot enable runtime or sandbox execution")
        if row.get("model_status") != "TRAINED" and row.get("execution_status") != "BLOCKED_MODEL_NOT_TRAINED":
            raise RoleAssignmentError("untrained MasterBot role assignment must remain blocked")
        if row.get("model_status") == "TRAINED" and row.get("execution_status") != "BLOCKED_RUNTIME_AND_SANDBOX_EVIDENCE_MISSING":
            raise RoleAssignmentError("trained model assignments must remain blocked until runtime and sandbox evidence pass")
    if set(by_masterbot) != set(range(1, 66)) or any(roles != REQUIRED_ROLES for roles in by_masterbot.values()):
        raise RoleAssignmentError("every MasterBot must have exactly one assignment for each of the four roles")
    if len(set(model_ids_by_masterbot.values())) != 65:
        raise RoleAssignmentError("each canonical MasterBot must own an independent model identity")
    canonical_mappings = list(mappings_by_masterbot.values())
    primary_ids = [m["primary_domain_id"] for m in canonical_mappings if m.get("primary_domain_id")]
    collaborator_ids = [item for m in canonical_mappings for item in m.get("collaborator_domain_ids", [])]
    if len(primary_ids) != 45 or len(set(primary_ids)) != 45:
        raise RoleAssignmentError("canonical assignments must preserve 45 unique primary domain mappings")
    if len(collaborator_ids) != 10 or len(set(collaborator_ids)) != 10:
        raise RoleAssignmentError("canonical assignments must preserve 10 unique collaborator mappings")
    if len(shared_masterbots) != 20:
        raise RoleAssignmentError("canonical assignments must preserve 20 shared-platform MasterBots")
    summary = payload.get("summary")
    expected_counts = {role: 65 for role in REQUIRED_ROLES}
    if not isinstance(summary, dict):
        raise RoleAssignmentError("role assignment summary is required")
    if (summary.get("masterbot_identities"), summary.get("role_contracts"),
        summary.get("role_assignments"), summary.get("assignments_per_masterbot")) != (65, 4, 260, 4):
        raise RoleAssignmentError("role assignment summary does not match the 65-by-4 registry")
    if summary.get("role_counts") != expected_counts:
        raise RoleAssignmentError("role assignment summary role counts do not match the assignments")
    if summary.get("trained_masterbots") != len(trained_masterbots):
        raise RoleAssignmentError("trained MasterBot summary does not match row evidence")
    if summary.get("shared_platform_masterbots") != len(shared_masterbots):
        raise RoleAssignmentError("shared-platform MasterBot summary does not match assignment rows")
    if summary.get("runtime_dispatch_enabled") != 0 or summary.get("sandbox_execution_enabled") != 0:
        raise RoleAssignmentError("registry-only role assignments must report zero execution permissions")


def load_role_assignment_registry(path: Path = DEFAULT_PATH) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate_assignment_registry(payload)
    return payload


def list_masterbot_roles(masterbot_id: int, path: Path = DEFAULT_PATH) -> list[dict[str, Any]]:
    if isinstance(masterbot_id, bool) or not isinstance(masterbot_id, int) or not 1 <= masterbot_id <= 65:
        raise ValueError("masterbot_id must be between 1 and 65")
    payload = load_role_assignment_registry(path)
    return [row for row in payload["assignments"] if row["masterbot_id"] == masterbot_id]


def resolve_role_assignment(assignment_id: str, *, require_execution: bool = False,
                            path: Path = DEFAULT_PATH) -> dict[str, Any]:
    if not isinstance(assignment_id, str) or not assignment_id.strip():
        raise ValueError("assignment_id must be a non-empty string")
    payload = load_role_assignment_registry(path)
    row = next((x for x in payload["assignments"] if x["assignment_id"] == assignment_id), None)
    if row is None:
        raise KeyError(assignment_id)
    if require_execution and (
        row.get("execution_status") != "READY"
        or row.get("runtime_dispatch_enabled") is not True
        or row.get("sandbox_execution_enabled") is not True
    ):
        raise PermissionError("MasterBot role assignment is configured but execution is blocked pending training, runtime, sandbox, and human-approval evidence")
    return row
