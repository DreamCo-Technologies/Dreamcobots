"""Compact, beginner-friendly read/inspection routes for Buddy's governed platform."""
from __future__ import annotations

import os
import hmac
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from buddy.core.platform_spine import BuddyPlatformEngine, GateBlocked

router = APIRouter(prefix="/api/v1/buddy", tags=["Buddy Platform"])

def require_platform_admin(x_buddy_platform_token: str | None = Header(default=None)) -> str:
    expected = os.getenv("BUDDY_PLATFORM_ADMIN_TOKEN", "")
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="Platform admin token is not configured.")
    if not x_buddy_platform_token:
        raise HTTPException(status_code=401, detail="X-Buddy-Platform-Token is required.")
    if not hmac.compare_digest(x_buddy_platform_token, expected):
        raise HTTPException(status_code=403, detail="Platform admin token is invalid.")
    return "platform-admin"
ROOT = Path(os.getenv("BUDDY_REPO_ROOT", ".")).resolve()
DB = Path(os.getenv("BUDDY_PLATFORM_DB", "artifacts/telemetry/buddy_platform.db"))
engine = BuddyPlatformEngine(DB, ROOT)

class DatasetIngestRequest(BaseModel):
    division_id: str = Field(min_length=1, max_length=128)
    train_file: str
    holdout_file: str
    license_id: str

class CurriculumCompileRequest(BaseModel):
    registry_file: str = "config/generated/canonical-120-division-catalog.json"

class CodeTrustRequest(BaseModel):
    source_file: str

class TrainingReadinessRequest(BaseModel):
    division_id: str = Field(min_length=1, max_length=128)
    readiness_config: str
    estimated_cost_usd: float = Field(ge=0)
    estimated_gpu_hours: float = Field(ge=0)

class RuntimeInferenceRequest(BaseModel):
    model_id: str
    division_id: str
    principal_id: str
    prompt: str = Field(min_length=1, max_length=32000)
    approval_file: str

class ModelRegisterRequest(BaseModel):
    model_id: str
    division_id: str
    category: str
    base_model: str
    artifact_file: str
    artifact_uri: str
    eval_pass_rate: float = Field(ge=0, le=1)
    min_pass_rate: float = Field(default=0.85, ge=0, le=1)
    readiness_config: str
    estimated_cost_usd: float = Field(ge=0)
    estimated_gpu_hours: float = Field(ge=0)

def _run(call):
    try:
        result = call()
        return result.to_dict() if hasattr(result, "to_dict") else result
    except GateBlocked as exc:
        raise HTTPException(status_code=423, detail={"status":"BLOCKED","reason":str(exc)}) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.get("/status")
def platform_status(_: str = Depends(require_platform_admin)):
    return _run(engine.status)

@router.get("/health")
def platform_health():
    try:
        engine._require_identity()
        return {"status":"READY","commit_sha":engine.commit_sha,"ledger":"sqlite-wal"}
    except GateBlocked as exc:
        return {"status":"NOT_READY","reason":str(exc)}

@router.post("/datasets/ingest")
def ingest_dataset(req: DatasetIngestRequest, _: str = Depends(require_platform_admin)):
    return _run(lambda:engine.ingest_dataset(req.division_id,req.train_file,req.holdout_file,req.license_id))

@router.post("/curriculum/compile")
def compile_curriculum(req: CurriculumCompileRequest, _: str = Depends(require_platform_admin)):
    return _run(lambda:engine.compile_curriculum(req.registry_file))

@router.post("/repo/inspect")
def inspect_repository(_: str = Depends(require_platform_admin)):
    return _run(engine.inspect_repository)

@router.post("/security/scan/repository")
def scan_repository_code(_: str = Depends(require_platform_admin)):
    return _run(engine.scan_repository_code_trust)

@router.post("/security/scan")
def scan_code(req: CodeTrustRequest, _: str = Depends(require_platform_admin)):
    return _run(lambda:engine.scan_code_trust(req.source_file))

@router.post("/training/readiness")
def evaluate_training_readiness(req: TrainingReadinessRequest, _: str = Depends(require_platform_admin)):
    return _run(lambda:engine.evaluate_training_readiness(req.division_id,req.readiness_config,
        req.estimated_cost_usd,req.estimated_gpu_hours))

@router.post("/models/register")
def register_model(req: ModelRegisterRequest, _: str = Depends(require_platform_admin)):
    return _run(lambda:engine.register_model(req.model_id,req.division_id,req.category,
        req.base_model,req.artifact_file,req.artifact_uri,req.eval_pass_rate,req.readiness_config,req.estimated_cost_usd,req.estimated_gpu_hours,req.min_pass_rate))

@router.post("/runtime/infer")
def run_local_inference(req: RuntimeInferenceRequest, _: str = Depends(require_platform_admin)):
    return _run(lambda:engine.probe_provider_runtime(req.model_id,req.division_id,
        req.principal_id,req.prompt,req.approval_file))

@router.post("/tests/run")
def run_test_matrix(_: str = Depends(require_platform_admin)):
    return _run(engine.run_test_matrix)

@router.post("/certify")
def certify_system(_: str = Depends(require_platform_admin)):
    return _run(engine.certify)
