"""Validated, fail-closed access to the canonical DreamCo MasterBot packages."""
from __future__ import annotations
import json
import re
from pathlib import Path
from typing import Any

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

    def _validate_manifest(self, manifest: dict[str, Any], name: str) -> None:
        required = {
            "schema", "masterbot_id", "masterbot_name", "slug", "contract_path",
            "runtime", "priority", "role_type", "focus_areas", "training_path",
            "evidence_gates", "execution_policy", "status"
        }
        missing = sorted(required - set(manifest))
        if missing:
            raise MasterBotContractError(f"{name} package is missing required fields: {missing}")
        if manifest.get("schema") != "dreamco.masterbot_package_manifest.v1":
            raise MasterBotContractError(f"{name} package schema version is unsupported")
        if isinstance(manifest.get("masterbot_id"), bool) or not isinstance(manifest.get("masterbot_id"), int) or not 1 <= manifest["masterbot_id"] <= 65:
            raise MasterBotContractError(f"{name} package ID must be an integer from 1 through 65")
        if not isinstance(manifest.get("masterbot_name"), str) or not manifest["masterbot_name"].strip():
            raise MasterBotContractError(f"{name} package name is invalid")
        if not isinstance(manifest.get("slug"), str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", manifest["slug"]):
            raise MasterBotContractError(f"{name} package slug is invalid")
        if manifest.get("contract_path") != str(CONTRACTS_PATH):
            raise MasterBotContractError(f"{name} package contract path is invalid")
        runtime = manifest.get("runtime")
        if not isinstance(runtime, dict) or runtime.get("adapter") != "buddy.masterbot_runtime.registry.MasterBotRuntime":
            raise MasterBotContractError(f"{name} package runtime adapter is invalid")
        if runtime.get("mode") != "plan_only" or runtime.get("dispatch_enabled") is not False:
            raise MasterBotContractError(f"{name} package must remain plan-only with dispatch disabled")
        priority = manifest.get("priority")
        if priority is not None and (isinstance(priority, bool) or not isinstance(priority, int) or not 1 <= priority <= 15):
            raise MasterBotContractError(f"{name} package priority is invalid")
        if manifest.get("role_type") not in {"domain_specialist", "shared_platform"}:
            raise MasterBotContractError(f"{name} package role_type is invalid")
        focus = manifest.get("focus_areas")
        if not isinstance(focus, list) or len(focus) < 3 or not all(isinstance(x, str) and x.strip() for x in focus):
            raise MasterBotContractError(f"{name} package focus_areas must contain at least three non-empty strings")
        training = manifest.get("training_path")
        if not isinstance(training, dict) or training.get("template") != "config/buddy-division-masterbot-learning-paths.json#stage_template":
            raise MasterBotContractError(f"{name} package training template is invalid")
        if not isinstance(training.get("stages"), list) or len(training["stages"]) != 7 or training.get("execution_status") != "NOT_STARTED":
            raise MasterBotContractError(f"{name} package training path must have seven unstarted stages")
        gates = manifest.get("evidence_gates")
        if not isinstance(gates, list) or len(gates) < 4 or not all(isinstance(x, str) and x.strip() for x in gates):
            raise MasterBotContractError(f"{name} package evidence gates are invalid")
        policy = manifest.get("execution_policy")
        if not isinstance(policy, dict) or policy.get("owner_review_required") is not True or policy.get("source_rights_required") is not True or policy.get("human_approval_required") is not True or policy.get("external_side_effects_allowed") is not False:
            raise MasterBotContractError(f"{name} package execution policy is not fail-closed")
        if manifest.get("status") != "SPEC_ONLY":
            raise MasterBotContractError(f"{name} package must remain SPEC_ONLY until verified implementation evidence exists")

    def _validate_all(self) -> None:
        if self.package_schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema" or self.package_schema.get("$id") != "https://dreamco-technologies.github.io/Dreamcobots/schemas/masterbot-package-manifest.schema.json":
            raise MasterBotContractError("The shared package JSON Schema identity is invalid")
        if not {"schema", "masterbot_id", "masterbot_name", "slug", "contract_path", "runtime", "priority", "role_type", "focus_areas", "training_path", "evidence_gates", "execution_policy", "status"}.issubset(set(self.package_schema.get("required", []))):
            raise MasterBotContractError("The shared package JSON Schema is missing required fields")
        rows = self.contracts.get("divisions", [])
        canonical = self.registry.get("divisions", [])
        if len(rows) != 65 or len(canonical) != 65:
            raise MasterBotContractError("Expected exactly 65 mission contracts and 65 canonical registry identities")
        if [(r["masterbot_id"], r["masterbot_name"]) for r in rows] != [(r["id"], r["name"]) for r in canonical]:
            raise MasterBotContractError("Mission contracts do not match canonical registry identity/order")
        if len(self._by_id) != 65 or len(self._by_name) != 65:
            raise MasterBotContractError("Duplicate MasterBot ID or name")
        priority_sequence = self.contracts.get("priority_sequence", [])
        if len(priority_sequence) != 15 or len(set(priority_sequence)) != 15:
            raise MasterBotContractError("The canonical first-15 priority sequence must contain 15 unique MasterBots")
        prioritized = [row["masterbot_name"] for row in sorted(rows, key=lambda item: item.get("priority") or 999) if row.get("priority") is not None]
        if prioritized != priority_sequence:
            raise MasterBotContractError("Mission contract priority values do not match the canonical priority sequence")
        stage_template = self.learning_paths.get("stage_template", [])
        if len(stage_template) != 7:
            raise MasterBotContractError("The canonical learning-path template must contain exactly seven stages")
        expected_stage_ids = [item.get("id") for item in stage_template]
        for row in rows:
            for key in ("mission", "outcome", "authority_boundary", "serves", "focus_areas", "package", "routing", "training", "evidence"):
                if key not in row:
                    raise MasterBotContractError(f"{row['masterbot_name']} mission contract is missing {key}")
            if row.get("status") != "MISSION_DEFINED_NOT_IMPLEMENTED_OR_CERTIFIED":
                raise MasterBotContractError(f"{row['masterbot_name']} mission status must not imply implementation or certification")
            path = self.root / row["package"]["path"] / "manifest.json"
            if not path.is_file():
                raise MasterBotContractError(f"Missing package manifest for {row['masterbot_name']}: {path}")
            manifest = json.loads(path.read_text(encoding="utf-8"))
            self._validate_manifest(manifest, row["masterbot_name"])
            if manifest["masterbot_id"] != row["masterbot_id"] or manifest["masterbot_name"] != row["masterbot_name"] or manifest["slug"] != row["slug"]:
                raise MasterBotContractError(f"{row['masterbot_name']} package identity mismatch")
            if manifest["role_type"] != row["role_type"] or manifest["priority"] != row["priority"] or manifest["focus_areas"] != row["focus_areas"]:
                raise MasterBotContractError(f"{row['masterbot_name']} package mission metadata drifted from its canonical contract")
            if manifest["training_path"]["stages"] != expected_stage_ids:
                raise MasterBotContractError(f"{row['masterbot_name']} package learning stages drifted from the canonical template")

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
