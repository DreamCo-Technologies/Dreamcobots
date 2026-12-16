"""Validate learning paths against the owner-approved 65/55 MasterBot crosswalk."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATHS = ROOT / "config/buddy-division-masterbot-learning-paths.json"
REGISTRY = ROOT / "config/masterbot-65-registry.json"
CROSSWALK = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
CONTRACT = ROOT / "shared/division-production-contract.ts"

STAGE_IDS = [
    "mission_and_boundaries",
    "domain_fundamentals",
    "tools_and_software",
    "professional_workflows",
    "specialist_capabilities",
    "benchmark_and_transfer",
    "instructor_and_improvement",
]


def _same_fields(actual: dict, expected: dict, label: str, errors: list[str]) -> None:
    if not isinstance(actual, dict):
        errors.append(f"{label}: mapping record is missing")
        return
    for key, value in expected.items():
        if actual.get(key) != value:
            errors.append(f"{label}: {key} does not match the approved crosswalk")


def validate(paths, registry, crosswalk, contract_text):
    errors = []
    if paths.get("schema") != "dreamco.division_masterbot_ordered_learning_paths.v1":
        errors.append("unsupported learning path schema")

    divisions = paths.get("divisions", [])
    lanes = paths.get("masterbot_lanes", [])
    canonical_masterbots = registry.get("divisions", [])

    block_start = contract_text.find("export const DIVISION_DOMAIN_PROFILES")
    block_end = contract_text.find("\n};", block_start)
    if block_start < 0 or block_end < 0:
        errors.append("canonical division domain profiles missing")
        expected_names = set()
    else:
        import re
        expected_names = set(
            re.findall(r"^  ([A-Za-z0-9_]+): \{", contract_text[block_start:block_end], re.M)
        )

    actual_names = {row.get("division_name") for row in divisions if isinstance(row, dict)}
    if actual_names != expected_names:
        errors.append(
            f"division coverage mismatch: missing={sorted(expected_names-actual_names)}, "
            f"extra={sorted(actual_names-expected_names)}"
        )

    expected_ids = {row.get("id") for row in canonical_masterbots}
    actual_ids = [row.get("masterbot_id") for row in lanes if isinstance(row, dict)]
    if len(actual_ids) != len(lanes) or len(actual_ids) != len(set(actual_ids)):
        errors.append("MasterBot lane IDs must be present and unique")
    if set(actual_ids) != expected_ids:
        errors.append("MasterBot lane coverage does not match canonical registry")

    stage_ids = [row.get("id") for row in paths.get("stage_template", [])]
    if stage_ids != STAGE_IDS:
        errors.append("ordered stage template is missing or out of order")

    if crosswalk.get("status") != "owner_approved_github_identity_attested":
        errors.append("canonical MasterBot/domain crosswalk is not owner-approved")
    crosswalk_domains = crosswalk.get("domains", [])
    crosswalk_masterbots = crosswalk.get("masterbots", [])
    domain_by_id = {row.get("domain_id"): row for row in crosswalk_domains if isinstance(row, dict)}
    masterbot_by_id = {row.get("masterbot_id"): row for row in crosswalk_masterbots if isinstance(row, dict)}

    counts = crosswalk.get("counts", {})
    expected_counts = {
        "masterbots": len(crosswalk_masterbots),
        "domain_divisions": len(crosswalk_domains),
        "approved_primary_domain_mappings": sum(
            row.get("mapping_status") == "approved_exact_name_match" for row in crosswalk_domains
        ),
        "approved_collaborator_mappings": sum(
            row.get("mapping_status") == "approved_collaborator_mapping" for row in crosswalk_domains
        ),
        "approved_shared_platform_services": sum(
            row.get("mapping_status") == "approved_shared_platform_service" for row in crosswalk_masterbots
        ),
        "domains_without_primary_owner": sum(
            not row.get("masterbot_id") and bool(row.get("collaborator_masterbot_ids"))
            for row in crosswalk_domains
        ),
        "unresolved_domain_divisions": sum(bool(row.get("review_required")) for row in crosswalk_domains),
        "unresolved_masterbots": sum(bool(row.get("review_required")) for row in crosswalk_masterbots),
    }
    for key, value in expected_counts.items():
        if counts.get(key) != value:
            errors.append(f"crosswalk count {key} does not match its records")
    if expected_counts["unresolved_domain_divisions"] or expected_counts["unresolved_masterbots"]:
        errors.append("approved crosswalk contains unresolved mappings")

    if paths.get("crosswalk_ref") != "config/generated/masterbot-55-domain-crosswalk.json":
        errors.append("learning paths must identify the canonical 55-domain crosswalk")
    if paths.get("crosswalk_status") != crosswalk.get("status"):
        errors.append("learning path crosswalk status is stale")
    if paths.get("crosswalk_counts") != counts:
        errors.append("learning path crosswalk counts are stale")
    if paths.get("approval_record_ref") != "config/review/division-owner-conversation-approval.json":
        errors.append("learning paths must retain the owner approval record reference")

    for row in divisions:
        if not row.get("purpose") or not row.get("outcome") or not row.get("boundary") or not row.get("focus_areas"):
            errors.append(f"{row.get('division_name')}: canonical profile details missing")
        domain = domain_by_id.get(row.get("division_id"))
        if domain is None:
            errors.append(f"{row.get('division_name')}: missing crosswalk domain record")
            continue
        expected_mapping = {
            "primary_masterbot_id": domain.get("masterbot_id"),
            "primary_masterbot_name": domain.get("masterbot_name"),
            "status": domain.get("mapping_status"),
            "collaborator_masterbot_ids": domain.get("collaborator_masterbot_ids", []),
            "collaborator_masterbot_names": domain.get("collaborator_masterbot_names", []),
            "related_primary_domain": domain.get("related_primary_domain"),
            "review_required": domain.get("review_required"),
            "owner_approval": domain.get("owner_approval"),
        }
        _same_fields(row.get("masterbot_mapping"), expected_mapping, row.get("division_name", "domain"), errors)

    for row in lanes:
        crosswalk_row = masterbot_by_id.get(row.get("masterbot_id"))
        if crosswalk_row is None:
            errors.append(f"{row.get('masterbot_name')}: missing crosswalk MasterBot record")
            continue
        expected_mapping = {
            "domain_id": crosswalk_row.get("primary_domain_id"),
            "domain_name": crosswalk_row.get("primary_domain_name"),
            "status": crosswalk_row.get("mapping_status"),
            "review_required": crosswalk_row.get("review_required"),
            "owner_approval": crosswalk_row.get("owner_approval"),
            "collaborator_domain_ids": crosswalk_row.get("collaborator_domain_ids", []),
            "shared_platform_service": crosswalk_row.get("shared_platform_service"),
            "available_to_all_domain_divisions": crosswalk_row.get("available_to_all_domain_divisions"),
        }
        _same_fields(row.get("division_mapping"), expected_mapping, row.get("masterbot_name", "MasterBot"), errors)
        if row.get("mapping_truth") != crosswalk.get("status"):
            errors.append(f"{row.get('masterbot_name')}: mapping truth does not match crosswalk approval")

    policy = paths.get("ownership_policy", {})
    if policy.get("exact_name_match_is_proposal_only") is not True:
        errors.append("unapproved exact-name matches must remain proposals")
    if policy.get("explicit_owner_approval_overrides_proposal_only") is not True:
        errors.append("explicit owner approval must be distinguished from an inferred exact-name match")
    if policy.get("approved_crosswalk_required") is not True:
        errors.append("learning-path mappings must be bound to the approved crosswalk")
    if policy.get("owner_approval_required_before_privileged_routing") is not True:
        errors.append("mapping approval must not bypass privileged-routing approval")
    if policy.get("unresolved_mappings_remain_unresolved") is not True:
        errors.append("unresolved mappings must remain unresolved")

    return errors


def main():
    paths = json.loads(PATHS.read_text(encoding="utf-8"))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    crosswalk = json.loads(CROSSWALK.read_text(encoding="utf-8"))
    errors = validate(paths, registry, crosswalk, CONTRACT.read_text(encoding="utf-8"))
    print(json.dumps({
        "status": "invalid" if errors else "valid",
        "errors": errors,
        "division_count": len(paths.get("divisions", [])),
        "masterbot_lane_count": len(paths.get("masterbot_lanes", [])),
        "crosswalk_counts": crosswalk.get("counts", {}),
    }, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
