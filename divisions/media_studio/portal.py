"""Local-only review portal. Operator provisions keys and reviews quarantined files."""

import base64
import json
import os
import re
import secrets
import sqlite3
from dataclasses import asdict
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import HTTPBearer
from jsonschema import ValidationError

from . import ExportUnavailable
from .capability_registry import build_capability_catalog
from .consent_vault import BuddyConsentVault, challenge, digest, grants_for, validate
from .hollywood_engine import FORMATS, BuddyHollywoodEngine
from .ledger_store import LedgerConflict, LedgerStore
from .music_capability_registry import OUTPUTS, build_music_capability_catalog
from .music_engine import BuddyMusicEngine, split_sheet, validate_music


def create_app(home=None, *, dsn=None):
    root = Path(home or os.environ["BUDDY_STUDIO_HOME"])
    if not root.is_absolute() or root.stat().st_mode & 0o077:
        raise ValueError("use absolute private directory with mode 0700")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )
    ledger = LedgerStore(root / "studio.db", dsn)
    app.state.ledger = ledger
    account_file = root / "verified.json"
    file_mode = account_file.is_file()
    hollywood = build_capability_catalog()
    music = build_music_capability_catalog()
    bearer = HTTPBearer()

    token_dependency = Depends(bearer)

    def auth(token=token_dependency):
        if file_mode != account_file.is_file():
            raise HTTPException(403)
        accounts = (
            json.loads(account_file.read_text()) if file_mode else ledger.accounts()
        )
        keys = {k: bytes.fromhex(v["public_key"]) for k, v in accounts.items()}
        matches = [
            k
            for k, v in accounts.items()
            if secrets.compare_digest(
                v["token_sha256"], digest(token.credentials.encode())
            )
        ]
        if len(matches) != 1:
            raise HTTPException(403)
        return matches[0], keys

    @app.middleware("http")
    async def limits(request: Request, call_next):
        if request.method == "POST":
            limit = 16777216 if request.url.path == "/upload" else 1048576
            size = request.headers.get("content-length", "")
            if (
                not size.isdigit()
                or int(size) > limit
                or "transfer-encoding" in request.headers
            ):
                return JSONResponse({"error": "size limit"}, 413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/", response_class=HTMLResponse)
    def index():
        return Path(__file__).with_name("studio_ui.html").read_text()

    user_dependency = Depends(auth)

    @app.post("/upload")
    async def upload(request: Request, user=user_dependency):
        data = await request.body()
        if not data or len(data) > 16777216:
            raise HTTPException(413)
        folder = root / "quarantine" / digest(user[0].encode())
        folder.mkdir(parents=True, exist_ok=True)
        sha = digest(data)
        try:
            with (folder / sha).open("xb") as f:
                f.write(data)
        except FileExistsError as err:
            raise HTTPException(409) from err
        return {"pending_review": sha}

    def open_vault(keys, review):
        reviewed = {}
        if review:
            reviewed = json.loads((root / "reviewed.json").read_text())
        return BuddyConsentVault(
            root / "studio.db", keys, reviewed, root / "consent.json", ledger=ledger
        )

    @app.post("/api/v1/music/escrow/{rid}/{action}")
    def simulate(rid: str, action: str, user=user_dependency):
        actor, keys = user
        try:
            vault = open_vault(keys, action in ("hold", "approve", "release"))
            return ledger.simulate(vault, rid, actor, action)
        except (PermissionError, FileNotFoundError) as exc:
            raise HTTPException(403, "Release unavailable or rights blocked") from exc
        except (LedgerConflict, sqlite3.IntegrityError) as exc:
            raise HTTPException(
                409, "Invalid simulation transition or missing approvals"
            ) from exc

    @app.post("/api/v1/models/{operation}")
    def models(operation: str, body: dict, user=user_dependency):
        from .model_adapters import analyze

        if operation not in ("analyze", "dry-run"):
            raise HTTPException(404)
        actor, keys = user
        try:
            return analyze(
                open_vault(keys, True), body, actor, dry_run=operation == "dry-run"
            )
        except PermissionError as exc:
            raise HTTPException(403, "Unapproved analysis or missing consent") from exc
        except (FileNotFoundError, ImportError) as exc:
            raise HTTPException(
                503, "Local model, review or dependency unavailable"
            ) from exc
        except (ValidationError, ValueError, KeyError, TypeError, OSError) as exc:
            raise HTTPException(422, "Invalid analysis input or model") from exc

    @app.post("/studio/{action}")
    def run(action: str, body: dict, user=user_dependency):
        actor, keys = user
        try:
            job = body["job"]
            validate(job)
            vault = open_vault(keys, action == "execute")
            if action == "execute":
                if "release_id" in job:
                    receipt, data = BuddyMusicEngine(vault).produce_master_release(
                        job, producer=actor
                    )
                    if receipt["format"] == "zip":
                        return {
                            "receipt": receipt,
                            "zip_base64": base64.b64encode(data).decode(),
                        }
                    return {"receipt": receipt, "output": data.decode()}
                receipt, data = BuddyHollywoodEngine(vault).execute_studio_job(
                    job, producer=actor
                )
                return {"receipt": receipt, "output": data.decode()}
            gid = body["grant_id"]
            g = next(g for g in grants_for(job) if g["grant_id"] == gid)
            if action not in ("offer", "accept", "revoke") or actor != (
                job["producer_account_id"]
                if action == "accept"
                else g["talent_account_id"]
            ):
                raise HTTPException(403)
            return {
                "contract_sha256": vault.record(job, gid, action, body["signature"])
            }
        except FileNotFoundError as err:
            raise HTTPException(422, "Reviewed input or schema missing") from err
        except (ExportUnavailable, ImportError) as err:
            raise HTTPException(501, "Export unavailable") from err
        except PermissionError as err:
            raise HTTPException(403, "Approval or file rights blocked") from err
        except (sqlite3.IntegrityError, LedgerConflict) as err:
            raise HTTPException(409, "Duplicate job") from err
        except (ValidationError, ValueError, TypeError, KeyError, StopIteration) as err:
            raise HTTPException(422, "Invalid job or approval") from err

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "hollywood_capabilities": len(hollywood),
            "music_capabilities": len(music),
            "total_capabilities": len(hollywood) + len(music),
            "catalog_only_count": 400 - len(FORMATS) - len(OUTPUTS),
        }

    @app.get("/api/v1/capabilities/{studio}")
    def capabilities(studio: str, division: str | None = None):
        if studio not in ("hollywood", "music"):
            raise HTTPException(404)
        catalog = music if studio == "music" else hollywood
        formats = {k: [v] for k, v in OUTPUTS.items()} if studio == "music" else FORMATS
        rows = [
            {
                **asdict(c),
                "formats": formats.get(i, []),
            }
            for i, c in catalog.items()
            if division is None or division == c.division
        ]
        return {"studio": studio, "count": len(rows), "capabilities": rows}

    @app.post("/api/v1/accounts/register", status_code=202)
    def register(body: dict):
        account = body.get("account_id")
        key = body.get("public_key")
        if (
            set(body) != {"account_id", "public_key"}
            or not isinstance(account, str)
            or not isinstance(key, str)
            or not re.fullmatch("[A-Za-z0-9_-]{4,80}", account)
            or not re.fullmatch("[0-9a-f]{64}", key)
        ):
            raise HTTPException(422)
        ledger.request_account(account, key)
        return {"account_id": account, "status": "pending_identity_review"}

    @app.post("/api/v1/consent/grants")
    def approval(body: dict, user=user_dependency):
        if body.get("action") not in ("offer", "accept"):
            raise HTTPException(422)
        return run(body["action"], body, user)

    @app.post("/api/v1/consent/grants/{gid}/revoke")
    def revoke(gid: str, body: dict, user=user_dependency):
        return run("revoke", {**body, "grant_id": gid}, user)

    @app.post("/api/v1/hollywood/execute")
    def film(body: dict, user=user_dependency):
        if "release_id" in body:
            raise HTTPException(422)
        return run("execute", {"job": body}, user)

    @app.post("/api/v1/music/produce")
    def produce(body: dict, user=user_dependency):
        if "release_id" not in body:
            raise HTTPException(422)
        return run("execute", {"job": body}, user)

    @app.post("/api/v1/music/preview")
    def preview(body: dict, user=user_dependency):
        validate_actor = user[0]
        if validate_actor != body.get("producer_account_id"):
            raise HTTPException(403)
        try:
            validate_music(body)
            return {"status": "unsigned_estimate", "splits": split_sheet(body)}
        except (ValidationError, ValueError, PermissionError) as exc:
            raise HTTPException(422, "Invalid release or splits") from exc

    return app


if __name__ == "__main__":
    import sys

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    _, file, gid, action, keyfile = sys.argv
    job = json.loads(Path(file).read_text())
    validate(job)
    key = load_pem_private_key(Path(keyfile).read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey) or action not in (
        "offer",
        "accept",
        "revoke",
    ):
        raise ValueError("invalid key or action")
    print(key.sign(challenge(job, gid, action)).hex())
