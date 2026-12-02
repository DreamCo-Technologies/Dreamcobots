"""Vibe Studio endpoint for creating review-only business app scaffolds."""
from __future__ import annotations

import hmac
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from tools.dreamco_factory_cli import run_one_step_factory

router = APIRouter(prefix="/api/vibe-studio", tags=["Business App Factory"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_SUFFIXES = {".csv", ".zip"}
MAX_ROLES_JSON_BYTES = 1024 * 1024

@router.post("/generate-business-apps")
async def generate_business_apps(
    company_name: str = Form(...),
    industry: str = Form("General Business"),
    roles_json: str = Form(...),
    business_context_json: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    artifact: Optional[UploadFile] = File(None),
    approval_token: str = Header(alias="X-DreamCo-Business-Approval"),
):
    expected_approval = os.getenv("DREAMCO_BUSINESS_FACTORY_TOKEN")
    if not expected_approval or not hmac.compare_digest(approval_token, expected_approval):
        raise HTTPException(status_code=403, detail="Business factory authorization is required")
    temp_dir = None
    try:
        if len(roles_json.encode("utf-8")) > MAX_ROLES_JSON_BYTES:
            raise HTTPException(status_code=413, detail="Role/task definition exceeds 1 MiB limit")
        roles = json.loads(roles_json)
        if business_context_json and len(business_context_json.encode("utf-8")) > MAX_ROLES_JSON_BYTES:
            raise HTTPException(status_code=413, detail="Business knowledge graph exceeds 1 MiB limit")
        business_context = json.loads(business_context_json) if business_context_json else None
        if business_context is not None and not isinstance(business_context, dict):
            raise HTTPException(status_code=422, detail="business_context_json must be a JSON object")
        if not isinstance(roles, list) or not roles or len(roles) > 200 or not all(isinstance(role, dict) for role in roles):
            raise HTTPException(status_code=422, detail="roles_json must be an array of 1-200 role objects")
        for role in roles:
            tasks = role.get("raw_tasks", role.get("tasks", []))
            if not isinstance(tasks, list) or len(tasks) > 1000:
                raise HTTPException(status_code=422, detail="Each role must contain at most 1,000 task objects")
        drop_path = None
        if artifact and artifact.filename:
            suffix = Path(artifact.filename).suffix.lower()
            if suffix not in ALLOWED_SUFFIXES:
                raise HTTPException(status_code=415, detail="Only CSV and ZIP uploads are accepted")
            payload = await artifact.read(MAX_UPLOAD_BYTES + 1)
            if len(payload) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="Upload exceeds 10 MiB limit")
            temp_dir = Path(tempfile.mkdtemp(prefix="dreamco_business_"))
            drop_path = temp_dir / ("input" + suffix)
            drop_path.write_bytes(payload)
        result = run_one_step_factory(
            company_name=company_name, industry=industry, roles_json=roles,
            source_path=str(drop_path) if drop_path else None, description=description,
            business_context=business_context
        )
        result["vibe_jobs"] = json.loads((Path(result["output_folder"]) / "vibe_coding_queue.json").read_text(encoding="utf-8")) if result.get("output_folder") else []
        return result
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="roles_json is not valid JSON") from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        if temp_dir:
            shutil.rmtree(temp_dir, ignore_errors=True)
