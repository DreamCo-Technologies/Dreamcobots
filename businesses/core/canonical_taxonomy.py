"""Exact-ID lookups against DreamCo's canonical division and imported O*NET indexes."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

class CanonicalBusinessTaxonomy:
    def __init__(self, root: Path = ROOT):
        self.root = Path(root)
        self.registry = self._read("config/masterbot-65-registry.json")
        self.crosswalk = self._read("config/generated/masterbot-55-domain-crosswalk.json")
        self.onet_index_path = self.root / "data/onet/onet-task-index.json"

    def _read(self, relative: str) -> dict[str, Any]:
        path = self.root / relative
        if not path.is_file():
            raise FileNotFoundError(f"Canonical taxonomy source missing: {relative}")
        return json.loads(path.read_text(encoding="utf-8"))

    def resolve_masterbot(self, masterbot_id: int | str) -> dict[str, Any]:
        try:
            numeric_id = int(masterbot_id)
        except (TypeError, ValueError) as exc:
            raise ValueError("masterbot_id must be an explicit integer ID from 1 to 65") from exc
        if numeric_id < 1 or numeric_id > 65:
            raise ValueError(f"Unknown MasterBot ID: {numeric_id}")
        item = next((row for row in self.registry.get("divisions", []) if int(row["id"]) == numeric_id), None)
        if item is None:
            raise ValueError(f"MasterBot ID {numeric_id} is absent from the canonical registry")
        return {
            "masterbot_id": numeric_id,
            "masterbot_name": item["name"],
            "owner_type": "domain_masterbot" if numeric_id <= 45 else "shared_platform_masterbot",
            "mapping_status": "canonical_registry_identity",
            "primary_domain_owner": numeric_id <= 45
        }

    def resolve_domain(self, domain_id: str) -> dict[str, Any]:
        item = next((row for row in self.crosswalk.get("domains", []) if row.get("domain_id") == domain_id), None)
        if item is None:
            return {"domain_id": domain_id, "mapping_status": "unresolved_no_exact_domain_record",
                    "masterbot_id": None, "primary_domain_owner": False}
        approved = item.get("owner_approval") is True and item.get("mapping_status") == "owner_approved"
        return {
            "domain_id": domain_id,
            "domain_name": item.get("domain_name"),
            "masterbot_id": item.get("masterbot_id") if approved else None,
            "candidate_masterbot_id": item.get("masterbot_id"),
            "mapping_status": "owner_approved" if approved else "proposed_requires_owner_review",
            "primary_domain_owner": approved,
            "review_required": not approved
        }

    def lookup_onet_task(self, occupation_code: str, task_id: str) -> dict[str, Any]:
        if not self.onet_index_path.is_file():
            return {"mapping_status": "onet_index_not_imported", "onet_task_id": task_id,
                    "onet_soc_code": occupation_code, "source": None}
        index = json.loads(self.onet_index_path.read_text(encoding="utf-8"))
        matches = [row for row in index.get("tasks", [])
                   if row.get("occupation_code") == occupation_code and row.get("task_id") == task_id]
        if len(matches) != 1:
            return {"mapping_status": "onet_task_not_found_or_ambiguous", "onet_task_id": task_id,
                    "onet_soc_code": occupation_code, "source": None}
        row = matches[0]
        return {
            "mapping_status": "exact_onet_task_match",
            "onet_task_id": row["task_id"],
            "onet_soc_code": row["occupation_code"],
            "onet_task_statement": row["task_statement"],
            "onet_release": row["onet_release"],
            "source": row.get("source_record"),
            "training_eligible": False
        }
