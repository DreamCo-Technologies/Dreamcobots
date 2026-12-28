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
            safe_tasks = [{
                "task_id": task["task_id"],
                "description": task["description"],
                "execution_mode": task["execution_mode"],
                "safety_gate": task["app_blueprint"]["safety_gate"]
            } for task in employee.get("tasks", [])]
            title = json.dumps(f"{blueprint.get('company_name', 'Business')} - {employee['role_title']}")
            tasks_json = json.dumps(safe_tasks, ensure_ascii=False)
            source = f'''from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Any

APP_TITLE = {title}
TASKS = {tasks_json}
app = FastAPI(title=APP_TITLE, description="Generated scaffold: review and configure before use.")

class TaskDraft(BaseModel):
    task_id: str
    payload: dict[str, Any] = Field(default_factory=dict)
    approved_by_human: bool = False

@app.get("/health")
def health():
    return {{"status": "scaffold_ready", "execution_enabled": False}}

@app.get("/tasks")
def tasks():
    return TASKS

@app.post("/prepare")
def prepare_task(data: TaskDraft):
    task = next((item for item in TASKS if item["task_id"] == data.task_id), None)
    if task is None:
        raise HTTPException(status_code=404, detail="Unknown task")
    return {{
        "status": "DRAFT_ONLY",
        "execution_enabled": False,
        "requires_policy_review": True,
        "task": task,
        "payload_received": data.payload,
        "human_approval_received": data.approved_by_human
    }}
'''
            compile(source, str(role_dir / "app.py"), "exec")
            path = role_dir / "app.py"
            path.write_text(source, encoding="utf-8")
            (role_dir / "requirements.txt").write_text(
                "fastapi>=0.115,<1.0\nuvicorn[standard]>=0.30,<1.0\npydantic>=2.8,<3.0\n",
                encoding="utf-8"
            )
            (role_dir / "README.md").write_text(
                "# Generated Role App\n\n"
                "This is a review-only scaffold. It prepares task drafts and does not execute external writes or robot motion.\n\n"
                "Install dependencies with python -m pip install -r requirements.txt, then run "
                "uvicorn app:app --host 127.0.0.1 --port 8000. Review authentication, authorization, "
                "data retention, and business rules before exposing this service.\n",
                encoding="utf-8"
            )
            generated.append(str(path))
        return generated
