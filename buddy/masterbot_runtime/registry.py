"""Validated, fail-closed access to the canonical DreamCo MasterBot packages."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_PATH = Path("config/masterbot-65-mission-contracts.json")
REGISTRY_PATH = Path("config/masterbot-65-registry.json")
PACKAGE_SCHEMA_PATH = Path("config/schemas/masterbot-package-manifest.schema.json")
LEARNING_PATHS_PATH = Path("config/buddy-division-masterbot-learning-paths.json")

class MasterBotContractError(ValueError):
    """Raised when canonical MasterBot package data is invalid."""

def _read(root: Path, relative: Path) -> dict[str, Any]:
    return json.loads((root / relative).read_text(encoding="utf-8"))

class MasterBotRuntime:
    """Read mission contracts and prepare plans; never dispatch or train implicitly."""
    def __init__(self, root: Path | None = None):
        self.root = Path(root or ROOT)
        self.contracts = _read(self.root, CONTRACTS_PATH)
        self.registry = _read(self.root, REGISTRY_PATH)
        self.package_schema = _read(self.root, PACKAGE_SCHEMA_PATH)
        self.learning_paths = _read(self.root, LEARNING_PATHS_PATH)
        self._by_id = {int(row["masterbot_id"]): row for row in self.contracts["divisions"]}
        self._by_name = {str(row["masterbot_name"]).casefold(): row for row in self.contracts["divisions"]}
        self._validate_all()

    def _validate_all(self) -> None:
        errors = list(Draft202012Validator(self.package_schema).iter_errors({
            "schema": "dreamco.masterbot_package_manifest.v1",
            "masterbot_id": 1, "masterbot_name": "fixture", "slug": "fixture",
            "contract_path": str(CONTRACTS_PATH),
            "runtime": {"adapter": "buddy.masterbot_runtime.registry.MasterBotRuntime", "mode": "plan_only", "dispatch_enabled": False},
            "priority": None, "role_type": "domain_specialist", "focus_areas": ["a", "b", "c"],
            "training_path": {"template": "config/buddy-division-masterbot-learning-paths.json#stage_template",
                "stages": ["mission_and_boundaries","domain_fundamentals","tools_and_software","professional_workflows","specialist_capabilities","benchmark_and_transfer","instructor_and_improvement"],
                "execution_status": "NOT_STARTED"},
            "evidence_gates": ["rights_cleared_training_sources","owner_approved_primary_route","sandbox_test_results","independent_holdout_benchmark"],
            "execution_policy": {"owner_review_required": True,"source_rights_required": True,"human_approval_required": True,"external_side_effects_allowed": False},
            "status": "SPEC_ONLY"
        }))
        if errors:
            raise MasterBotContractError("Package schema is invalid: " + "; ".join(e.message for e in errors))
        rows = self.contracts.get("divisions", [])
        canonical = self.registry.get("divisions", [])
        if len(rows) != 65 or len(canonical) != 65:
            raise MasterBotContractError("Expected exactly 65 mission contracts and 65 canonical registry identities")
        if [(r["masterbot_id"], r["masterbot_name"]) for r in rows] != [(r["id"], r["name"]) for r in canonical]:
            raise MasterBotContractError("Mission contracts do not match canonical registry identity/order")
        if len(self._by_id) != 65 or len(self._by_name) != 65:
            raise MasterBotContractError("Duplicate MasterBot ID or name")
        for row in rows:
            path = self.root / row["package"]["path"] / "manifest.json"
            if not path.is_file():
                raise MasterBotContractError(f"Missing package manifest for {row['masterbot_name']}: {path}")
            manifest = json.loads(path.read_text(encoding="utf-8"))
            problems = list(Draft202012Validator(self.package_schema).iter_errors(manifest))
            if problems:
                raise MasterBotContractError(f"{row['masterbot_name']} package schema: " + "; ".join(e.message for e in problems))
            if manifest["masterbot_id"] != row["masterbot_id"] or manifest["masterbot_name"] != row["masterbot_name"] or manifest["slug"] != row["slug"]:
                raise MasterBotContractError(f"{row['masterbot_name']} package identity mismatch")
            if manifest["status"] != "SPEC_ONLY" or manifest["runtime"]["dispatch_enabled"] is not False:
                raise MasterBotContractError(f"{row['masterbot_name']} must remain fail-closed until implemented and certified")

    def get(self, identifier: int | str) -> dict[str, Any]:
        if isinstance(identifier, bool):
            raise ValueError("MasterBot identifier must be an integer ID or name")
        row = self._by_id.get(identifier) if isinstance(identifier, int) else self._by_name.get(str(identifier).casefold())
        if row is None:
            row = next((item for item in self.contracts["divisions"] if item["slug"] == str(identifier)), None)
        if row is None:
            raise KeyError(f"Unknown MasterBot: {identifier}")
        manifest = json.loads((self.root / row["package"]["path"] / "manifest.json").read_text(encoding="utf-8"))
        return {"contract": row, "package": manifest}

    def plan(self, objective: str, top_k: int = 5) -> dict[str, Any]:
        clean = " ".join(str(objective or "").split())
        if len(clean) < 3:
            raise ValueError("Describe the task in at least three characters")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 10:
            raise ValueError("top_k must be an integer from 1 through 10")
        from buddy.fleet_runtime.semantic_router import route_candidates
        ranked = route_candidates(clean, top_k=10)
        candidates = []
        for candidate in ranked["candidates"]:
            if candidate["source_kind"] != "masterbot_mission_contract":
                continue
            record = self.get(candidate["name"])
            candidates.append({
                "masterbot_id": record["contract"]["masterbot_id"],
                "masterbot_name": record["contract"]["masterbot_name"],
                "mission": record["contract"]["mission"],
                "match_score": candidate["match_score"],
                "package_status": record["package"]["status"],
                "dispatch_enabled": False,
                "blockers": ["package_implementation_pending", "owner_approval_pending",
                    "tool_permission_and_sandbox_verification_pending", "human_approval_required"],
            })
            if len(candidates) >= top_k:
                break
        return {
            "schema": "dreamco.commandcore_masterbot_plan.v1",
            "status": "PLAN_ONLY",
            "objective": clean,
            "candidates": candidates,
            "execution_started": False,
            "permissions_granted": False,
            "training_started": False,
            "truth_boundary": "Candidate ranking is advisory. No bot is dispatched, trained, or promoted by this plan."
        }

    def training_plan(self, identifier: int | str) -> dict[str, Any]:
        record = self.get(identifier)
        stages = self.learning_paths.get("stage_template", [])
        return {
            "schema": "dreamco.masterbot_training_plan.v1",
            "masterbot_id": record["contract"]["masterbot_id"],
            "masterbot_name": record["contract"]["masterbot_name"],
            "status": "PLANNED_NOT_EXECUTED",
            "stages": [{"order": item["order"], "id": item["id"], "goal": item["goal"],
                "required_evidence": item["evidence"], "execution_status": "NOT_STARTED"} for item in stages],
            "source_rights_review_required": True,
            "owner_approval_required": True,
            "human_approval_required_for_promotion": True,
            "training_job_created": False,
            "model_weights_changed": False,
            "mastery_awarded": False
        }
