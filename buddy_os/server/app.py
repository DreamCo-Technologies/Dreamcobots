"""Local API for Buddy's Vibe Coding Studio and governed offline fleet dispatch.

The API scaffolds and exports projects and exposes read-only/sandbox fleet tasks.
It does not execute generated project code, dispatch production missions, or
certify divisions or designs.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
import zipfile
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from buddy.api.ai_law_router import router as buddy_ai_law_router
from buddy.api.model_hub_app import create_model_hub_wsgi_app
from buddy.api.platform_routes import router as buddy_platform_router
from buddy.fleet_runtime.executor import FleetExecutor
from buddy.fleet_runtime.semantic_router import route_candidates
from buddy_os.builders.vibe_engine import DOMAINS, BuddyVibeEngine, VibeBuildRequest
from buddy_os.server.civic_navigator_api import router as civic_navigator_router
from buddy_os.server.division_registry_api import division_router
from buddy_os.server.duplex_gateway import duplex_router
from buddy_os.server.governed_receipts_api import governed_receipts_router
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from server.routes.github_branch_publisher import router as business_publisher_router
from server.routes.vibe_studio_factory import router as business_factory_router
from starlette.middleware.wsgi import WSGIMiddleware

from buddy_cache_backends import (
    RedisPgVectorCacheAdapter,
    validate_pgvector_schema_state,
)
from buddy_cache_crypto import build_aesgcm_callbacks
from buddy_cache_embeddings import LocalONNXEmbedder, LocalSentenceTransformerEmbedder
from buddy_cache_fastapi import (
    BuddyCacheIdentityMiddleware,
    CacheSavingsLedger,
    build_cache_scope,
    create_cache_savings_router,
    run_cached_inference,
    run_cached_provider_completion,
)
from buddy_semantic_cache import IntelligentTokenCache

app = FastAPI(
    title="DreamCo Buddy OS — Local Vibe Coding Studio",
    description="Local project scaffolding, safe ZIP export, and governed offline fleet API.",
    version="1.3.0",
)
app.include_router(business_factory_router)
app.include_router(business_publisher_router)
app.include_router(division_router)
app.include_router(duplex_router)
app.include_router(civic_navigator_router)
app.include_router(governed_receipts_router)
app.include_router(buddy_platform_router)
app.include_router(buddy_ai_law_router)

# The local SQLite cache is the zero-cost default. An optional embedder is loaded
# only from an already-present local model directory; no model download is attempted.
_CACHE_MODEL_DIR = os.getenv("BUDDY_CACHE_EMBEDDING_MODEL_DIR")
_CACHE_ENCRYPTION_KEY = os.getenv("BUDDY_CACHE_ENCRYPTION_KEY")
_cache_protect_fn = None
_cache_unprotect_fn = None
if _CACHE_ENCRYPTION_KEY:
    _cache_protect_fn, _cache_unprotect_fn = build_aesgcm_callbacks(
        _CACHE_ENCRYPTION_KEY
    )
_cache_embedder = None
if _CACHE_MODEL_DIR:
    _backend = os.getenv("BUDDY_CACHE_EMBEDDER_BACKEND", "onnx").lower()
    if _backend == "onnx":
        _cache_embedder = LocalONNXEmbedder(_CACHE_MODEL_DIR)
    elif _backend == "sentence-transformers":
        _cache_embedder = LocalSentenceTransformerEmbedder(
            _CACHE_MODEL_DIR, backend="onnx"
        )
    else:
        raise RuntimeError(
            "BUDDY_CACHE_EMBEDDER_BACKEND must be onnx or sentence-transformers"
        )

token_cache = IntelligentTokenCache(
    db_path=os.getenv(
        "BUDDY_CACHE_SQLITE_PATH", "artifacts/cache/buddy_semantic_cache.sqlite3"
    ),
    embed_fn=_cache_embedder,
    protect_fn=_cache_protect_fn,
    unprotect_fn=_cache_unprotect_fn,
)
savings_redis = None
if os.getenv("BUDDY_CACHE_REDIS_URL"):
    try:
        from redis.asyncio import Redis

        savings_redis = Redis.from_url(
            os.environ["BUDDY_CACHE_REDIS_URL"],
            decode_responses=False,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Install requirements-cache-optional.txt for shared Redis savings telemetry"
        ) from exc
cache_savings_ledger = CacheSavingsLedger(
    db_path=os.getenv(
        "BUDDY_CACHE_SAVINGS_DB", "artifacts/telemetry/buddy_cache_savings.sqlite3"
    ),
    redis_client=savings_redis,
)
app.state.buddy_token_cache = token_cache
app.state.buddy_cache_backend = "sqlite"
app.state.buddy_cache_embedder = _cache_embedder
app.state.buddy_cache_savings_ledger = cache_savings_ledger
app.state.buddy_cache_scope_factory = build_cache_scope
app.state.buddy_run_cached_inference = run_cached_inference
app.state.buddy_run_cached_provider_completion = run_cached_provider_completion
app.add_middleware(BuddyCacheIdentityMiddleware)
app.include_router(create_cache_savings_router(cache_savings_ledger))


@app.on_event("startup")
async def configure_distributed_cache_backend():
    """Opt into Redis/pgvector only when every required setting is explicit."""
    redis_url = os.getenv("BUDDY_CACHE_REDIS_URL")
    postgres_dsn = os.getenv("BUDDY_CACHE_POSTGRES_DSN")
    if not postgres_dsn:
        return
    if not redis_url:
        raise RuntimeError(
            "BUDDY_CACHE_REDIS_URL is required when distributed PostgreSQL cache is enabled"
        )
    if _cache_embedder is None:
        raise RuntimeError(
            "Distributed semantic cache requires a preinstalled local embedding model"
        )
    try:
        dimensions = int(os.environ["BUDDY_CACHE_EMBEDDING_DIMENSIONS"])
        pool_max = int(os.getenv("BUDDY_CACHE_POSTGRES_POOL_MAX", "10"))
        import asyncpg
    except (ImportError, KeyError, ValueError) as exc:
        raise RuntimeError(
            "Install optional cache dependencies and configure embedding dimensions"
        ) from exc
    if not 1 <= pool_max <= 100:
        raise RuntimeError("BUDDY_CACHE_POSTGRES_POOL_MAX must be between 1 and 100")
    redis_async = savings_redis
    if redis_async is None:
        from redis.asyncio import Redis

        redis_async = Redis.from_url(
            redis_url,
            decode_responses=False,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    postgres_pool = None
    distributed = None
    try:
        postgres_pool = await asyncpg.create_pool(
            postgres_dsn, min_size=1, max_size=pool_max
        )
        distributed = RedisPgVectorCacheAdapter(
            redis_async,
            postgres_pool,
            embed_fn=_cache_embedder,
            vector_dimensions=dimensions,
            close_clients=True,
            protect_fn=_cache_protect_fn,
            unprotect_fn=_cache_unprotect_fn,
        )
        async with postgres_pool.acquire() as connection:
            schema_state = await connection.fetchrow(
                """SELECT
                EXISTS(SELECT 1 FROM pg_extension WHERE extname='vector') AS vector_extension,
                relation.relrowsecurity AS rls_enabled,
                relation.relforcerowsecurity AS rls_forced,
                (SELECT qual FROM pg_policies WHERE schemaname=current_schema()
                    AND tablename='buddy_semantic_cache'
                    AND policyname='buddy_semantic_cache_actor_scope') AS actor_policy_qual,
                (SELECT with_check FROM pg_policies WHERE schemaname=current_schema()
                    AND tablename='buddy_semantic_cache'
                    AND policyname='buddy_semantic_cache_actor_scope') AS actor_policy_check,
                (SELECT permissive FROM pg_policies WHERE schemaname=current_schema()
                    AND tablename='buddy_semantic_cache'
                    AND policyname='buddy_semantic_cache_actor_scope') AS actor_policy_permissive,
                (SELECT cmd FROM pg_policies WHERE schemaname=current_schema()
                    AND tablename='buddy_semantic_cache'
                    AND policyname='buddy_semantic_cache_actor_scope') AS actor_policy_command,
                (SELECT roles FROM pg_policies WHERE schemaname=current_schema()
                    AND tablename='buddy_semantic_cache'
                    AND policyname='buddy_semantic_cache_actor_scope') AS actor_policy_roles,
                (SELECT COUNT(*) FROM pg_policies WHERE schemaname=current_schema()
                    AND tablename='buddy_semantic_cache') AS policy_count,
                has_schema_privilege(current_user,current_schema(),'USAGE') AS can_use_schema,
                has_table_privilege(current_user,'buddy_semantic_cache','SELECT') AS can_select,
                has_table_privilege(current_user,'buddy_semantic_cache','INSERT') AS can_insert,
                has_table_privilege(current_user,'buddy_semantic_cache','UPDATE') AS can_update,
                has_table_privilege(current_user,'buddy_semantic_cache','DELETE') AS can_delete,
                has_sequence_privilege(current_user,
                    pg_get_serial_sequence('buddy_semantic_cache','id'),'USAGE') AS can_use_id_sequence,
                (SELECT COUNT(*) FROM information_schema.columns
                    WHERE table_schema=current_schema() AND table_name='buddy_semantic_cache'
                      AND column_name IN ('id','scope_hash','exact_hash','tenant_id','principal_id',
                        'division_id','freshness_key','response_payload','input_tokens','output_tokens',
                        'embedding','expires_at')) AS required_column_count,
                (SELECT format_type(attribute.atttypid, attribute.atttypmod)
                    FROM pg_attribute AS attribute
                    WHERE attribute.attrelid=to_regclass('buddy_semantic_cache')
                      AND attribute.attname='embedding' AND NOT attribute.attisdropped) AS embedding_type,
                EXISTS(SELECT 1 FROM pg_indexes WHERE schemaname=current_schema()
                    AND tablename='buddy_semantic_cache' AND indexname='idx_buddy_semantic_vector'
                    AND indexdef ILIKE '%USING hnsw%'
                    AND indexdef ILIKE '%vector_cosine_ops%') AS vector_index_ready
                FROM pg_class AS relation
                WHERE relation.oid=to_regclass('buddy_semantic_cache')"""
            )
        validate_pgvector_schema_state(schema_state, dimensions)
        # Schema creation is intentionally not automatic; reject privileged runtime roles.
        await distributed.verify_runtime_role()
    except Exception:
        if distributed is not None:
            await distributed.close()
        else:
            if postgres_pool is not None:
                await postgres_pool.close()
            await redis_async.aclose()
        raise
    app.state.buddy_token_cache = distributed
    app.state.buddy_cache_backend = "redis-pgvector"
    app.state.buddy_cache_redis_async = redis_async
    app.state.buddy_cache_postgres_pool = postgres_pool


@app.on_event("shutdown")
async def close_distributed_cache_backend():
    backend = getattr(app.state, "buddy_token_cache", None)
    if isinstance(backend, RedisPgVectorCacheAdapter):
        await backend.close()
    if savings_redis is not None and not isinstance(backend, RedisPgVectorCacheAdapter):
        await savings_redis.aclose()


app.mount("/model-hub", WSGIMiddleware(create_model_hub_wsgi_app()))

BUILDS_ROOT = Path(os.getenv("DREAMCO_VIBE_BUILDS_ROOT", "workspace/builds"))
DB_PATH = Path("artifacts/telemetry/buddy_evidence.db")
MAX_ARCHIVE_FILES = 1000
MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
PUBLIC_SLUG_RE = re.compile(r"^[a-z0-9_]{1,64}$")
SECRET_NAMES = {
    ".git",
    ".aws",
    ".ssh",
    ".docker",
    ".kube",
    ".azure",
    ".gcloud",
    ".terraform",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".pgpass",
    ".my.cnf",
    ".vault-token",
    "id_rsa",
    "id_ecdsa",
    "id_ed25519",
    "id_ed25519_sk",
    "terraform.tfstate",
    "terraform.tfstate.backup",
}


class MissionDispatchPayload(BaseModel):
    task_id: str = Field(
        default_factory=lambda: f"web-{uuid.uuid4().hex}", min_length=1, max_length=128
    )
    objective: str = Field(min_length=3, max_length=8000)
    target_division_id: str | None = Field(default=None, min_length=1, max_length=128)
    bot_slug: str | None = Field(default=None, min_length=1, max_length=128)
    context: dict = Field(default_factory=dict)
    action_level: str = Field(default="sandbox", pattern="^(read_only|sandbox)$")


def _record_receipt(record: dict) -> str:
    """Persist one local runtime receipt; the digest is integrity evidence, not a signature."""
    canonical = json.dumps(
        record, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )
    receipt_sha256 = sha256(canonical.encode("utf-8")).hexdigest()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS execution_receipts (
                receipt_sha256 TEXT PRIMARY KEY, task_id TEXT NOT NULL,
                division_id TEXT, division_name TEXT, status TEXT NOT NULL,
                quality_score REAL, latency_ms REAL NOT NULL, target_repo TEXT,
                timestamp_utc TEXT NOT NULL, receipt_json TEXT NOT NULL
            )"""
        )
        existing_columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(execution_receipts)"
            ).fetchall()
        }
        if "receipt_json" not in existing_columns:
            connection.execute(
                "ALTER TABLE execution_receipts ADD COLUMN receipt_json TEXT NOT NULL DEFAULT '{}'"
            )
        connection.execute(
            """INSERT OR REPLACE INTO execution_receipts
            (receipt_sha256, task_id, division_id, division_name, status,
             quality_score, latency_ms, target_repo, timestamp_utc, receipt_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                receipt_sha256,
                record["task_id"],
                record.get("division_id"),
                record.get("division_name"),
                record["status"],
                None,
                record["latency_ms"],
                "DreamCo-Technologies/Dreamcobots",
                record["timestamp_utc"],
                canonical,
            ),
        )
    return receipt_sha256


@app.get("/api/receipts")
def get_recent_receipts(limit: int = 25) -> list[dict]:
    safe_limit = max(1, min(int(limit), 100))
    if not DB_PATH.exists():
        return []
    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute(
                """SELECT receipt_sha256, task_id, division_id, division_name, status,
                          quality_score, latency_ms, target_repo, timestamp_utc
                   FROM execution_receipts ORDER BY timestamp_utc DESC LIMIT ?""",
                (safe_limit,),
            ).fetchall()
        except sqlite3.OperationalError:
            return []
    return [dict(row) for row in rows]


@app.post("/api/missions/dispatch")
def dispatch_mission(payload: MissionDispatchPayload) -> dict:
    """Run one policy-allowed bot task through the existing offline fleet runtime."""
    try:
        executor = FleetExecutor(env={})  # Disable live model calls in this local API.
        if payload.bot_slug:
            candidates = [payload.bot_slug]
        elif payload.target_division_id:
            candidates = sorted(
                slug
                for slug in executor.bots
                if executor.manifest(slug).get("division") == payload.target_division_id
            )
        else:
            ranked = route_candidates(payload.objective, top_k=10)
            candidates = [
                row["bot_id"][6:]
                for row in ranked["candidates"]
                if row.get("source_kind") == "canonical_fleet"
                and row.get("bot_id", "").startswith("FLEET_")
            ]

        selected = None
        for slug in candidates:
            if slug not in executor.bots:
                continue
            manifest = executor.manifest(slug)
            if (
                payload.target_division_id
                and manifest.get("division") != payload.target_division_id
            ):
                continue
            if manifest.get("run_policy") == "allowed":
                selected = slug
                break
        if selected is None:
            raise HTTPException(
                status_code=409,
                detail="No runnable, policy-allowed bot was found. No mission was executed.",
            )

        manifest = executor.manifest(selected)
        started = time.perf_counter()
        result = executor.run(
            selected,
            {
                "objective": payload.objective,
                "input": payload.context,
                "action_level": payload.action_level,
                "task_id": payload.task_id,
            },
            stamp=True,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        timestamp = datetime.now(UTC).isoformat()
        division_id = str(result.get("division") or manifest.get("division") or "")
        record = {
            "task_id": payload.task_id,
            "bot_slug": selected,
            "division_id": division_id,
            "division_name": division_id,
            "status": str(result.get("status") or "unknown"),
            "mode": result.get("mode"),
            "latency_ms": latency_ms,
            "timestamp_utc": timestamp,
            "live_external_action_taken": bool(
                result.get("live_external_action_taken", False)
            ),
            "output_sha256": sha256(
                json.dumps(result.get("result"), sort_keys=True, default=str).encode(
                    "utf-8"
                )
            ).hexdigest(),
            "runtime_evidence_run_id": (result.get("evidence") or {}).get("run_id"),
        }
        receipt_sha256 = _record_receipt(record)
        return {
            "routed_division": division_id,
            "routed_bot": selected,
            "status": record["status"],
            "mode": record["mode"],
            "latency_ms": latency_ms,
            "receipt_sha256": receipt_sha256,
            "live_external_action_taken": record["live_external_action_taken"],
            "result": result.get("result"),
            "evidence": result.get("evidence"),
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Fleet runtime unavailable: {type(exc).__name__}"
        ) from exc


class VibeBuildPayload(BaseModel):
    project_name: str = Field(min_length=1, max_length=120)
    domain: str
    vibe_prompt: str = Field(min_length=1, max_length=8000)
    constraints: list[str] = Field(default_factory=list, max_length=40)


def _public_slug(filesystem_slug: str) -> str:
    return filesystem_slug.replace("-", "_")


def _filesystem_slug(project_slug: str) -> str:
    if not PUBLIC_SLUG_RE.fullmatch(project_slug):
        raise HTTPException(status_code=400, detail="Invalid project identifier.")
    return project_slug.replace("_", "-")


def _is_sensitive_path(path: Path) -> bool:
    for part in path.parts:
        lowered = part.lower()
        if lowered in SECRET_NAMES or lowered.startswith(".env"):
            return True
        if lowered.endswith(
            (
                ".pem",
                ".key",
                ".p8",
                ".p12",
                ".pfx",
                ".crt",
                ".cer",
                ".der",
                ".jks",
                ".keystore",
                ".kdbx",
            )
        ):
            return True
        if "credential" in lowered or "secret" in lowered:
            return True
    return False


@app.get("/api/health")
def get_system_health() -> dict:
    try:
        runtime = FleetExecutor(env={})
        runtime_state = "AVAILABLE"
        bot_count = len(runtime.bots)
    except Exception:  # noqa: BLE001
        runtime_state = "UNAVAILABLE"
        bot_count = 0
    return {
        "status": "LOCAL_API_READY",
        "service": "buddy-vibe-studio",
        "fleet_runtime": runtime_state,
        "registered_bot_manifests": bot_count,
        "live_model_calls_enabled": False,
        "production_readiness": "NOT_CERTIFIED_BY_LOCAL_API",
        "timestamp_utc": datetime.now(UTC).isoformat(),
    }


@app.post("/api/vibe/build")
def run_vibe_builder(payload: VibeBuildPayload) -> dict:
    if payload.domain not in DOMAINS:
        raise HTTPException(status_code=400, detail="Unsupported project domain.")
    engine = BuddyVibeEngine(output_root=BUILDS_ROOT)
    try:
        request = VibeBuildRequest(
            project_name=payload.project_name,
            domain=payload.domain,
            vibe_prompt=payload.vibe_prompt,
            constraints=payload.constraints,
        )
        artifact = engine.build(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = asdict(artifact)
    slug = _public_slug(Path(artifact.workspace_path).name)
    result["project_slug"] = slug
    result["download_url"] = f"/api/vibe/download/{payload.domain}/{slug}"
    return result


@app.get("/api/vibe/download/{domain}/{project_slug}")
def download_vibe_bundle(domain: str, project_slug: str) -> StreamingResponse:
    if domain not in DOMAINS:
        raise HTTPException(status_code=400, detail="Unsupported project domain.")
    filesystem_slug = _filesystem_slug(project_slug)
    builds_root = BUILDS_ROOT.resolve()
    candidate = BUILDS_ROOT / domain / filesystem_slug

    if candidate.is_symlink():
        raise HTTPException(
            status_code=400, detail="Project workspace cannot be a symlink."
        )
    try:
        project_dir = candidate.resolve(strict=True)
        project_dir.relative_to(builds_root)
    except (FileNotFoundError, ValueError):
        raise HTTPException(
            status_code=404, detail="Generated project workspace not found."
        )
    if not project_dir.is_dir():
        raise HTTPException(
            status_code=404, detail="Generated project workspace not found."
        )

    files = []
    total_bytes = 0
    for path in sorted(project_dir.rglob("*")):
        if path.is_symlink():
            raise HTTPException(
                status_code=400, detail="Project contains a symlink; export refused."
            )
        if not path.is_file() or _is_sensitive_path(path.relative_to(project_dir)):
            continue
        try:
            resolved = path.resolve(strict=True)
            relative = resolved.relative_to(project_dir)
        except (FileNotFoundError, ValueError):
            raise HTTPException(
                status_code=400, detail="Project contains an unsafe file path."
            )
        size = resolved.stat().st_size
        total_bytes += size
        files.append((resolved, relative.as_posix()))
        if len(files) > MAX_ARCHIVE_FILES or total_bytes > MAX_ARCHIVE_BYTES:
            raise HTTPException(
                status_code=413, detail="Project exceeds ZIP export limits."
            )

    if not files:
        raise HTTPException(
            status_code=404, detail="No exportable project files were found."
        )

    archive = BytesIO()
    with zipfile.ZipFile(archive, mode="w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for source, relative_name in files:
            # Re-check immediately before reading to fail closed on changed paths.
            if source.is_symlink():
                raise HTTPException(
                    status_code=400, detail="Project contains an unsafe symlink."
                )
            bundle.writestr(f"{project_slug}/{relative_name}", source.read_bytes())

    filename = f"{domain}_{project_slug}.zip"
    return StreamingResponse(
        iter([archive.getvalue()]),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/", response_class=HTMLResponse)
def dashboard_ui() -> str:
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DreamCo Buddy OS — Local Command Center</title>
<style>
:root{color-scheme:dark}body{font:16px system-ui;background:#0b1020;color:#e5edf8;margin:0;padding:24px}
main{max-width:1100px;margin:auto}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px;margin-bottom:18px}.panel{background:#151f33;border:1px solid #2b3b57;border-radius:12px;padding:22px}
label{display:block;margin:14px 0 6px}input,select,textarea,button,.download{box-sizing:border-box;width:100%;padding:12px;border-radius:7px;border:1px solid #40516d;background:#0c1527;color:#fff}
button{margin-top:16px;background:#087fbd;border:0;font-weight:700;cursor:pointer}.download{display:none;margin-top:12px;text-align:center;text-decoration:none;background:#087a58;border:0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#080d18;padding:14px;border-radius:8px}
small{color:#aabbd2}
.division-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-top:14px}
.division-card{background:#0c1527;border:1px solid #40516d;border-radius:8px;padding:12px;min-width:0}
.division-card h3{margin:0 0 8px;font-size:1rem}.division-card p{margin:5px 0;font-size:.82rem;overflow-wrap:anywhere}
</style></head>
<body><main><h1>DreamCo Buddy OS Command Center</h1>
<p><small>Local-first mission routing, execution receipts, and multi-domain project exports. Live external actions are disabled.</small></p>
<div class="grid">
<section class="panel"><h2>1. Dispatch a governed mission</h2>
<label for="mission">Mission objective</label><textarea id="mission" rows="3" maxlength="8000" placeholder="Describe the task Buddy should handle"></textarea>
<label for="division">Optional division name</label><input id="division" maxlength="128" placeholder="Exact registered division name">
<label for="bot">Optional bot slug</label><input id="bot" maxlength="128" placeholder="Exact bot slug (optional)">
<button id="dispatch">Run in approved offline/sandbox mode</button>
<pre id="mission-output" aria-live="polite">Ready to route a mission.</pre>
</section>
<section class="panel"><h2>2. Vibe Coding &amp; Prototype Studio</h2>
<label for="project">Project name</label><input id="project" maxlength="120" value="Autonomous Rover Controller">
<label for="domain">Target domain</label><select id="domain">
<option value="software">Software / FastAPI</option><option value="3d_prototype">3D / CAD prototype</option>
<option value="hardware_invention">Hardware invention</option><option value="video_game">Video game / Godot</option>
<option value="robotics">Robotics / simulation-only</option></select>
<label for="prompt">Describe what Buddy should build</label><textarea id="prompt" rows="4" maxlength="8000">Dual-motor ESP32-S3 telemetry board with invention disclosure</textarea>
<button id="build">Generate project</button><a id="download" class="download" download>Download Project .ZIP Bundle</a>
<pre id="output" aria-live="polite">Ready to scaffold a project.</pre>
<p><small>Generated files are starter artifacts. Download integrity does not certify software, hardware, CAD, game, or robotics safety.</small></p>
</section>
</div>

<section class="panel" style="margin-top:18px" id="masterbot-fleet-panel">
<h2>65 MasterBot Readiness &amp; Sandbox Dispatch</h2>
<p><small>Canonical registry status, runtime mapping, and SQLite sync. A registered division is not automatically executable or production-ready. Dispatch remains sandbox-only and fail-closed.</small></p>
<div class="grid">
<div>
<label for="masterbot-api-token">Local API write token</label><input id="masterbot-api-token" type="password" autocomplete="off" placeholder="DREAMCO_DIVISION_API_TOKEN">
<button id="masterbot-sync">Sync all 65 to SQLite</button>
<button id="masterbot-refresh">Refresh status</button>
</div>
<div>
<label for="masterbot-target">Target division ID</label><input id="masterbot-target" maxlength="6" value="DIV-01" placeholder="DIV-01">
<label for="masterbot-task">Sandbox task type / objective</label><input id="masterbot-task" maxlength="120" value="offline smoke check">
<label for="masterbot-parameters">Task parameters (JSON object)</label><textarea id="masterbot-parameters" rows="3">{}</textarea>
<button id="masterbot-dispatch">Dispatch sandbox test</button>
</div>
</div>
<pre id="masterbot-summary" aria-live="polite">Loading canonical MasterBot readiness...</pre>
<pre id="masterbot-dispatch-output" aria-live="polite">No division task dispatched.</pre>
<div class="division-grid" id="masterbot-cards" aria-live="polite"></div>
</section>

<section class="panel" style="margin-top:18px"><h2>4. Business Knowledge &amp; Employee App Factory</h2>
<p><small>Map owner-supplied roles/tasks to exact O*NET and approved DreamCo divisions. Generate review-only role apps; no external actions or robot motion are enabled.</small></p>
<label for="biz-company">Company name</label><input id="biz-company" maxlength="200" placeholder="Company name">
<label for="biz-industry">Industry</label><input id="biz-industry" maxlength="120" placeholder="Industry">
<label for="biz-description">Business workflow description</label><textarea id="biz-description" rows="3" maxlength="8000" placeholder="Describe departments, tasks, tools, and bottlenecks"></textarea>
<label for="biz-roles">Roles and daily tasks (JSON array)</label><textarea id="biz-roles" rows="8" spellcheck="false">[
  {"role_id":"OPERATIONS_COORDINATOR","role_title":"Operations Coordinator","raw_tasks":[{"description":"Review daily work queue","frequency":"daily"}]}
]</textarea>
<label for="biz-context">Business knowledge graph (JSON object: departments, approved tools, SOPs, bottlenecks, workflow edges)</label><textarea id="biz-context" rows="6" spellcheck="false">{}</textarea>
<div id="biz-vibe-downloads" aria-live="polite"></div>
<label for="biz-csv">Optional CSV or ZIP inventory (max 10 MiB)</label>
<div id="biz-dropzone" style="border:2px dashed #40516d;border-radius:8px;padding:14px;text-align:center">
  <p>Drop a CSV or ZIP here, or choose a file below</p>
  <input id="biz-csv" type="file" accept=".csv,.zip">
</div>
<label for="biz-approval">Business factory approval token</label><input id="biz-approval" type="password" autocomplete="off" placeholder="Not stored by this page">
<button id="biz-generate">Generate employee app scaffolds</button>
<pre id="biz-output" aria-live="polite">Ready to map business roles and tasks.</pre>
<div id="biz-publish-panel" style="display:none">
<label for="biz-publish-approval">Separate GitHub publishing approval token</label><input id="biz-publish-approval" type="password" autocomplete="off" placeholder="Not stored by this page">
<button id="biz-publish">Publish verified bundle to a DreamCo feature branch and open PR</button>
<pre id="biz-publish-output" aria-live="polite"></pre>
</div>
</section>
<section class="panel"><h2>3. SQLite execution receipts</h2>
<button id="refresh-receipts">Refresh telemetry</button>
<table style="width:100%;border-collapse:collapse;font-size:.85rem"><thead><tr><th>Task</th><th>Division</th><th>Status</th><th>Latency</th><th>SHA-256</th></tr></thead><tbody id="receipts"><tr><td colspan="5">Loading receipts...</td></tr></tbody></table>
</section></main>
<script>
const missionButton=document.getElementById('dispatch'),missionOutput=document.getElementById('mission-output');
missionButton.addEventListener('click',async()=>{missionButton.disabled=true;missionOutput.textContent='Routing and executing in sandbox...';
try{const response=await fetch('/api/missions/dispatch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({objective:document.getElementById('mission').value,target_division_id:document.getElementById('division').value.trim()||null,bot_slug:document.getElementById('bot').value.trim()||null,action_level:'sandbox'})});
const data=await response.json();if(!response.ok)throw new Error(data.detail||'Mission dispatch failed');missionOutput.textContent=JSON.stringify(data,null,2);await loadReceipts();
}catch(error){missionOutput.textContent='Dispatch blocked: '+error.message;}finally{missionButton.disabled=false;}});
async function loadReceipts(){const body=document.getElementById('receipts');try{const response=await fetch('/api/receipts?limit=15');if(!response.ok)throw new Error('Could not load receipts');const rows=await response.json();body.replaceChildren();if(!rows.length){const row=document.createElement('tr'),cell=document.createElement('td');cell.colSpan=5;cell.textContent='No execution receipts recorded yet.';row.append(cell);body.append(row);return;}
for(const item of rows){const row=document.createElement('tr');for(const value of [item.task_id,item.division_name||item.division_id||'—',item.status,Number(item.latency_ms).toFixed(2)+' ms',(item.receipt_sha256||'').slice(0,16)+'…']){const cell=document.createElement('td');cell.style.padding='9px';cell.style.borderBottom='1px solid #2b3b57';cell.textContent=String(value);row.append(cell);}body.append(row);}
}catch(error){body.textContent='Telemetry unavailable: '+error.message;}}
document.getElementById('refresh-receipts').addEventListener('click',loadReceipts);
const masterbotSummary=document.getElementById('masterbot-summary');
const masterbotCards=document.getElementById('masterbot-cards');
function renderMasterbotStatus(data){
  masterbotSummary.textContent=JSON.stringify({
    canonical_count:data.canonical_count,
    assessed_count:data.assessed_count,
    synced_count:data.synced_count??data.persisted_rows??0,
    dispatch_eligible_count:data.dispatch_eligible_count,
    production_ready_count:data.production_ready_count,
    assessed_at:data.assessed_at,
    source_sha256:data.source_sha256,
    truth_boundary:data.truth_boundary
  },null,2);
  masterbotCards.replaceChildren();
  for(const item of (data.divisions||[])){
    const card=document.createElement('article');card.className='division-card';
    const title=document.createElement('h3');title.textContent=item.division_id+' · '+item.division_name;card.append(title);
    for(const [label,value] of [
      ['Runtime',item.runtime_status],
      ['Mission',item.mission_status],
      ['SQLite',item.sqlite_sync_status||(data.persisted_rows===65?'SYNCED':'PENDING_SYNC')],
      ['Dispatch eligible',item.dispatch_eligible?'YES':'NO'],
      ['Production ready',item.production_ready?'YES':'NO']
    ]){
      const line=document.createElement('p');line.textContent=label+': '+String(value);card.append(line);
    }
    masterbotCards.append(card);
  }
}
async function loadMasterbotStatus(){
  masterbotSummary.textContent='Assessing canonical registry and runtime mappings...';
  try{
    const response=await fetch('/api/buddy/divisions/status',{headers:{'X-Buddy-Token':document.getElementById('masterbot-api-token').value}});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||'Status request failed');
    renderMasterbotStatus(data);
  }catch(error){masterbotSummary.textContent='Readiness unavailable: '+error.message;}
}
document.getElementById('masterbot-refresh').addEventListener('click',loadMasterbotStatus);
document.getElementById('masterbot-sync').addEventListener('click',async()=>{
  const button=document.getElementById('masterbot-sync');button.disabled=true;
  masterbotSummary.textContent='Syncing all canonical divisions to SQLite...';
  try{
    const token=document.getElementById('masterbot-api-token').value;
    const response=await fetch('/api/buddy/divisions/sync',{method:'POST',headers:{'X-Buddy-Token':token}});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||'SQLite sync failed');
    renderMasterbotStatus(data);masterbotSummary.textContent=JSON.stringify({
      persisted_rows:data.persisted_rows,canonical_count:data.canonical_count,
      dispatch_eligible_count:data.dispatch_eligible_count,production_ready_count:data.production_ready_count,
      database:data.database,source_sha256:data.source_sha256
    },null,2);
  }catch(error){masterbotSummary.textContent='Sync blocked: '+error.message;}
  finally{button.disabled=false;}
});
document.getElementById('masterbot-dispatch').addEventListener('click',async()=>{
  const button=document.getElementById('masterbot-dispatch'),output=document.getElementById('masterbot-dispatch-output');
  button.disabled=true;output.textContent='Checking attested sandbox route...';
  try{
    const raw=document.getElementById('masterbot-parameters').value||'{}';
    const parameters=JSON.parse(raw);
    if(!parameters||typeof parameters!=='object'||Array.isArray(parameters))throw new Error('Task parameters must be a JSON object.');
    const target=document.getElementById('masterbot-target').value.trim().toUpperCase();
    const response=await fetch('/api/buddy/divisions/dispatch',{method:'POST',headers:{
      'Content-Type':'application/json','X-Buddy-Token':document.getElementById('masterbot-api-token').value
    },body:JSON.stringify({division_id:target,task_type:document.getElementById('masterbot-task').value,
      parameters,action_level:'sandbox'})});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||'Dispatch blocked');
    output.textContent=JSON.stringify(data,null,2);await loadMasterbotStatus();
  }catch(error){output.textContent='No task executed: '+error.message;}
  finally{button.disabled=false;}
});
loadMasterbotStatus();
const buildButton=document.getElementById('build'),downloadButton=document.getElementById('download'),output=document.getElementById('output');
buildButton.addEventListener('click',async()=>{downloadButton.style.display='none';buildButton.disabled=true;output.textContent='Generating...';
try{const response=await fetch('/api/vibe/build',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project_name:document.getElementById('project').value,domain:document.getElementById('domain').value,vibe_prompt:document.getElementById('prompt').value})});
const data=await response.json();if(!response.ok)throw new Error(data.detail||'Project generation failed');output.textContent=JSON.stringify(data,null,2);downloadButton.href=data.download_url;downloadButton.style.display='block';
}catch(error){output.textContent='Error: '+error.message;}finally{buildButton.disabled=false;}});
loadReceipts();

const bizGenerate=document.getElementById('biz-generate'),bizOutput=document.getElementById('biz-output');
let latestBusinessReceipt=null;
const bizDropzone=document.getElementById('biz-dropzone'),bizFile=document.getElementById('biz-csv');
bizDropzone.addEventListener('dragover',event=>{event.preventDefault();bizDropzone.style.borderColor='#22c55e';});
bizDropzone.addEventListener('dragleave',()=>{bizDropzone.style.borderColor='#40516d';});
bizDropzone.addEventListener('drop',event=>{
  event.preventDefault();bizDropzone.style.borderColor='#40516d';
  const file=event.dataTransfer.files[0];
  if(!file)return;
  if(!/\\.(csv|zip)$/i.test(file.name)){bizOutput.textContent='Only CSV or ZIP files are accepted.';return;}
  const transfer=new DataTransfer();transfer.items.add(file);bizFile.files=transfer.files;
});
bizGenerate.addEventListener('click',async()=>{
  bizGenerate.disabled=true;document.getElementById('biz-publish-panel').style.display='none';bizOutput.textContent='Building business knowledge graph and role app scaffolds...';
  try{
    const form=new FormData();
    form.append('company_name',document.getElementById('biz-company').value);
    form.append('industry',document.getElementById('biz-industry').value||'General Business');
    form.append('description',document.getElementById('biz-description').value);
    form.append('roles_json',document.getElementById('biz-roles').value);
    form.append('business_context_json',document.getElementById('biz-context').value||'{}');
    const csv=document.getElementById('biz-csv').files[0];if(csv)form.append('artifact',csv);
    const response=await fetch('/api/vibe-studio/generate-business-apps',{method:'POST',headers:{'X-DreamCo-Business-Approval':document.getElementById('biz-approval').value},body:form});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||'Business app generation failed');
    latestBusinessReceipt=data;bizOutput.textContent=JSON.stringify(data,null,2);document.getElementById('biz-publish-panel').style.display='block';
    const links=document.getElementById('biz-vibe-downloads');links.replaceChildren();
    for(const project of (data.vibe_projects||[])){const link=document.createElement('a');link.href=project.download_url;link.textContent='Download '+project.role_title+' Vibe app ('+project.domain+')';link.style.display='block';link.style.marginTop='8px';link.style.color='#7dd3fc';links.append(link);}
  }catch(error){bizOutput.textContent='Generation blocked: '+error.message;}
  finally{bizGenerate.disabled=false;}
});
document.getElementById('biz-publish').addEventListener('click',async()=>{
  if(!latestBusinessReceipt)return;
  const button=document.getElementById('biz-publish'),output=document.getElementById('biz-publish-output');
  button.disabled=true;output.textContent='Verifying signed manifest and preparing a feature-branch PR...';
  try{
    const response=await fetch('/api/github/publish-business-build',{method:'POST',headers:{'Content-Type':'application/json','X-DreamCo-Publish-Approval':document.getElementById('biz-publish-approval').value},body:JSON.stringify({business_id:latestBusinessReceipt.business_id,build_hash:latestBusinessReceipt.build_hash,open_pull_request:true})});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||'Publishing failed');
    output.textContent=JSON.stringify(data,null,2);
  }catch(error){output.textContent='Publishing blocked: '+error.message;}
  finally{button.disabled=false;}
});

</script></body></html>"""
