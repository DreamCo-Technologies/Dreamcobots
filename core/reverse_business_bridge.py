"""Privacy-preserving bridge from reverse-engineering observations to Vibe jobs."""
from __future__ import annotations

import hashlib
import json
from typing import Any

class ReverseBusinessBridge:
    def reverse_engineer_legacy_workflow(self, artifact_name: str,
                                         sample_records: list[dict[str, Any]],
                                         observed_steps: list[str]) -> dict[str, Any]:
        # Only infer field names/types. Never copy sample values into the knowledge graph.
        fields: dict[str, set[str]] = {}
        for record in sample_records:
            for key, value in record.items():
                fields.setdefault(str(key), set()).add(type(value).__name__)
        schema = {key: sorted(values) for key, values in sorted(fields.items())}
        return {
            "source_artifact": artifact_name,
            "inferred_schema": schema,
            "extracted_business_rules": list(observed_steps),
            "clean_room_verified": False,
            "review_status": "INFERRED_REQUIRES_OWNER_VALIDATION",
            "artifact_name_sha256": hashlib.sha256(artifact_name.encode()).hexdigest()
        }

    def compile_vibe_coding_spec(self, business_blueprint: dict[str, Any],
                                 reverse_engineered_context: dict[str, Any]) -> list[dict[str, Any]]:
        jobs = []
        schema = reverse_engineered_context.get("inferred_schema", {})
        graph = business_blueprint.get("business_knowledge_graph", {})
        for employee in business_blueprint.get("employees", []):
            tasks = employee.get("tasks", [])
            task_specs = [{
                "task_id": task["task_id"],
                "description": task["description"],
                "execution_mode": task["execution_mode"],
                "app_type": task["app_blueprint"]["app_type"],
                "collaboration_plan": task["collaboration_plan"],
                "safety_gate": task["app_blueprint"]["safety_gate"]
            } for task in tasks]
            modes = sorted({task["execution_mode"] for task in tasks})
            role_slug = employee["role_id"].lower()
            jobs.append({
                "job_id": f"VIBE-{business_blueprint['business_id']}-{role_slug}",
                "target_engine": "buddy_local_vibe_coder",
                "role_id": employee["role_id"],
                "role_title": employee["role_title"],
                "execution_mode": modes[0] if len(modes) == 1 else "HUMAN_AI_COPILOT",
                "execution_modes": modes,
                "tasks": task_specs,
                "data_contract": schema,
                "business_knowledge_graph": graph,
                "vibe_prompt": (
                    f"Build a local-first role workspace for {employee['role_title']} at "
                    f"{business_blueprint['company_name']} in {business_blueprint['industry']}. "
                    f"Implement these owner-supplied tasks as a reviewable application: "
                    f"{json.dumps(task_specs, sort_keys=True)}. "
                    f"Use this approved business context: {json.dumps(graph, sort_keys=True)}. "
                    "Use synthetic fixtures only. Keep human approvals for external writes, "
                    "do not execute payments or messages, and do not actuate robots."
                ),
                "safety_gate": "DRAFT_ONLY_NO_EXTERNAL_WRITES_NO_ROBOT_ACTUATION",
                "source_review_required": True
            })
        return jobs
