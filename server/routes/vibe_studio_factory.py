"""Vibe Studio endpoint for review-only business and role app compilation."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from buddy_os.builders.vibe_engine import BuddyVibeEngine, VibeBuildRequest
from tools.dreamco_factory_cli import run_one_step_factory

router = APIRouter(prefix="/api/vibe-studio", tags=["Business App Factory"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_SUFFIXES = {".csv", ".zip"}
MAX_ROLES_JSON_BYTES = 1024 * 1024
MAX_ROLES = 50
MAX_TOTAL_TASKS = 1000
MAX_PROJECT_FILES = 1000
MAX_PROJECT_BYTES = 50 * 1024 * 1024
MAX_BUNDLE_FILES = 500
MAX_BUNDLE_BYTES = 50 * 1024 * 1024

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
    business_dir = None
    generated_workspaces: list[Path] = []
    completed = False
    try:
        if len(roles_json.encode("utf-8")) > MAX_ROLES_JSON_BYTES:
            raise HTTPException(status_code=413, detail="Role/task definition exceeds 1 MiB limit")
        roles = json.loads(roles_json)
        if business_context_json and len(business_context_json.encode("utf-8")) > MAX_ROLES_JSON_BYTES:
            raise HTTPException(status_code=413, detail="Business knowledge graph exceeds 1 MiB limit")
        business_context = json.loads(business_context_json) if business_context_json else None
        if business_context is not None and not isinstance(business_context, dict):
            raise HTTPException(status_code=422, detail="business_context_json must be a JSON object")
        if not isinstance(roles, list) or not roles or len(roles) > MAX_ROLES or not all(isinstance(role, dict) for role in roles):
            raise HTTPException(status_code=422, detail=f"roles_json must be an array of 1-{MAX_ROLES} role objects")
        total_tasks = 0
        for role in roles:
            tasks = role.get("raw_tasks", role.get("tasks", []))
            if not isinstance(tasks, list):
                raise HTTPException(status_code=422, detail="Each role's tasks must be a JSON array")
            total_tasks += len(tasks)
        if total_tasks > MAX_TOTAL_TASKS:
            raise HTTPException(status_code=422, detail=f"Business intake is limited to {MAX_TOTAL_TASKS} tasks")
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

        receipt = run_one_step_factory(
            company_name=company_name, industry=industry, roles_json=roles,
            source_path=str(drop_path) if drop_path else None, description=description,
            business_context=business_context,
            output_dir=os.getenv("DREAMCO_GENERATED_BUSINESSES", "generated_businesses")
        )
        bundle_root = Path(os.getenv("DREAMCO_GENERATED_BUSINESSES", "generated_businesses")).resolve()
        business_dir = (bundle_root / receipt["business_id"]).resolve()
        if bundle_root not in business_dir.parents or not business_dir.is_dir():
            raise HTTPException(status_code=500, detail="Generated business bundle escaped its configured output root")
        queue_path = business_dir / "vibe_coding_queue.json"
        jobs = json.loads(queue_path.read_text(encoding="utf-8"))
        vibe_root = Path(os.getenv("DREAMCO_VIBE_BUILDS_ROOT", "workspace/builds")).resolve()
        engine = BuddyVibeEngine(output_root=vibe_root)
        vibe_projects = []
        for job in jobs:
            domain = "robotics" if "ROBOT_PHYSICAL" in job.get("execution_modes", []) else "software"
            project_name = f"{job['role_id']}_{receipt['business_id'][:8]}"
            artifact_result = engine.build(VibeBuildRequest(
                project_name=project_name,
                domain=domain,
                vibe_prompt=job["vibe_prompt"],
                constraints=[
                    "review-only scaffold; no generated code execution",
                    "no external writes, payments, or outbound messages",
                    "no robot actuation; simulation/prototype artifacts only",
                    "human approval required for consequential decisions"
                ]
            ))
            workspace = Path(artifact_result.workspace_path).resolve()
            if not workspace.is_relative_to(vibe_root) or not workspace.is_dir():
                raise HTTPException(status_code=500, detail="Vibe engine output escaped its configured workspace")
            generated_workspaces.append(workspace)
            total_bytes = 0
            file_count = 0
            for item in workspace.rglob("*"):
                if item.is_symlink():
                    raise HTTPException(status_code=400, detail="Vibe engine output contains a symlink")
                if item.is_file():
                    file_count += 1
                    total_bytes += item.stat().st_size
            if file_count > MAX_PROJECT_FILES or total_bytes > MAX_PROJECT_BYTES:
                raise HTTPException(status_code=413, detail="Generated Vibe project exceeds bundle limits")
            role_slug = job["role_id"].lower()
            destination = (business_dir / "vibe_projects" / role_slug).resolve()
            if not destination.is_relative_to(business_dir):
                raise HTTPException(status_code=400, detail="Unsafe Vibe project destination")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(workspace, destination)
            vibe_projects.append({
                "role_id": job["role_id"],
                "role_title": job["role_title"],
                "domain": domain,
                "project_slug": workspace.name.replace("-", "_"),
                "download_url": f"/api/vibe/download/{domain}/{workspace.name.replace('-', '_')}",
                "bundle_path": destination.relative_to(business_dir).as_posix(),
                "verification_status": artifact_result.verification_status,
                "evidence_sha256": artifact_result.evidence_sha256
            })

        manifest = {}
        bundle_bytes = 0
        for path in sorted(p for p in business_dir.rglob("*") if p.is_file() and p.name != "build_receipt.json"):
            if path.is_symlink():
                raise HTTPException(status_code=400, detail="Business bundle contains a symlink")
            content = path.read_bytes()
            bundle_bytes += len(content)
            if len(manifest) >= MAX_BUNDLE_FILES or bundle_bytes > MAX_BUNDLE_BYTES:
                raise HTTPException(status_code=413, detail="Business app bundle exceeds 500-file or 50 MiB publish limits")
            manifest[path.relative_to(business_dir).as_posix()] = hashlib.sha256(content).hexdigest()
        build_hash = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        receipt["vibe_projects"] = vibe_projects
        receipt["files"] = manifest
        receipt["build_hash"] = build_hash
        signing_key = os.getenv("DREAMCO_BUILD_SIGNING_KEY")
        signature_payload = {key: receipt[key] for key in (
            "status", "business_id", "generated_apps", "vibe_jobs_queued",
            "vibe_projects", "files", "build_hash", "execution_enabled"
        )}
        signature_body = json.dumps(signature_payload, sort_keys=True, separators=(",", ":")).encode()
        receipt["build_signature"] = hmac.new(signing_key.encode(), signature_body, hashlib.sha256).hexdigest() if signing_key else None
        (business_dir / "build_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        completed = True
        return receipt
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="A supplied JSON field or generated queue is invalid") from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        if not completed:
            if business_dir and business_dir.exists():
                shutil.rmtree(business_dir, ignore_errors=True)
            for workspace in generated_workspaces:
                shutil.rmtree(workspace, ignore_errors=True)
        if temp_dir:
            shutil.rmtree(temp_dir, ignore_errors=True)
