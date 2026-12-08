"""Canonical routing for 65 MasterBots and 55 independent domain models.

The 45 primary and 10 collaborator links are owner-approved relationships.
Every domain keeps its own independent model identity. A structurally valid
route does not imply trained weights, a live endpoint, or execution authority.
Dream3D remains a specialist subportfolio, not an additional domain model.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MASTERBOTS = ROOT / "config" / "masterbot-65-registry.json"
DOMAINS = ROOT / "config" / "generated" / "masterbot-55-domain-crosswalk.json"
CHARTERS = ROOT / "config" / "supplemental-portfolio-capability-charters.json"
TEAMMATE_CROSSWALK = ROOT / "config" / "bots" / "teammate-lane-division-crosswalk.json"
DOMAIN_MODELS = ROOT / "config" / "domain-55-training-registry.json"


@lru_cache(maxsize=1)
def _masterbot_index() -> dict[int, str]:
    data = json.loads(MASTERBOTS.read_text(encoding="utf-8"))
    return {int(row["id"]): str(row["name"]) for row in data.get("divisions", [])}


@lru_cache(maxsize=1)
def _domain_index() -> dict[str, dict[str, Any]]:
    data = json.loads(DOMAINS.read_text(encoding="utf-8"))
    return {str(row["domain_name"]): row for row in data.get("domains", [])}


@lru_cache(maxsize=1)
def _domain_model_index() -> dict[str, dict[str, Any]]:
    data = json.loads(DOMAIN_MODELS.read_text(encoding="utf-8"))
    return {str(row["domain_name"]): row for row in data.get("domains", [])}


@lru_cache(maxsize=1)
def _core_masterbot_index() -> dict[str, int]:
    data = json.loads(CORE_CROSSWALK.read_text(encoding="utf-8"))
    return {
        str(row["domain_name"]): int(row["masterbot_id"])
        for row in data.get("domains", [])
    }


@lru_cache(maxsize=1)
def _portfolio_index() -> dict[str, dict[str, Any]]:
    data = json.loads(CHARTERS.read_text(encoding="utf-8"))
    return {str(row["portfolio"]): row for row in data.get("portfolios", [])}


@lru_cache(maxsize=1)
def _teammate_index() -> dict[str, dict[str, Any]]:
    data = json.loads(TEAMMATE_CROSSWALK.read_text(encoding="utf-8"))
    return {str(row["lane_slug"]): row for row in data.get("lanes", [])}


def _safe_int(value: Any) -> tuple[int | None, bool]:
    if value is None:
        return None, False
    if isinstance(value, bool):
        return None, True
    try:
        return int(value), False
    except (TypeError, ValueError):
        return None, True


def resolve_route(manifest: dict[str, Any]) -> dict[str, Any]:
    """Resolve approved domain-model routes without confusing collaborator links with primary ownership."""
    division = str(manifest.get("division") or "")
    source_division = str(manifest.get("source_division") or "")
    portfolio_name = str(manifest.get("supplemental_portfolio") or source_division or division)
    if division in {"", "UNASSIGNED"} and source_division:
        division = source_division
    masterbots = _masterbot_index()
    domains = _domain_index()
    domain_models = _domain_model_index()
    portfolios = _portfolio_index()
    teammates = _teammate_index()

    portfolio = portfolios.get(portfolio_name) or portfolios.get(division)
    is_supplemental_domain = bool(
        portfolio and portfolio.get("classification") == "supplemental_domain_profile"
    )
    is_dream3d = portfolio_name == "Dream3D" or division == "Dream3D"
    is_teammate = division == "GrokTeammates" or manifest.get("shared_workforce_group") == "GrokTeammates"

    proposed_owner = None
    shared_id = None
    shared_route_status = "not_requested"

    if is_supplemental_domain:
        owner = portfolio_name
        row = domains.get(owner)
        status = "approved_collaborator_domain_model_route_not_trained"
    elif is_dream3d:
        owner = str((portfolio or {}).get("owner") or manifest.get("primary_domain_owner") or "")
        proposed_owner = owner or None
        row = domains.get(owner)
        status = "proposed_specialist_subportfolio_route_pending_owner_review"
    elif is_teammate:
        teammate = teammates.get(str(manifest.get("slug") or ""))
        if teammate:
            owner = str(teammate.get("canonical_owner_division") or "")
            shared_id = teammate.get("shared_masterbot_id")
        else:
            owner = str(manifest.get("primary_domain_owner") or "")
        row = domains.get(owner)
        status = "approved_primary_domain_model_route_not_trained" if row else "blocked_domain_not_in_canonical_crosswalk"
    else:
        owner = str(manifest.get("primary_domain_owner") or division)
        row = domains.get(owner)
        status = "approved_primary_domain_model_route_not_trained" if row else "blocked_domain_not_in_canonical_crosswalk"

    domain_model = domain_models.get(owner)
    proposed_id = row.get("masterbot_id") if row else None
    raw_supplied_id = manifest.get("primary_masterbot_id")
    supplied_id, invalid_supplied_id = _safe_int(raw_supplied_id)
    collaborator_ids = list(row.get("collaborator_masterbot_ids") or []) if row else []

    if is_supplemental_domain:
        route_valid = bool(
            row
            and row.get("mapping_status") == "approved_collaborator_mapping"
            and row.get("review_required") is False
            and len(collaborator_ids) > 0
            and all(isinstance(value, int) and value in masterbots for value in collaborator_ids)
            and domain_model
            and isinstance(domain_model.get("model_id"), str)
            and domain_model.get("model_status") == "SPECIFIED_NOT_TRAINED"
        )
        primary_id = None
        if not route_valid:
            status = "blocked_unapproved_or_missing_domain_model_route"
    elif invalid_supplied_id:
        status = "blocked_invalid_primary_masterbot_id"
        route_valid = False
        primary_id = None
    elif row is None or domain_model is None:
        status = "blocked_domain_model_not_in_canonical_registry"
        route_valid = False
        primary_id = None
    elif row.get("mapping_status") == "approved_exact_name_match" and proposed_id in range(1, 46):
        if supplied_id is not None and supplied_id != proposed_id:
            status = "blocked_inconsistent_primary_masterbot"
            route_valid = False
            primary_id = None
        elif masterbots.get(int(proposed_id)) != row.get("masterbot_name"):
            status = "blocked_invalid_domain_masterbot_mapping"
            route_valid = False
            primary_id = None
        elif row.get("review_required") is not False:
            status = "blocked_domain_mapping_not_owner_approved"
            route_valid = False
            primary_id = None
        else:
            route_valid = True
            primary_id = int(proposed_id)
            status = "approved_primary_domain_model_route_not_trained"
    else:
        status = "blocked_invalid_domain_masterbot_mapping"
        route_valid = False
        primary_id = None

    if is_dream3d and route_valid:
        status = "proposed_specialist_subportfolio_route_pending_owner_review"

    if is_teammate:
        shared_id, invalid_shared_id = _safe_int(shared_id if shared_id is not None else manifest.get("shared_teammate_masterbot_id"))
        if invalid_shared_id or shared_id not in range(46, 66) or shared_id not in masterbots:
            shared_id = None
            shared_route_status = "blocked_invalid_shared_masterbot_route"
        else:
            shared_route_status = "proposed_shared_service_collaboration_pending_owner_confirmation"
    elif manifest.get("shared_teammate_masterbot_id") is not None:
        shared_id, invalid_shared_id = _safe_int(manifest.get("shared_teammate_masterbot_id"))
        if invalid_shared_id or shared_id not in range(46, 66) or shared_id not in masterbots:
            shared_id = None
            shared_route_status = "blocked_invalid_shared_masterbot_route"
        else:
            shared_route_status = "proposed_shared_service_collaboration_pending_owner_confirmation"

    if shared_id and shared_id not in collaborator_ids:
        collaborator_ids.append(shared_id)
    mapping_approved = bool(
        row
        and row.get("mapping_status") in {"approved_exact_name_match", "approved_collaborator_mapping"}
        and row.get("review_required") is False
    )
    domain_artifacts = (domain_model or {}).get("artifacts") or {}
    return {
        "orchestrator": "Buddy",
        "execution_division": division or None,
        "canonical_domain_owner": owner if route_valid else None,
        "proposed_domain_owner": proposed_owner,
        "domain_id": row.get("domain_id") if row else None,
        "model_route_type": "independent_full_weight_domain_model" if domain_model else "unassigned",
        "domain_model_id": domain_model.get("model_id") if domain_model else None,
        "domain_model_artifact_root": domain_artifacts.get("root"),
        "domain_model_status": domain_model.get("model_status") if domain_model else None,
        "domain_model_route_valid": bool(route_valid and domain_model),
        "domain_model_inference_enabled": False,
        "domain_model_training_enabled": False,
        "primary_masterbot_id": primary_id,
        "primary_masterbot_name": masterbots.get(primary_id) if primary_id else None,
        "proposed_primary_masterbot_id": proposed_id if not route_valid and not is_supplemental_domain else None,
        "shared_teammate_masterbot_id": shared_id,
        "shared_route_status": shared_route_status,
        "shared_route_valid": shared_id is not None,
        "shared_platform_masterbot_ids": list(range(46, 66)),
        "collaborating_masterbot_ids": collaborator_ids,
        "mapping_status": row.get("mapping_status") if row else "unresolved",
        "route_status": status,
        "route_valid": route_valid,
        "owner_approval_required": not mapping_approved or is_dream3d,
        "github_identity_attestation_required": not mapping_approved,
        "privileged_execution_enabled": False,
        "live_external_actions_enabled": False,
        "training_execution_enabled": False,
        "supplemental_portfolio": manifest.get("supplemental_portfolio") or (portfolio.get("portfolio") if portfolio else None),
        "shared_workforce_group": "GrokTeammates" if is_teammate else manifest.get("shared_workforce_group"),
        "learning_route": "evidence_backed_reviewed_learning",
        "benchmark_route": "bot_capability_and_division_holdout_benchmarks",
    }
