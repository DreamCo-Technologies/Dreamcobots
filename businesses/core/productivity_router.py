"""Evidence-first business task routing. Unknown tasks remain human-led/collaborative."""
from __future__ import annotations

import hashlib
import re
import uuid
from typing import Any

from businesses.core.canonical_taxonomy import CanonicalBusinessTaxonomy

VALID_MODES = {"AI_AUTONOMOUS", "HUMAN_AI_COPILOT", "ROBOT_PHYSICAL", "HUMAN_ONLY"}
PHYSICAL_HINTS = {"lift", "assemble", "pack", "weld", "deliver", "inspect", "sort", "clean", "move"}
DIGITAL_HINTS = {"invoice", "schedule", "quote", "data_entry", "report", "triage", "follow_up", "audit"}
HUMAN_RESERVED_HINTS = {"negotiate", "counsel", "counseling", "approve", "patient", "patient_care", "hire", "terminate"}

def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "_", value.lower()).strip("_")[:48] or "role"

class BusinessProductivityRouter:
    """Creates a task matrix without inventing O*NET mappings or productivity claims."""

    def __init__(self, taxonomy: CanonicalBusinessTaxonomy | None = None):
        self.taxonomy = taxonomy or CanonicalBusinessTaxonomy()

    def classify_task(self, task: dict[str, Any] | str) -> dict[str, Any]:
        raw = task if isinstance(task, str) else str(task.get("description", ""))
        normalized = raw.lower().replace("-", "_").replace("/", " ")
        words = set(re.findall(r"[a-z_]+", normalized))
        supplied_mode = task.get("execution_mode") if isinstance(task, dict) else None
        if supplied_mode in VALID_MODES:
            mode = supplied_mode
            rationale = "Explicit owner-selected planning mode; robot capabilities, site safety case, interlocks, and external-write permissions still require independent verification before execution."
        elif words & HUMAN_RESERVED_HINTS:
            mode = "HUMAN_ONLY"
            rationale = "Task contains a consequential human judgment or care decision; automation may assist only with permitted preparation."
        elif words & PHYSICAL_HINTS or "inspect_part" in words:
            mode = "HUMAN_AI_COPILOT"
            rationale = "Physical work detected; keep human-supervised until a robot capability reference, site safety case, and interlocks are independently verified."
        elif words & DIGITAL_HINTS:
            mode = "HUMAN_AI_COPILOT"
            rationale = "Digital workflow may be prepared or automated, but external writes require an explicit authorization policy."
        else:
            mode = "HUMAN_AI_COPILOT"
            rationale = "Insufficient evidence for autonomous routing; default to human-supervised assistance."
        return {
            "execution_mode": mode,
            "execution_rationale": rationale,
            "collaboration_plan": {
                "human": "Owns decisions, approvals, exceptions, and safety boundaries.",
                "ai": "Organizes information, drafts outputs, validates constraints, and records evidence.",
                "robot": "No physical actuation unless a verified capability and safety interlocks are configured."
            },
            "app_type": {
                "ROBOT_PHYSICAL": "Robot Fleet & Safety Console",
                "AI_AUTONOMOUS": "Authorized Workflow Automation Console",
                "HUMAN_ONLY": "Human Decision Support Workspace",
                "HUMAN_AI_COPILOT": "Role-Specific AI Copilot Workspace"
            }[mode]
        }

    def organize_business(self, company_name: str, industry: str, roles: list[dict[str, Any]],
                          divisions_mapped: list[str] | None = None,
                          business_context: dict[str, Any] | None = None) -> dict[str, Any]:
        if not company_name.strip() or not industry.strip():
            raise ValueError("company_name and industry are required")
        if not roles:
            raise ValueError("At least one explicitly supplied employee role is required")
        if business_context is not None and not isinstance(business_context, dict):
            raise ValueError("business_context must be an object")
        context = business_context or {}
        if not isinstance(context, dict):
            raise ValueError("business_context must be an object")
        allowed_context_keys = {"workflow_summary", "departments", "approved_tools", "sops", "revenue_bottlenecks", "workflow_edges"}
        if set(context) - allowed_context_keys:
            raise ValueError("business_context contains unsupported fields")
        if not all(isinstance(context.get(key, []), list) for key in allowed_context_keys - {"workflow_summary"}):
            raise ValueError("Business graph collections must be JSON arrays")
        if context.get("workflow_summary") is not None and (not isinstance(context.get("workflow_summary"), str) or len(context["workflow_summary"]) > 8000):
            raise ValueError("workflow_summary must be a string of at most 8,000 characters")
        required_graph_fields = {
            "departments": {"department_id", "name"},
            "approved_tools": {"tool_id", "name", "approval_status"},
            "sops": {"sop_id", "title", "steps"},
            "revenue_bottlenecks": {"bottleneck_id", "description"},
            "workflow_edges": {"from_node", "to_node", "relationship"}
        }
        for collection, required in required_graph_fields.items():
            if any(not isinstance(item, dict) or not required.issubset(item) for item in context.get(collection, [])):
                raise ValueError(f"Each {collection} item must include: {', '.join(sorted(required))}")
        if any(item.get("approval_status") not in {"approved", "pending_review", "blocked"} for item in context.get("approved_tools", [])):
            raise ValueError("approved_tools approval_status must be approved, pending_review, or blocked")
        if any(not isinstance(item.get("steps"), list) for item in context.get("sops", [])):
            raise ValueError("Each SOP steps field must be a JSON array")
        division_resolutions = []
        for value in divisions_mapped or []:
            division_resolutions.append(self.taxonomy.resolve_masterbot(value))
        employees = []
        seen_role_ids = set()
        for role in roles:
            role_id = str(role.get("role_id", "")).strip()
            role_title = str(role.get("role_title", "")).strip()
            if not role_id or not role_title:
                raise ValueError("Each role requires role_id and role_title")
            normalized_role_id = _slug(role_id).upper()
            if normalized_role_id in seen_role_ids:
                raise ValueError(f"Duplicate role_id after normalization: {normalized_role_id}")
            seen_role_ids.add(normalized_role_id)
            role_mapping = None
            if role.get("masterbot_id") is not None:
                role_mapping = self.taxonomy.resolve_masterbot(role["masterbot_id"])
            elif role.get("domain_id"):
                role_mapping = self.taxonomy.resolve_domain(str(role["domain_id"]))
            tasks = []
            raw_tasks = role.get("raw_tasks", role.get("tasks", []))
            if not isinstance(raw_tasks, list):
                raise ValueError(f"Tasks for {role_id} must be a list")
            for index, raw in enumerate(raw_tasks, start=1):
                item = raw if isinstance(raw, dict) else {"description": str(raw)}
                description = str(item.get("description", "")).strip()
                if not description:
                    continue
                route = self.classify_task(item)
                task_key = hashlib.sha256(f"{role_id}|{index}|{description}".encode()).hexdigest()[:12]
                onet_evidence = None
                onet_task_id = item.get("onet_task_id")
                onet_soc_code = item.get("onet_soc_code") or role.get("onet_soc_code")
                if onet_task_id and onet_soc_code:
                    onet_evidence = self.taxonomy.lookup_onet_task(str(onet_soc_code), str(onet_task_id))
                tasks.append({
                    "task_id": f"{_slug(role_id)}_{task_key}",
                    "description": description,
                    "onet_task_id": onet_task_id,
                    "onet_evidence": onet_evidence,
                    "frequency": item.get("frequency", "unknown") if item.get("frequency", "unknown") in {"continuous", "daily", "weekly", "monthly", "ad_hoc", "unknown"} else "unknown",
                    "evidence_status": item.get("evidence_status", "user_supplied") if item.get("evidence_status", "user_supplied") in {"user_supplied", "source_verified", "inferred_review_required"} else "inferred_review_required",
                    "execution_mode": route["execution_mode"],
                    "execution_rationale": route["execution_rationale"],
                    "division_owner": role_mapping.get("masterbot_id") if role_mapping and role_mapping.get("primary_domain_owner") else None,
                    "collaborator_masterbot_id": role_mapping.get("masterbot_id") if role_mapping and not role_mapping.get("primary_domain_owner") else None,
                    "division_mapping": role_mapping,
                    "productivity_gain_pct": None,
                    "collaboration_plan": route["collaboration_plan"],
                    "app_blueprint": {
                        "app_name": f"{role_title} - {route['app_type']}",
                        "app_type": route["app_type"],
                        "inputs": item.get("inputs", []),
                        "outputs": item.get("outputs", []),
                        "safety_gate": "FAIL_CLOSED_HUMAN_APPROVAL_FOR_EXTERNAL_WRITES_AND_PHYSICAL_ACTION"
                    }
                })
            employees.append({
                "role_id": normalized_role_id,
                "role_title": role_title,
                "onet_soc_code": role.get("onet_soc_code"),
                "division_mapping": role_mapping,
                "tasks": tasks
            })
        return {
            "schema_version": "1.0",
            "business_id": uuid.uuid4().hex,
            "company_name": company_name.strip(),
            "industry": industry.strip(),
            "divisions_mapped": division_resolutions,
            "business_knowledge_graph": {
                "workflow_summary": context.get("workflow_summary", ""),
                "departments": context.get("departments", []),
                "approved_tools": context.get("approved_tools", []),
                "sops": context.get("sops", []),
                "revenue_bottlenecks": context.get("revenue_bottlenecks", []),
                "workflow_edges": context.get("workflow_edges", [])
            },
            "source_evidence": [],
            "employees": employees
        }
