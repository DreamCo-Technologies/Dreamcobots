"""CommandCore's plan-only orchestration boundary for the 65 MasterBots."""
from __future__ import annotations
from typing import Any
from buddy.masterbot_runtime.registry import MasterBotRuntime

class CommandCoreMasterBotOrchestrator:
    """Prepare reviewable plans without bypassing the shared approval/runtime gates."""
    def __init__(self, runtime: MasterBotRuntime | None = None):
        self.runtime = runtime or MasterBotRuntime()

    def plan_request(self, objective: str, top_k: int = 5) -> dict[str, Any]:
        plan = self.runtime.plan(objective, top_k=top_k)
        return {
            "schema": "dreamco.commandcore_orchestration_plan.v1",
            "status": "REVIEW_REQUIRED" if plan["candidates"] else "NO_MATCH",
            "orchestrator": "CommandCore",
            "objective": plan["objective"],
            "recommended_masterbots": plan["candidates"],
            "dispatch_authorized": False,
            "external_actions_authorized": False,
            "approval_gates": ["primary_owner_approval", "source_rights_review",
                "tool_scope_review", "sandbox_verification", "human_approval"],
            "training_started": False,
            "truth_boundary": plan["truth_boundary"]
        }

    def prepare_training(self, masterbot: int | str) -> dict[str, Any]:
        plan = self.runtime.training_plan(masterbot)
        return {
            "schema": "dreamco.commandcore_training_preparation.v1",
            "status": "PREPARATION_ONLY",
            "orchestrator": "CommandCore",
            "training_plan": plan,
            "training_execution_started": False,
            "promotion_authorized": False
        }
