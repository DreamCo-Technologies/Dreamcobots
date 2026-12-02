"""Privacy-preserving bridge from reverse-engineering observations to Vibe jobs."""
from __future__ import annotations

import hashlib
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
        for employee in business_blueprint.get("employees", []):
            for task in employee.get("tasks", []):
                jobs.append({
                    "job_id": f"VIBE-{business_blueprint['business_id']}-{task['task_id']}",
                    "target_engine": "buddy_local_vibe_coder",
                    "role_title": employee["role_title"],
                    "execution_mode": task["execution_mode"],
                    "data_contract": schema,
                    "vibe_prompt": (
                        f"Create a local-first {task['app_blueprint']['app_type']} for "
                        f"{employee['role_title']}. Implement only the task specification: "
                        f"{task['description']}. Preserve the safety gate and use synthetic fixtures."
                    ),
                    "safety_gate": "FAIL_CLOSED_HUMAN_APPROVAL",
                    "source_review_required": True
                })
        return jobs
