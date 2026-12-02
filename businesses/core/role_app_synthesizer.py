"""Generate inert, reviewable FastAPI app scaffolds; never perform real-world actions."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "_", value.lower()).strip("_")
    if not slug or slug in {".", ".."}:
        raise ValueError("Unsafe role identifier")
    return slug[:64]

class RoleAppSynthesizer:
    def __init__(self, output_root: Path):
        self.output_root = Path(output_root).resolve()

    def build_apps_for_business(self, blueprint: dict[str, Any]) -> list[str]:
        business_id = str(blueprint.get("business_id", ""))
        if not re.fullmatch(r"[a-f0-9]{32}", business_id):
            raise ValueError("business_id must be a 32-character opaque identifier")
        biz_dir = (self.output_root / business_id).resolve()
        if self.output_root not in biz_dir.parents:
            raise ValueError("Output path escaped configured root")
        biz_dir.mkdir(parents=True, exist_ok=True)
        (biz_dir / "business_knowledge.json").write_text(
            json.dumps(blueprint, indent=2, sort_keys=True), encoding="utf-8"
        )
        generated: list[str] = []
        for employee in blueprint.get("employees", []):
            role_dir = (biz_dir / _safe_slug(employee["role_id"])).resolve()
            if biz_dir not in role_dir.parents:
                raise ValueError("Role path escaped business directory")
            role_dir.mkdir(parents=True, exist_ok=True)
            tasks = employee.get("tasks", [])
            safe_tasks = [{
                "task_id": t["task_id"],
                "description": t["description"],
                "execution_mode": t["execution_mode"],
                "safety_gate": t["app_blueprint"]["safety_gate"]
            } for t in tasks]
            source = '''from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Any

app = FastAPI(title=APP_TITLE, description="Generated scaffold: review and configure before use.")

class TaskDraft(BaseModel):
    task_id: str
    payload: dict[str, Any] = Field(default_factory=dict)
    approved_by_human: bool = False

@app.get("/health")
def health():
    return {"status": "scaffold_ready", "execution_enabled": False}

@app.get("/tasks")
def tasks():
    return TASKS

@app.post("/prepare")
def prepare_task(data: TaskDraft):
    task = next((item for item in TASKS if item["task_id"] == data.task_id), None)
    if task is None:
        raise HTTPException(status_code=404, detail="Unknown task")
    return {
        "status": "DRAFT_ONLY",
        "execution_enabled": False,
        "requires_policy_review": True,
        "task": task,
        "payload_received": data.payload,
        "human_approval_received": data.approved_by_human
    }

APP_TITLE = APP_TITLE_VALUE
TASKS = TASKS_VALUE
'''.replace("APP_TITLE", "APP_TITLE").replace("APP_TITLE_VALUE", json.dumps(f"{blueprint.get('company_name','Business')} - {employee['role_title']}"))
            # Replace placeholders as JSON literals; generated app only prepares drafts.
            source = source.replace("TASKS_VALUE", json.dumps(safe_tasks, ensure_ascii=False))
            source = source.replace("APP_TITLE = APP_TITLE", "APP_TITLE = " + json.dumps(f"{blueprint.get('company_name','Business')} - {employee['role_title']}"))
            path = role_dir / "app.py"
            path.write_text(source, encoding="utf-8")
            generated.append(str(path))
        return generated
