"""Local-only review portal. Operator provisions keys and reviews quarantined files."""

import json
import os
import secrets
import sqlite3
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import HTTPBearer
from jsonschema import ValidationError

from .consent_vault import BuddyConsentVault, challenge, digest, validate
from .hollywood_engine import BuddyHollywoodEngine


def create_app(home=None):
    root = Path(home or os.environ["BUDDY_STUDIO_HOME"])
    if not root.is_absolute() or root.stat().st_mode & 0o077:
        raise ValueError("use absolute private directory with mode 0700")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )
    bearer = HTTPBearer()

    token_dependency = Depends(bearer)

    def auth(token=token_dependency):
        accounts = json.loads((root / "verified.json").read_text())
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
        return Path(__file__).with_name("portal.html").read_text()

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

    @app.post("/studio/{action}")
    def run(action: str, body: dict, user=user_dependency):
        actor, keys = user
        try:
            job = body["job"]
            validate(job)
            vault = BuddyConsentVault(
                root / "studio.db",
                keys,
                json.loads((root / "reviewed.json").read_text()),
                root / "consent.json",
            )
            if action == "execute":
                receipt, data = BuddyHollywoodEngine(vault).execute_studio_job(
                    job, producer=actor
                )
                return {"receipt": receipt, "output": data.decode()}
            gid = body["grant_id"]
            g = next(g for g in job["consent_grants"] if g["grant_id"] == gid)
            if action not in ("offer", "accept", "revoke") or actor != (
                job["producer_account_id"]
                if action == "accept"
                else g["talent_account_id"]
            ):
                raise HTTPException(403)
            return {
                "contract_sha256": vault.record(job, gid, action, body["signature"])
            }
        except NotImplementedError as err:
            raise HTTPException(501, "Export unavailable") from err
        except PermissionError as err:
            raise HTTPException(403, "Approval or file rights blocked") from err
        except sqlite3.IntegrityError as err:
            raise HTTPException(409, "Duplicate job") from err
        except (ValidationError, ValueError, TypeError, KeyError, StopIteration) as err:
            raise HTTPException(422, "Invalid job or approval") from err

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
