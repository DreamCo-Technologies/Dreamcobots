"""Resolve owner-approved domain routes without granting execution authority."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DOMAINS = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
BOTS = ROOT / "config/masterbot-65-registry.json"
TEAMMATES = ROOT / "config/teammate-masterbot-crosswalk.json"


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _key(value: Any) -> str:
    return "".join(char.lower() for char in str(value or "") if char.isalnum())


def _valid_owner_approval(row: dict[str, Any] | None) -> bool:
    approval = (row or {}).get("owner_approval")
    return bool(
        isinstance(approval, dict)
        and approval.get("approval_record_id")
        and approval.get("approver_github_login")
        and approval.get("approver_github_user_id")
        and approval.get("repository") == "DreamCo-Technologies/Dreamcobots"
        and approval.get("repository_permission") == "admin"
        and approval.get("verification_method") == "authenticated_github_account_and_repository_permission_lookup"
        and approval.get("verified_on")
        and approval.get("cryptographic_signature") == "not_present"
    )


@lru_cache(maxsize=1)
def _domain_index() -> dict[str, dict[str, Any]]:
    payload = _load(DOMAINS)
    index: dict[str, dict[str, Any]] = {}
    for row in payload.get("domains", []):
        index[_key(row.get("domain_name"))] = row
        index[_key(row.get("domain_id"))] = row
    return index


@lru_cache(maxsize=1)
def _masterbot_index() -> dict[int, str]:
    payload = _load(BOTS)
    return {int(row["id"]): str(row["name"]) for row in payload.get("divisions", [])}


@lru_cache(maxsize=1)
def _masterbot_crosswalk_index() -> dict[int, dict[str, Any]]:
    payload = _load(DOMAINS)
    return {int(row["masterbot_id"]): row for row in payload.get("masterbots", [])}


@lru_cache(maxsize=1)
def _teammate_index() -> dict[str, dict[str, Any]]:
    payload = _load(TEAMMATES)
    rows = payload.get("teammates", payload if isinstance(payload, list) else [])
    return {str(row.get("teammate_id") or row.get("name")): row for row in rows}


def _shared_platform_ids() -> list[int]:
    return sorted(
        ident for ident, row in _masterbot_crosswalk_index().items()
        if row.get("mapping_status") == "approved_shared_platform_service" and _valid_owner_approval(row)
    )


def resolve_route(manifest: dict[str, Any], supplied_primary_id: int | None = None) -> dict[str, Any]:
    """Resolve structural ownership; runtime, training, and privileged execution stay disabled."""
    portfolio_name = str(
        manifest.get("portfolio_name") or manifest.get("division_name") or manifest.get("division") or manifest.get("name") or ""
    )
    owner = str(manifest.get("primary_domain_owner") or manifest.get("owner") or portfolio_name)
    is_dream3d = bool(manifest.get("is_dream3d") or "Dream3D" in portfolio_name)
    domain_index = _domain_index()
    row = domain_index.get(_key(portfolio_name))
    is_supplemental = bool(row and row.get("mapping_status") == "approved_collaborator_mapping")

    if is_supplemental:
        approved = _valid_owner_approval(row)
        primary_id = None
        proposed_id = None
        canonical_owner = None
        proposed_owner = None
        collaborator_ids = sorted({int(x) for x in row.get("collaborator_masterbot_ids", [])})
        route_valid = False
        route_status = (
            "approved_collaborator_mapping_no_primary_domain_owner"
            if approved else "supplemental_domain_unassigned_pending_owner_review"
        )
    else:
        row = domain_index.get(_key(owner)) or domain_index.get(_key(portfolio_name))
        approved = bool(
            row
            and row.get("mapping_status") == "approved_exact_name_match"
            and _valid_owner_approval(row)
        )
        primary_id = int(row["masterbot_id"]) if approved and row.get("masterbot_id") is not None else None
        proposed_id = int(row["masterbot_id"]) if row and not approved and row.get("masterbot_id") is not None else None
        canonical_owner = str(row["domain_name"]) if approved else None
        proposed_owner = owner if row and not approved else None
        collaborator_ids = []
        route_valid = bool(approved and primary_id in _masterbot_index())
        route_status = (
            "owner_approved_core_route_runtime_not_verified"
            if route_valid else "blocked_domain_not_in_canonical_crosswalk" if row is None
            else "owner_review_required_before_domain_routing"
        )
        if is_dream3d and route_valid:
            route_status = "proposed_specialist_subportfolio_route_pending_owner_review"

    shared_id_raw = manifest.get("shared_teammate_masterbot_id")
    shared_id = int(shared_id_raw) if shared_id_raw is not None else None
    shared_row = _masterbot_crosswalk_index().get(shared_id) if shared_id is not None else None
    shared_valid = bool(
        shared_row
        and shared_id in _shared_platform_ids()
        and shared_row.get("mapping_status") == "approved_shared_platform_service"
        and _valid_owner_approval(shared_row)
    )
    shared_status = (
        "owner_approved_shared_service_collaboration_runtime_not_verified"
        if shared_valid else "blocked_invalid_shared_masterbot_route" if shared_id is not None and shared_id not in _shared_platform_ids()
        else "unapproved_or_unverified_shared_service_route" if shared_id is not None else None
    )

    supplied = supplied_primary_id if supplied_primary_id is not None else manifest.get("primary_masterbot_id")
    if supplied is not None:
        if isinstance(supplied, bool):
            route_valid = False
            route_status = "blocked_invalid_primary_masterbot_id"
            proposed_id = primary_id or proposed_id
            primary_id = None
            canonical_owner = None
        else:
            try:
                supplied_value = int(supplied)
            except (TypeError, ValueError):
                route_valid = False
                route_status = "blocked_invalid_primary_masterbot_id"
                proposed_id = primary_id or proposed_id
                primary_id = None
                canonical_owner = None
            else:
                if primary_id is not None and supplied_value != primary_id:
                    route_valid = False
                    route_status = (
                        "blocked_inconsistent_primary_masterbot"
                        if supplied_value in _shared_platform_ids()
                        else "supplied_masterbot_id_mismatch"
                    )
                    proposed_id = primary_id
                    primary_id = None
                    canonical_owner = None

    collaborating_ids = list(collaborator_ids)
    if shared_valid and shared_id is not None and shared_id not in collaborating_ids:
        collaborating_ids.append(shared_id)

    return {
        "portfolio_name": portfolio_name,
        "canonical_domain_owner": canonical_owner,
        "proposed_domain_owner": proposed_owner,
        "related_primary_domain": row.get("related_primary_domain") if is_supplemental and row else None,
        "domain_id": row.get("domain_id") if row else None,
        "domain_name": row.get("domain_name") if row else None,
        "mapping_status": row.get("mapping_status") if row else "unresolved",
        "owner_approval": row.get("owner_approval") if approved and row else None,
        "primary_masterbot_id": primary_id,
        "proposed_primary_masterbot_id": proposed_id,
        "masterbot_name": _masterbot_index().get(primary_id) if primary_id is not None else None,
        "collaborator_masterbot_ids": collaborator_ids,
        "collaborator_mapping_approved": bool(is_supplemental and approved),
        "collaborator_execution_enabled": False,
        "shared_teammate_masterbot_id": shared_id if shared_valid else None,
        "shared_owner_approval": shared_row.get("owner_approval") if shared_valid and shared_row else None,
        "shared_route_status": shared_status,
        "shared_route_valid": shared_valid,
        "shared_platform_masterbot_ids": _shared_platform_ids(),
        "collaborating_masterbot_ids": collaborating_ids,
        "is_supplemental_domain": is_supplemental,
        "is_dream3d": is_dream3d,
        "route_status": route_status,
        "route_valid": route_valid,
        "mapping_approval_required": not approved,
        "github_identity_attestation_required": not _valid_owner_approval(row),
        "owner_approval_required": True,
        "runtime_authorization_required": True,
        "runtime_route_verified": False,
        "privileged_execution_enabled": False,
        "live_external_actions_enabled": False,
        "training_execution_enabled": False,
        "supplied_primary_masterbot_id": supplied,
    }
