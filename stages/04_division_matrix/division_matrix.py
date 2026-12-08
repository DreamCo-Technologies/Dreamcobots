"""Coverage matrix for all 120 canonical DreamCo divisions.

Domain curriculum coverage and MasterBot learning-path coverage are reported
separately; the matrix never infers mastery or O*NET mappings.
"""
from __future__ import annotations

import json
from pathlib import Path


def build_matrix(registry_path: str | Path, curriculum_path: str | Path | None = None) -> dict:
    registry = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    if registry.get("schema") == "dreamco.canonical_120_division_catalog.v1":
        divisions = registry.get("divisions", [])
        if registry.get("canonical_division_count") != 120 or len(divisions) != 120:
            raise ValueError("canonical division catalog must contain exactly 120 divisions")
        if sum(row.get("division_type") == "masterbot" for row in divisions) != 65:
            raise ValueError("canonical division catalog must contain 65 MasterBot divisions")
        if sum(row.get("division_type") == "domain" for row in divisions) != 55:
            raise ValueError("canonical division catalog must contain 55 domain divisions")
        canonical_scope = "all_120_divisions"
    else:
        # Backward-compatible partial inventory. It is never labeled the full fleet.
        divisions = registry.get("divisions", [])
        ids = [item.get("id") for item in divisions]
        if len(divisions) != 65 or sorted(ids) != list(range(1, 66)):
            raise ValueError("legacy MasterBot-only registry must contain unique IDs 1..65")
        divisions = [{
            "division_id": f"masterbot-{int(item['id']):03d}",
            "division_type": "masterbot",
            "division_name": item["name"],
            "model_id": None,
            "model_status": "not_joined_to_model_fleet",
        } for item in divisions]
        canonical_scope = "masterbot_only_partial_inventory"

    curricula_by_id: dict[str, dict] = {}
    curricula_by_name: dict[str, dict] = {}
    if curriculum_path and Path(curriculum_path).exists():
        data = json.loads(Path(curriculum_path).read_text(encoding="utf-8"))
        items = data.get("divisions", data.get("artifacts", []))
        if not isinstance(items, list):
            raise ValueError("curriculum manifest divisions/artifacts must be a list")
        curricula_by_id = {
            str(item["division_id"]): item
            for item in items if item.get("division_id") is not None
        }
        curricula_by_name = {
            str(item["division_name"]).casefold(): item
            for item in items if item.get("division_name")
        }

    rows = []
    for division in divisions:
        division_id = str(division["division_id"])
        division_name = division["division_name"]
        if division["division_type"] == "domain":
            domain_key = division_id.removeprefix("domain-")
            curriculum = curricula_by_id.get(domain_key) or curricula_by_id.get(division_id) or curricula_by_name.get(division_name.casefold()) or {}
        else:
            # Domain courses must never be copied onto similarly named MasterBot divisions.
            # MasterBot-specific learning paths are a separate curriculum source and are not
            # represented by this 55-domain curriculum manifest.
            curriculum = {}
        task_codes = curriculum.get("onet_task_codes", [])
        if not isinstance(task_codes, list):
            task_codes = []
        verified = curriculum.get("onet_mapping_status") == "verified" and bool(task_codes)
        owner_reviewed = curriculum.get("owner_reviewed") is True
        rows.append({
            "division_id": division_id,
            "division_type": division["division_type"],
            "division_name": division_name,
            "model_id": division.get("model_id"),
            "model_status": division.get("model_status", "not_joined_to_model_fleet"),
            "curriculum_status": curriculum.get("status", "not_yet_mapped"),
            "onet_task_codes": task_codes,
            "onet_mapping_status": "verified" if verified else "unverified_not_mapped",
            "tools": curriculum.get("tools", []),
            "competencies": curriculum.get("competencies", []),
            "readiness": "OWNER_REVIEWED" if owner_reviewed else "BLOCKED_UNTIL_OWNER_REVIEW",
        })

    masterbot_count = sum(row["division_type"] == "masterbot" for row in rows)
    domain_count = sum(row["division_type"] == "domain" for row in rows)
    return {
        "schema": "dreamco.bootcamp_division_matrix.v2",
        "canonical_registry": str(registry_path),
        "inventory_scope": canonical_scope,
        "division_count": len(rows),
        "masterbot_division_count": masterbot_count,
        "domain_division_count": domain_count,
        "mapped_curricula": sum(row["curriculum_status"] not in ("not_yet_mapped", "") for row in rows),
        "verified_onet_mappings": sum(row["onet_mapping_status"] == "verified" for row in rows),
        "ready_divisions": sum(row["readiness"] == "OWNER_REVIEWED" for row in rows),
        "truth_boundary": "All 120 identities are enumerated; missing curriculum and unverified O*NET mappings remain explicit. Catalog membership is not training, mastery, or production evidence.",
        "divisions": rows,
    }
