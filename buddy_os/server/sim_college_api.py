"""Authenticated loopback Sim College API, compatible with the local GameTitan lab.

Do not mount as a public endpoint without tenant auth and deployment review.
"""

from __future__ import annotations

import argparse
import hmac
import io
import json
import os
import threading
import zipfile
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from divisions.gaming_studio.asset_foundry import generate_pack, verified_pack
from divisions.gaming_studio.npc_personality import NPCSimulation, trait_catalog
from divisions.gaming_studio.world_college_sim import DreamCoWorldCollegeEngine
from divisions.gaming_studio.world_law_sim import coverage as law_coverage
from divisions.gaming_studio.world_law_sim import evaluate as law_evaluate
from divisions.gaming_studio.world_law_sim import scenario_catalog


class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    occupation_code: str = Field(min_length=1, max_length=20)
    role: str = Field(min_length=1, max_length=30)
    lab_id: str | None = Field(default=None, max_length=80)


class NPCCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    npc_id: str = Field(min_length=1, max_length=48)
    name: str = Field(min_length=1, max_length=48)
    traits: dict[str, StrictInt] = Field(default_factory=dict, max_length=8)


class NPCTraitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    traits: dict[str, StrictInt] = Field(max_length=8)


class NPCTickRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    context: dict = Field(default_factory=dict, max_length=10)


class NPCInteractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_id: str = Field(min_length=1, max_length=48)
    action: str = Field(min_length=1, max_length=40)


class LawChoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    jurisdiction: str = Field(min_length=2, max_length=18)
    scenario_id: str = Field(min_length=1, max_length=80)
    choice: str = Field(min_length=1, max_length=300)


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(min_length=1, max_length=30)
    choice: str | None = Field(default=None, max_length=300)


async def read_request(request: Request, schema):
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 10000:
            raise HTTPException(413, "Virtual task request too large.")
    try:
        return schema.model_validate(json.loads(raw))
    except (ValueError, ValidationError, RecursionError) as exc:
        raise HTTPException(400, "Invalid Sim College request.") from exc


def create_world_college_router(
    engine: DreamCoWorldCollegeEngine, token: str, asset_root: Path | None = None
) -> APIRouter:
    """Use a private local token; never trust role labels as identity."""
    if not isinstance(token, str) or not 32 <= len(token) <= 256:
        raise ValueError("Private local access token of 32–256 characters required.")
    router = APIRouter(prefix="/api/v1/gametitan/college-world")
    guard = threading.Lock()
    npcs = NPCSimulation()

    def check(request: Request):
        if not hmac.compare_digest(
            token.encode(), request.headers.get("X-GameTitan-Token", "").encode()
        ):
            raise HTTPException(401, "Local build token required.")
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            raise HTTPException(403, "Cross-origin requests are not permitted.")

    def npc_result(call):
        with guard:
            try:
                return call()
            except (ValueError, KeyError, TypeError) as exc:
                raise HTTPException(
                    400, "Invalid NPC action, identity or trait selection."
                ) from exc

    @router.get("/npc/traits")
    def npc_traits(request: Request):
        check(request)
        return trait_catalog()

    @router.get("/npc")
    def npc_list(request: Request):
        check(request)
        return npc_result(npcs.snapshot)

    @router.post("/npc")
    async def npc_create(request: Request):
        check(request)
        args = await read_request(request, NPCCreateRequest)
        return npc_result(lambda: npcs.create_npc(**args.model_dump()))

    @router.patch("/npc/{npc_id}/traits")
    async def npc_customize(npc_id: str, request: Request):
        check(request)
        args = await read_request(request, NPCTraitRequest)
        return npc_result(lambda: npcs.update_traits(npc_id, args.traits))

    @router.post("/npc/{npc_id}/tick")
    async def npc_tick(npc_id: str, request: Request):
        check(request)
        args = await read_request(request, NPCTickRequest)
        return npc_result(lambda: npcs.tick(npc_id, args.context))

    @router.post("/npc/{npc_id}/interact")
    async def npc_interact(npc_id: str, request: Request):
        check(request)
        args = await read_request(request, NPCInteractRequest)
        return npc_result(lambda: npcs.interact(npc_id, args.target_id, args.action))

    @router.get("/world-laws/coverage")
    def law_status(request: Request):
        check(request)
        return law_coverage()

    @router.get("/world-laws/catalog")
    def law_scenarios(request: Request, jurisdiction: str = "DREAMCO-FICTIONAL"):
        check(request)
        try:
            return scenario_catalog(jurisdiction)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @router.post("/world-laws/evaluate")
    async def law_choice(request: Request):
        check(request)
        args = await read_request(request, LawChoiceRequest)
        try:
            return law_evaluate(**args.model_dump())
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @router.get("/curriculum")
    def curriculum(request: Request):
        check(request)
        return engine.manifest()

    @router.get("/occupations")
    def occupations(request: Request, q: str, limit: int = 25):
        check(request)
        try:
            return engine.search(q, limit)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @router.post("/sessions")
    async def start(request: Request):
        check(request)
        args = await read_request(request, SessionRequest)
        with guard:
            try:
                return engine.start(**args.model_dump())
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc

    @router.get("/sessions/{sid}")
    def view(sid: str, request: Request):
        check(request)
        with guard:
            try:
                return engine.view(sid)
            except ValueError as exc:
                raise HTTPException(404, "Unknown local session.") from exc

    @router.post("/sessions/{sid}/act")
    async def actuate(sid: str, request: Request):
        check(request)
        args = await read_request(request, ActionRequest)
        # Single-user local execution; run fixed canonical Node in a worker.
        from starlette.concurrency import run_in_threadpool

        def run():
            with guard:
                try:
                    return engine.act(sid, **args.model_dump())
                except PermissionError as exc:
                    raise HTTPException(403, str(exc)) from exc
                except (ValueError, RuntimeError) as exc:
                    raise HTTPException(400, str(exc)) from exc

        return await run_in_threadpool(run)

    @router.get("/sessions/{sid}/receipt")
    def receipt(sid: str, request: Request):
        check(request)
        with guard:
            try:
                return engine.receipt(sid)
            except ValueError as exc:
                raise HTTPException(404, "Unknown local session.") from exc

    @router.delete("/sessions/{sid}")
    def close(sid: str, request: Request):
        check(request)
        with guard:
            try:
                engine.close(sid)
            except ValueError as exc:
                raise HTTPException(404, "Unknown local session.") from exc
        return {"closed": True, "real_device_command_sent": False}

    def pack():
        if asset_root is None:
            raise HTTPException(503, "Configure a local asset workspace first.")
        try:
            return verified_pack(asset_root)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise HTTPException(
                409, "Local pack is missing or failed integrity validation."
            ) from exc

    @router.post("/assets/generate-pack")
    def create_pack(request: Request):
        check(request)
        with guard:
            if asset_root is None:
                raise HTTPException(503, "Configure a local asset workspace first.")
            if not asset_root.exists():
                try:
                    generate_pack(asset_root)
                except (OSError, ValueError) as exc:
                    raise HTTPException(
                        409, "Could not create new local asset pack."
                    ) from exc
            manifest, _ = pack()
            return manifest

    @router.get("/assets/coverage")
    def coverage(
        request: Request,
        kind: str = "occupation",
        offset: int = 0,
        limit: int = 100,
        q: str = "",
    ):
        check(request)
        try:
            return engine.asset_coverage(kind, offset, limit, q)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @router.get("/assets/catalog")
    def assets(request: Request):
        check(request)
        with guard:
            manifest, _ = pack()
            return manifest

    @router.get("/assets/download")
    def archive(request: Request):
        check(request)
        with guard:
            _, files = pack()
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as output:
                for name, path in sorted(files.items()):
                    output.writestr(name, path.read_bytes())
            return Response(
                buffer.getvalue(),
                media_type="application/zip",
                headers={
                    "Content-Disposition": 'attachment; filename="dreamco-creator-props.zip"'
                },
            )

    @router.get("/assets/{asset_id}/{format_name}")
    def asset_file(asset_id: str, format_name: str, request: Request):
        check(request)
        with guard:
            manifest, files = pack()
            item = next(
                (a for a in manifest["assets"] if a["asset_id"] == asset_id), None
            )
            if item is None or format_name not in item["files"]:
                raise HTTPException(404, "Unknown original prop or format.")
            name = item["files"][format_name]["path"]
            return Response(
                files[name].read_bytes(),
                media_type="application/octet-stream",
                headers={
                    "Content-Disposition": f'attachment; filename="{Path(name).name}"'
                },
            )

    return router


def create_app(
    catalog_path: Path, token: str, asset_root: Path | None = None
) -> FastAPI:
    engine = DreamCoWorldCollegeEngine.from_catalog_file(catalog_path)
    app = FastAPI(
        title="Sim College local practice",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"]
    )
    app.include_router(create_world_college_router(engine, token, asset_root))

    @app.get("/", response_class=HTMLResponse)
    def dashboard():
        page = (
            Path(__file__).resolve().parent
            / "local_templates"
            / "sim-college-labs.html"
        )
        return HTMLResponse(page.read_text(encoding="utf-8"))

    @app.middleware("http")
    async def no_store(request, call_next):
        result = await call_next(request)
        result.headers["Cache-Control"] = "no-store"
        result.headers["X-Content-Type-Options"] = "nosniff"
        return result

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument(
        "--asset-root",
        type=Path,
        help="Optional new pack directory under a trusted local workspace",
    )
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    import uvicorn

    app = create_app(
        args.catalog, os.environ.get("GAMETITAN_BUILD_TOKEN", ""), args.asset_root
    )
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
