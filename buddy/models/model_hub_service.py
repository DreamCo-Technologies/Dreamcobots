"""Local-first model catalog, content-addressed storage, signed downloads and serving API.

The catalog stores metadata only; artifact bytes live outside Git. Public publication,
private tenant access, and inference are separate authorization decisions. No remote
fallback, remote code execution, or automatic model activation is provided.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote, urlencode

from buddy.models.hub_manifest import (
    ModelManifestError,
    canonical_manifest_bytes,
    validate_model_manifest,
)

SHA256 = re.compile(r"^[0-9a-f]{64}$")
MODEL_ID = re.compile(r"^[a-z0-9][a-z0-9._/-]{2,180}$")
REVISION = re.compile(r"^[0-9a-f]{40}$")


class ModelHubError(RuntimeError):
    """A catalog, authorization, storage, or serving operation failed closed."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _scope_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


def _safe_model_path(model_id: str) -> Path:
    if not isinstance(model_id, str) or not MODEL_ID.fullmatch(model_id):
        raise ModelHubError("model_id_invalid")
    path = PurePosixPath(model_id)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ModelHubError("model_id_path_invalid")
    return Path(*path.parts)


class DownloadTokenSigner:
    """Short-lived HMAC grants bound to one artifact, revision, and authenticated subject."""

    @classmethod
    def from_env(cls, *, max_ttl_seconds: int = 600) -> DownloadTokenSigner:
        secret = os.environ.get("DREAMCO_MODEL_DOWNLOAD_SIGNING_KEY", "")
        if not secret:
            raise ValueError(
                "DREAMCO_MODEL_DOWNLOAD_SIGNING_KEY must be provisioned by the secret manager"
            )
        return cls(secret, max_ttl_seconds=max_ttl_seconds)

    def __init__(self, secret: bytes | str, *, max_ttl_seconds: int = 600):
        self.secret = secret.encode("utf-8") if isinstance(secret, str) else secret
        if not isinstance(self.secret, bytes) or len(self.secret) < 32:
            raise ValueError("download signing secret must contain at least 32 bytes")
        if not 30 <= max_ttl_seconds <= 600:
            raise ValueError("download grant TTL must be between 30 and 600 seconds")
        self.max_ttl_seconds = max_ttl_seconds

    def issue(
        self, claims: dict[str, Any], *, ttl_seconds: int = 300, now: int | None = None
    ) -> str:
        if not 1 <= ttl_seconds <= self.max_ttl_seconds:
            raise ModelHubError("download_grant_ttl_invalid")
        required = ("model_id", "revision", "artifact_sha256", "subject", "visibility")
        if any(
            not isinstance(claims.get(key), str) or not claims[key] for key in required
        ):
            raise ModelHubError("download_grant_claims_incomplete")
        if not MODEL_ID.fullmatch(claims["model_id"]) or not REVISION.fullmatch(
            claims["revision"]
        ):
            raise ModelHubError("download_grant_identity_invalid")
        if not SHA256.fullmatch(claims["artifact_sha256"]):
            raise ModelHubError("download_grant_hash_invalid")
        payload = dict(claims)
        payload.update(
            {
                "version": 1,
                "issued_at": int(now if now is not None else time.time()),
                "expires_at": int(now if now is not None else time.time())
                + ttl_seconds,
            }
        )
        encoded = (
            base64.urlsafe_b64encode(_canonical(payload)).rstrip(b"=").decode("ascii")
        )
        signature = hmac.new(
            self.secret, encoded.encode("ascii"), hashlib.sha256
        ).digest()
        return (
            encoded
            + "."
            + base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        )

    def verify(self, token: str, *, now: int | None = None) -> dict[str, Any]:
        try:
            encoded, signature_text = token.split(".", 1)
            signature = base64.urlsafe_b64decode(
                signature_text + "=" * (-len(signature_text) % 4)
            )
            expected = hmac.new(
                self.secret, encoded.encode("ascii"), hashlib.sha256
            ).digest()
            # Unpadded base64 has spare bits, so a changed last character can decode to the same bytes.
            canonical = base64.urlsafe_b64encode(signature).rstrip(b"=")
            if canonical != signature_text.encode("ascii") or not hmac.compare_digest(
                signature, expected
            ):
                raise ModelHubError("download_grant_signature_invalid")
            payload = json.loads(
                base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
            )
        except ModelHubError:
            raise
        except Exception as exc:
            raise ModelHubError("download_grant_malformed") from exc
        current = int(now if now is not None else time.time())
        if payload.get("version") != 1 or not isinstance(
            payload.get("expires_at"), int
        ):
            raise ModelHubError("download_grant_schema_invalid")
        if (
            payload["expires_at"] < current
            or payload.get("issued_at", current + 1) > current
        ):
            raise ModelHubError("download_grant_expired_or_not_yet_valid")
        if payload["expires_at"] - payload.get("issued_at", 0) > self.max_ttl_seconds:
            raise ModelHubError("download_grant_lifetime_exceeds_policy")
        return payload


class ModelCatalog:
    """SQLite metadata catalog with private/public content-addressed artifact storage."""

    def __init__(self, database: str | Path, storage_root: str | Path):
        self.database = Path(database).resolve()
        self.storage_root = Path(storage_root).resolve()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        (self.storage_root / "public").mkdir(parents=True, exist_ok=True)
        (self.storage_root / "private").mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS models (
                    model_id TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    version TEXT NOT NULL,
                    visibility TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    organization_id TEXT,
                    published INTEGER NOT NULL CHECK(published IN (0,1)),
                    manifest_json TEXT NOT NULL,
                    manifest_sha256 TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY(model_id, revision)
                );
                CREATE TABLE IF NOT EXISTS artifacts (
                    model_id TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    artifact_path TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    format TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    storage_path TEXT NOT NULL,
                    PRIMARY KEY(model_id, revision, artifact_path),
                    FOREIGN KEY(model_id, revision) REFERENCES models(model_id, revision)
                );
                CREATE INDEX IF NOT EXISTS artifacts_by_sha ON artifacts(sha256);
            """
            )

    def _visible(self, row: sqlite3.Row, principal: dict[str, Any]) -> bool:
        if row["visibility"] == "public":
            return row["published"] == 1
        if row["visibility"] == "user_private":
            return bool(principal.get("subject")) and hmac.compare_digest(
                str(row["owner_id"]), str(principal.get("subject"))
            )
        if row["visibility"] == "organization_private":
            return bool(principal.get("organization_id")) and hmac.compare_digest(
                str(row["organization_id"] or ""), str(principal.get("organization_id"))
            )
        return False

    def register(
        self,
        manifest: dict[str, Any],
        artifact_sources: dict[str, str | Path],
        *,
        principal: dict[str, Any],
        signature_verifier: Callable[[bytes, str, str], bool],
        rights_verifier: Callable[[dict[str, Any]], bool],
        publication_verifier: Callable[[dict[str, Any]], bool] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(principal, dict) or not principal.get("subject"):
            raise ModelHubError("authenticated_owner_required")
        try:
            verified = validate_model_manifest(
                manifest,
                signature_verifier=signature_verifier,
                rights_verifier=rights_verifier,
            )
        except ModelManifestError as exc:
            raise ModelHubError(str(exc)) from exc
        visibility = manifest["visibility"]
        if visibility == "organization_private" and not principal.get(
            "organization_id"
        ):
            raise ModelHubError("organization_scope_required")
        publication_passed = (
            callable(publication_verifier) and publication_verifier(manifest) is True
        )
        if visibility == "public" and not publication_passed:
            raise ModelHubError("signed_publication_release_approval_required")
        declared = {row["path"]: row for row in manifest["artifacts"]}
        if set(artifact_sources) != set(declared):
            raise ModelHubError("artifact_sources_must_exactly_match_manifest")
        model_path = _safe_model_path(manifest["model_id"])
        revision = manifest["revision"]
        owner = str(principal["subject"])
        organization = str(principal.get("organization_id") or "")
        scope = (
            "public"
            if visibility == "public"
            else (
                "private/users/" + _scope_id(owner)
                if visibility == "user_private"
                else "private/organizations/" + _scope_id(organization)
            )
        )
        prepared: list[tuple[dict[str, Any], Path, Path]] = []
        for relative, record in declared.items():
            parsed = PurePosixPath(relative)
            if parsed.is_absolute() or any(
                part in {"", ".", ".."} for part in parsed.parts
            ):
                raise ModelHubError("artifact_path_traversal_blocked")
            source_input = Path(artifact_sources[relative])
            if source_input.is_symlink():
                raise ModelHubError("artifact_source_must_be_regular_file")
            source = source_input.resolve()
            if not source.is_file():
                raise ModelHubError("artifact_source_must_be_regular_file")
            if (
                source.stat().st_size != record["size_bytes"]
                or sha256_file(source) != record["sha256"]
            ):
                raise ModelHubError("artifact_source_integrity_mismatch")
            destination = (
                self.storage_root
                / scope
                / model_path
                / revision
                / record["sha256"]
                / Path(parsed.name)
            )
            if self.storage_root not in destination.resolve().parents:
                raise ModelHubError("artifact_storage_path_escape")
            prepared.append((record, source, destination))
        manifest_bytes = canonical_manifest_bytes(manifest)
        manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
        now = int(time.time())
        published = int(visibility == "public" and publication_passed)
        with self._connect() as db:
            existing = db.execute(
                "SELECT manifest_sha256 FROM models WHERE model_id=? AND revision=?",
                (manifest["model_id"], revision),
            ).fetchone()
            if existing and existing["manifest_sha256"] != manifest_sha:
                raise ModelHubError("immutable_model_revision_conflict")
            if existing:
                raise ModelHubError("immutable_model_revision_already_registered")
            for record, source, destination in prepared:
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists():
                    if sha256_file(destination) != record["sha256"]:
                        raise ModelHubError("content_addressed_storage_conflict")
                else:
                    fd, temp_name = tempfile.mkstemp(
                        prefix=".artifact-", dir=destination.parent
                    )
                    os.close(fd)
                    try:
                        shutil.copyfile(source, temp_name)
                        if sha256_file(Path(temp_name)) != record["sha256"]:
                            raise ModelHubError("artifact_copy_integrity_failure")
                        os.replace(temp_name, destination)
                    finally:
                        Path(temp_name).unlink(missing_ok=True)
            db.execute(
                "INSERT INTO models VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    manifest["model_id"],
                    revision,
                    manifest["version"],
                    visibility,
                    owner,
                    organization or None,
                    published,
                    json.dumps(manifest, sort_keys=True),
                    manifest_sha,
                    now,
                ),
            )
            for record, _source, destination in prepared:
                db.execute(
                    "INSERT INTO artifacts VALUES(?,?,?,?,?,?,?,?)",
                    (
                        manifest["model_id"],
                        revision,
                        record["path"],
                        Path(record["path"]).name,
                        record["format"],
                        record["sha256"],
                        record["size_bytes"],
                        str(destination),
                    ),
                )
        return {**verified, "published": bool(published), "owner_scope": visibility}

    def list_models(self, principal: dict[str, Any]) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM models ORDER BY model_id, revision"
            ).fetchall()
        result = []
        for row in rows:
            if self._visible(row, principal):
                result.append(
                    {
                        "model_id": row["model_id"],
                        "revision": row["revision"],
                        "version": row["version"],
                        "visibility": row["visibility"],
                        "manifest_sha256": row["manifest_sha256"],
                        "published": bool(row["published"]),
                    }
                )
        return result

    def get_model(
        self, model_id: str, revision: str, principal: dict[str, Any]
    ) -> dict[str, Any]:
        _safe_model_path(model_id)
        if not REVISION.fullmatch(revision):
            raise ModelHubError("immutable_revision_required")
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM models WHERE model_id=? AND revision=?",
                (model_id, revision),
            ).fetchone()
            if row is None or not self._visible(row, principal):
                raise ModelHubError("model_not_found_or_not_authorized")
            artifacts = db.execute(
                "SELECT artifact_path,filename,format,sha256,size_bytes FROM artifacts WHERE model_id=? AND revision=? ORDER BY artifact_path",
                (model_id, revision),
            ).fetchall()
        manifest = json.loads(row["manifest_json"])
        return {
            "model_id": model_id,
            "revision": revision,
            "version": row["version"],
            "visibility": row["visibility"],
            "manifest_sha256": row["manifest_sha256"],
            "manifest": manifest,
            "artifacts": [dict(x) for x in artifacts],
        }

    def issue_download_grant(
        self,
        model_id: str,
        revision: str,
        artifact_sha256: str,
        principal: dict[str, Any],
        signer: DownloadTokenSigner,
        *,
        ttl_seconds: int = 300,
    ) -> str:
        model = self.get_model(model_id, revision, principal)
        artifact = next(
            (x for x in model["artifacts"] if x["sha256"] == artifact_sha256), None
        )
        if artifact is None:
            raise ModelHubError("artifact_not_found")
        return signer.issue(
            {
                "model_id": model_id,
                "revision": revision,
                "artifact_sha256": artifact_sha256,
                "subject": str(principal["subject"]),
                "organization_id": str(principal.get("organization_id") or ""),
                "visibility": model["visibility"],
            },
            ttl_seconds=ttl_seconds,
        )

    def resolve_download(
        self,
        token: str,
        artifact_sha256: str,
        principal: dict[str, Any],
        signer: DownloadTokenSigner,
    ) -> tuple[Path, dict[str, Any]]:
        claims = signer.verify(token)
        if claims.get("artifact_sha256") != artifact_sha256:
            raise ModelHubError("download_grant_artifact_mismatch")
        if not hmac.compare_digest(
            str(claims.get("subject", "")), str(principal.get("subject", ""))
        ):
            raise ModelHubError("download_grant_subject_mismatch")
        if not hmac.compare_digest(
            str(claims.get("organization_id", "")),
            str(principal.get("organization_id") or ""),
        ):
            raise ModelHubError("download_grant_organization_mismatch")
        model = self.get_model(claims["model_id"], claims["revision"], principal)
        artifact = next(
            (x for x in model["artifacts"] if x["sha256"] == artifact_sha256), None
        )
        if artifact is None:
            raise ModelHubError("artifact_not_found")
        with self._connect() as db:
            row = db.execute(
                "SELECT storage_path FROM artifacts WHERE model_id=? AND revision=? AND sha256=?",
                (claims["model_id"], claims["revision"], artifact_sha256),
            ).fetchone()
        path = Path(row["storage_path"]).resolve()
        if not path.is_file() or sha256_file(path) != artifact_sha256:
            raise ModelHubError("stored_artifact_integrity_failure")
        return path, artifact

    def ready(self) -> dict[str, Any]:
        try:
            with self._connect() as db:
                db.execute("SELECT 1").fetchone()
            return {"catalog": "ready", "storage": "ready"}
        except Exception:  # noqa: BLE001 - reported as unavailable.
            return {"catalog": "unavailable", "storage": "unavailable"}


class ModelHubWSGI:
    """Authenticated WSGI endpoints for catalog, signed downloads and local inference."""

    def __init__(
        self,
        catalog: ModelCatalog,
        signer: DownloadTokenSigner,
        runtime: Any,
        authenticate: Callable[[dict[str, Any]], dict[str, Any] | None],
        register_model: (
            Callable[[dict[str, Any], dict[str, str], dict[str, Any]], dict[str, Any]]
            | None
        ) = None,
        backend_probe: Callable[[], dict[str, Any]] | None = None,
    ):
        self.catalog, self.signer, self.runtime, self.authenticate = (
            catalog,
            signer,
            runtime,
            authenticate,
        )
        self.register_model = register_model
        self.backend_probe = backend_probe

    @staticmethod
    def _json(start_response: Callable, status: str, value: dict[str, Any]):
        body = json.dumps(value, sort_keys=True).encode("utf-8")
        start_response(
            status,
            [
                ("Content-Type", "application/json; charset=utf-8"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"),
            ],
        )
        return [body]

    def __call__(self, environ: dict[str, Any], start_response: Callable):
        method, path = environ.get("REQUEST_METHOD", "GET"), unquote(
            environ.get("PATH_INFO", "/")
        )
        if method == "GET" and path == "/health/live":
            return self._json(start_response, "200 OK", {"status": "live"})
        if method == "GET" and path == "/health/ready":
            status = self.catalog.ready()
            try:
                if self.backend_probe is not None:
                    probes = self.backend_probe()
                else:
                    from buddy.models.backend_probes import probe_local_backends

                    probes = probe_local_backends()
            except Exception as exc:  # noqa: BLE001 - reported as unavailable.
                probes = {
                    "backends": {
                        "ollama": {
                            "status": "unavailable",
                            "error_type": type(exc).__name__,
                        }
                    }
                }
            status["backend_probes"] = probes
            backends = probes.get("backends", {}) if isinstance(probes, dict) else {}
            ollama = backends.get("ollama", {}) if isinstance(backends, dict) else {}
            status["required_backend_ollama"] = (
                "ready" if ollama.get("status") == "ready" else "unavailable"
            )
            try:
                status["runtime"] = (
                    "ready"
                    if self.runtime and self.runtime.list_models() is not None
                    else "unavailable"
                )
            except Exception:  # noqa: BLE001 - reported as unavailable.
                status["runtime"] = "unavailable"
            ready = (
                status.get("catalog") == "ready"
                and status.get("storage") == "ready"
                and status.get("runtime") == "ready"
                and status.get("required_backend_ollama") == "ready"
            )
            return self._json(
                start_response,
                "200 OK" if ready else "503 Service Unavailable",
                {"status": "ready" if ready else "not_ready", "dependencies": status},
            )
        principal = self.authenticate(environ)
        if not isinstance(principal, dict) or not principal.get("subject"):
            return self._json(
                start_response, "401 Unauthorized", {"error": "authentication_required"}
            )
        try:
            if method == "POST" and path == "/v1/models/register":
                if "model_registry_admin" not in (principal.get("roles") or []):
                    raise ModelHubError("model_registry_admin_role_required")
                if not callable(self.register_model):
                    raise ModelHubError("model_registration_verifier_not_configured")
                length = int(environ.get("CONTENT_LENGTH") or 0)
                if length <= 0 or length > 1024 * 1024:
                    raise ModelHubError("model_registration_request_size_invalid")
                request = json.loads(environ["wsgi.input"].read(length) or b"{}")
                manifest = request.get("manifest")
                sources = request.get("artifact_sources")
                if not isinstance(manifest, dict) or not isinstance(sources, dict):
                    raise ModelHubError("manifest_and_artifact_sources_required")
                if any(
                    not isinstance(k, str) or not isinstance(v, str)
                    for k, v in sources.items()
                ):
                    raise ModelHubError("artifact_source_paths_must_be_strings")
                registered = self.register_model(manifest, sources, principal)
                return self._json(start_response, "201 Created", registered)
            if method == "GET" and path == "/v1/models":
                return self._json(
                    start_response,
                    "200 OK",
                    {"data": self.catalog.list_models(principal)},
                )
            detail = re.fullmatch(r"/v1/models/(.+)/revisions/([0-9a-f]{40})", path)
            if method == "GET" and detail:
                return self._json(
                    start_response,
                    "200 OK",
                    self.catalog.get_model(detail.group(1), detail.group(2), principal),
                )
            grant = re.fullmatch(
                r"/v1/models/(.+)/revisions/([0-9a-f]{40})/artifacts/([0-9a-f]{64})/download-grant",
                path,
            )
            if method == "POST" and grant:
                token = self.catalog.issue_download_grant(
                    grant.group(1),
                    grant.group(2),
                    grant.group(3),
                    principal,
                    self.signer,
                )
                url = (
                    "/v1/artifacts/"
                    + grant.group(3)
                    + "?"
                    + urlencode({"token": token})
                )
                return self._json(
                    start_response,
                    "201 Created",
                    {"download_url": url, "expires_in": 300},
                )
            artifact = re.fullmatch(r"/v1/artifacts/([0-9a-f]{64})", path)
            if method == "GET" and artifact:
                from urllib.parse import parse_qs

                query = parse_qs(environ.get("QUERY_STRING", ""))
                token = (query.get("token") or [""])[0]
                stored, metadata = self.catalog.resolve_download(
                    token, artifact.group(1), principal, self.signer
                )
                data = stored.read_bytes()
                start_response(
                    "200 OK",
                    [
                        ("Content-Type", "application/octet-stream"),
                        ("Content-Length", str(len(data))),
                        (
                            "Content-Disposition",
                            'attachment; filename="'
                            + re.sub(r"[^A-Za-z0-9._-]", "_", metadata["filename"])
                            + '"',
                        ),
                        ("Cache-Control", "private, no-store"),
                        ("X-Content-SHA256", metadata["sha256"]),
                    ],
                )
                return [data]
            if method == "POST" and path == "/v1/chat/completions":
                if not self.runtime:
                    raise ModelHubError("local_runtime_unavailable")
                length = int(environ.get("CONTENT_LENGTH") or 0)
                if length < 0 or length > 1024 * 1024:
                    raise ModelHubError("inference_request_body_too_large")
                request = json.loads(environ["wsgi.input"].read(length) or b"{}")
                model_id = request.get("model")
                candidates = [
                    row
                    for row in self.catalog.list_models(principal)
                    if row["model_id"] == model_id
                ]
                if not candidates:
                    raise ModelHubError("model_not_found_or_not_authorized")
                revision = request.get("revision")
                if not isinstance(revision, str) or not REVISION.fullmatch(revision):
                    raise ModelHubError(
                        "immutable_model_revision_required_for_inference"
                    )
                record = self.catalog.get_model(model_id, revision, principal)
                runtime_model = (record["manifest"].get("runtime") or {}).get(
                    "ollama_model"
                ) or model_id
                runtime_inventory = self.runtime.list_models()
                loaded = (
                    runtime_inventory.get("models", [])
                    if isinstance(runtime_inventory, dict)
                    else []
                )
                loaded_names = {
                    item.get("name") for item in loaded if isinstance(item, dict)
                }
                if runtime_model not in loaded_names:
                    raise ModelHubError("model_not_loaded_in_selected_local_runtime")
                result = self.runtime.chat(runtime_model, request.get("messages") or [])
                text = result.get("response", "")
                return self._json(
                    start_response,
                    "200 OK",
                    {
                        "id": "buddy-local-" + result.get("response_sha256", "")[:16],
                        "object": "chat.completion",
                        "model": model_id,
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": text},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {
                            "prompt_tokens": result.get("prompt_eval_count", 0) or 0,
                            "completion_tokens": result.get("eval_count", 0) or 0,
                        },
                        "runtime": "local_ollama",
                        "remote_fallback": False,
                    },
                )
            return self._json(
                start_response, "404 Not Found", {"error": "route_not_found"}
            )
        except (
            ModelHubError,
            ModelManifestError,
            ValueError,
            KeyError,
            json.JSONDecodeError,
        ) as exc:
            return self._json(start_response, "403 Forbidden", {"error": str(exc)})
        except Exception:  # noqa: BLE001 - reported as a 502.
            return self._json(
                start_response,
                "502 Bad Gateway",
                {"error": "local_runtime_or_backend_failure"},
            )


def create_wsgi_app(
    catalog: ModelCatalog,
    signer: DownloadTokenSigner,
    runtime: Any,
    authenticate: Callable[[dict[str, Any]], dict[str, Any] | None],
    register_model: (
        Callable[[dict[str, Any], dict[str, str], dict[str, Any]], dict[str, Any]]
        | None
    ) = None,
    backend_probe: Callable[[], dict[str, Any]] | None = None,
) -> ModelHubWSGI:
    """Create an API app; trust verifiers and authentication are injected and deny by default."""
    return ModelHubWSGI(
        catalog,
        signer,
        runtime,
        authenticate,
        register_model=register_model,
        backend_probe=backend_probe,
    )
