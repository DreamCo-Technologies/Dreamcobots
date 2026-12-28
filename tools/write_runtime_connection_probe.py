"""Actual owner-operated, read-only Buddy runtime probes.

No network on import. Use a private host config and manually approved signing
key. The CLI refuses non-interactive consent; never run as a production dispatch.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import ipaddress
import json
import os
import queue
import re
import secrets
import socket
import ssl
import stat
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

ROOT = Path(__file__).resolve().parents[1]
TRUST = Path("config/runtime-probe-trusted-signers.json")
MANIFEST = Path("config/runtime-connection-evidence.json")
PROBES = Path("artifacts/telemetry/runtime-probes")
GITHUB_USER = "https://api.github.com/user"
GITHUB_REPO = "https://api.github.com/repos/DreamCo-Technologies/Dreamcobots"
CONNECTION_IDS = {"github", "custom_app", "local_device"}
TOKEN_ENV = {
    "github": "GITHUB_TOKEN",
    "custom_app": "BUDDY_CUSTOM_APP_READ_TOKEN",
    "local_device": "BUDDY_DEVICE_PROBE_TOKEN",
}
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SIGNER_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
HOST_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
PATH_RE = re.compile(r"^/[A-Za-z0-9._~/-]{0,240}$")
MAX_BODY = 65536
MAX_CONFIG = 16384


class ProbeError(ValueError):
    """Fixed safe error codes, never provider responses or credential values."""


def canonical(value: dict) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode()


def stamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def instant(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value)
        if result.tzinfo is None:
            raise ValueError
        return result.astimezone(UTC)
    except (AttributeError, ValueError) as exc:
        raise ProbeError("invalid_timestamp") from exc


def public_key(encoded: str) -> Ed25519PublicKey:
    try:
        return Ed25519PublicKey.from_public_bytes(
            base64.b64decode(encoded, validate=True)
        )
    except (ValueError, TypeError) as exc:
        raise ProbeError("invalid_public_key") from exc


def verify_signature(key: Ed25519PublicKey, value: dict, encoded: str) -> None:
    try:
        key.verify(base64.b64decode(encoded, validate=True), canonical(value))
    except (ValueError, TypeError, InvalidSignature) as exc:
        raise ProbeError("invalid_signature") from exc


def trusted_key(
    registry: dict, signer_id: str, environment: str, connection_id: str
) -> Ed25519PublicKey:
    if registry.get("schema") != "dreamco.runtime_probe_trusted_signers.v1":
        raise ProbeError("invalid_trust_registry")
    if not isinstance(signer_id, str) or not SIGNER_RE.fullmatch(signer_id):
        raise ProbeError("untrusted_signer")
    matches = [
        r
        for r in registry.get("signers", [])
        if isinstance(r, dict) and r.get("signer_id") == signer_id
    ]
    if len(matches) != 1:
        raise ProbeError("untrusted_signer")
    row = matches[0]
    environments = row.get("environments")
    connections = row.get("connection_ids")
    if (
        row.get("approved") is not True
        or not isinstance(environments, list)
        or not isinstance(connections, list)
        or any(item not in {"sandbox", "production"} for item in environments)
        or any(item not in CONNECTION_IDS for item in connections)
        or environment not in environments
        or connection_id not in connections
    ):
        raise ProbeError("signer_scope_denied")
    return public_key(row.get("public_key_ed25519", ""))


def validate_endpoint(url: str) -> tuple[str, str]:
    try:
        p = urlsplit(url)
        host = p.hostname or ""
        if (
            p.scheme != "https"
            or p.username
            or p.password
            or p.port not in (None, 443)
            or p.query
            or p.fragment
        ):
            raise ValueError
        if (
            not HOST_RE.fullmatch(host)
            or not PATH_RE.fullmatch(p.path)
            or any(x in {".", ".."} for x in p.path.split("/"))
        ):
            raise ValueError
        if p.netloc not in {host, host + ":443"}:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ProbeError("endpoint_not_allowed") from exc
    return host, p.path


def public_addresses(host: str) -> list[str]:
    # Bounded DNS resolution; reject mixed public/private answers before connecting.
    results = queue.Queue(maxsize=1)

    def resolve():
        try:
            results.put(socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM))
        except OSError:
            results.put([])

    threading.Thread(target=resolve, daemon=True).start()
    try:
        addresses = sorted({i[4][0] for i in results.get(timeout=3)})
        if (
            not addresses
            or len(addresses) > 8
            or any(
                not ipaddress.ip_address(a).is_global
                or ipaddress.ip_address(a).is_multicast
                for a in addresses
            )
        ):
            raise ValueError
    except (ValueError, queue.Empty) as exc:
        raise ProbeError("unsafe_or_unavailable_dns") from exc
    return addresses


class PinnedHTTPS(http.client.HTTPSConnection):
    """Pin screened IP while verifying TLS certificate against original hostname."""

    def __init__(self, host: str, address: str, timeout: float):
        super().__init__(
            host, port=443, timeout=timeout, context=ssl.create_default_context()
        )
        self.address = address

    def connect(self) -> None:
        sock = socket.create_connection((self.address, 443), timeout=self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def get_json(
    endpoint: str, token: str | None = None, query: dict | None = None
) -> tuple[int, dict]:
    """Actual bounded GET; no proxy, redirect, compression or response logging."""
    host, path = validate_endpoint(endpoint)
    addresses = public_addresses(host)
    deadline = time.monotonic() + 10
    conn = PinnedHTTPS(host, addresses[0], timeout=5)
    headers = {
        "Accept": "application/json",
        "User-Agent": "DreamCo-runtime-probe/1",
        "Accept-Encoding": "identity",
    }
    if token is not None:
        if (
            not token
            or len(token) > 4096
            or any(ord(c) < 33 or ord(c) > 126 for c in token)
        ):
            raise ProbeError("invalid_runtime_token")
        headers["Authorization"] = f"Bearer {token}"
    if query:
        if set(query) != {"nonce", "commit_sha", "environment", "expires_at"}:
            raise ProbeError("invalid_challenge_query")
        path += "?" + urlencode(query)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        status = response.status
        if 300 <= status < 400:
            raise ProbeError("redirect_denied")
        if not 200 <= status < 300:
            return status, {}
        if response.getheader("Content-Encoding", "identity").lower() != "identity":
            raise ProbeError("unsupported_response_encoding")
        length = response.getheader("Content-Length")
        if length is not None and (not length.isdecimal() or int(length) > MAX_BODY):
            raise ProbeError("response_too_large")
        data = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProbeError("probe_deadline_exceeded")
            if conn.sock is not None:
                conn.sock.settimeout(min(remaining, 5))
            chunk = response.read1(min(8192, MAX_BODY + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > MAX_BODY:
                raise ProbeError("response_too_large")
        value = json.loads(data)
        if not isinstance(value, dict):
            raise ProbeError("invalid_probe_response")
        return status, value
    except ProbeError:
        raise
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise ProbeError("probe_transport_failed") from exc
    finally:
        conn.close()


def challenge(commit_sha: str, environment: str, now: datetime) -> dict:
    return {
        "nonce": secrets.token_hex(32),
        "commit_sha": commit_sha,
        "environment": environment,
        "expires_at": stamp(now + timedelta(seconds=60)),
    }


def sign_device_challenge(
    value: dict, device_key: Ed25519PrivateKey, now: datetime
) -> dict:
    """Adapter on the actual paired device calls this only after owner auth."""
    if (
        set(value) != {"nonce", "commit_sha", "environment", "expires_at"}
        or not re.fullmatch(r"[a-f0-9]{64}", value.get("nonce", ""))
        or not SHA_RE.fullmatch(value.get("commit_sha", ""))
        or value.get("environment") not in {"sandbox", "production"}
    ):
        raise ProbeError("invalid_device_challenge")
    expires = instant(value["expires_at"])
    if not now < expires <= now + timedelta(seconds=60):
        raise ProbeError("device_challenge_expired")
    return {
        "challenge": value,
        "signature": base64.b64encode(device_key.sign(canonical(value))).decode(),
    }


def verify_device_challenge(
    expected: dict, response: dict, device_key: Ed25519PublicKey, now: datetime
) -> None:
    if set(response) != {"challenge", "signature"} or response["challenge"] != expected:
        raise ProbeError("device_challenge_mismatch")
    if now >= instant(expected["expires_at"]):
        raise ProbeError("device_challenge_expired")
    verify_signature(device_key, expected, response["signature"])


def require_authenticated(
    request, endpoint: str, token: str, query: dict | None = None
) -> tuple[int, dict]:
    unauthenticated, _ = request(endpoint, None, query)
    if unauthenticated not in {401, 403}:
        raise ProbeError("endpoint_does_not_prove_authentication")
    status, body = request(endpoint, token, query)
    if (
        isinstance(status, bool)
        or not isinstance(status, int)
        or not 200 <= status < 300
    ):
        raise ProbeError("authenticated_probe_not_successful")
    return status, body


def perform_probe(
    connection_id: str,
    config: dict,
    token: str,
    *,
    request=get_json,
    clock=lambda: datetime.now(UTC),
) -> dict:
    """CLI always uses get_json; tests inject sandbox fixtures only."""
    if connection_id not in CONNECTION_IDS or not token:
        raise ProbeError("connection_or_credential_missing")
    commit = config.get("commit_sha", "")
    environment = config.get("environment")
    if not SHA_RE.fullmatch(commit) or environment not in {"production", "sandbox"}:
        raise ProbeError("invalid_runtime_identity")
    if connection_id == "github":
        _, account = require_authenticated(request, GITHUB_USER, token)
        if (
            not isinstance(account.get("login"), str)
            or account["login"].casefold() != config.get("github_login", "").casefold()
            or not account.get("login")
        ):
            raise ProbeError("github_owner_mismatch")
        status, repo = request(GITHUB_REPO, token, None)
        if (
            not isinstance(status, int)
            or isinstance(status, bool)
            or not 200 <= status < 300
            or repo.get("full_name", "").casefold()
            != "dreamco-technologies/dreamcobots"
        ):
            raise ProbeError("github_repository_mismatch")
        probe_type = "authenticated_repository_metadata"
    elif connection_id == "custom_app":
        endpoint = config.get("custom_app_endpoint", "")
        validate_endpoint(endpoint)
        status, body = require_authenticated(request, endpoint, token)
        field, expected = (
            config.get("custom_app_expected_field"),
            config.get("custom_app_expected_value"),
        )
        if (
            not isinstance(field, str)
            or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", field)
            or not isinstance(expected, (str, bool, int))
            or field not in body
            or type(body[field]) is not type(expected)
            or body[field] != expected
        ):
            raise ProbeError("custom_app_response_contract_failed")
        probe_type = "authenticated_read_only_api_health"
    else:
        endpoint = config.get("device_endpoint", "")
        validate_endpoint(endpoint)
        expected = challenge(commit, environment, clock())
        status, response = require_authenticated(request, endpoint, token, expected)
        verify_device_challenge(
            expected,
            response,
            public_key(config.get("device_public_key_ed25519", "")),
            clock(),
        )
        probe_type = "authenticated_signed_device_challenge"
    now = clock()
    return {
        "schema": "dreamco.runtime_connection_probe.v1",
        "connection_id": connection_id,
        "tested_at": stamp(now),
        "expires_at": stamp(now + timedelta(days=7)),
        "probe_type": probe_type,
        "commit_sha": commit,
        "environment": environment,
        "result": "success",
        "http_status": status,
        "receipt_nonce": secrets.token_hex(32),
    }


def sign_receipt(
    payload: dict, key: Ed25519PrivateKey, registry: dict, signer_id: str
) -> dict:
    expected = trusted_key(
        registry, signer_id, payload["environment"], payload["connection_id"]
    )
    if expected.public_bytes_raw() != key.public_key().public_bytes_raw():
        raise ProbeError("signer_private_key_mismatch")
    signed = {**payload, "signer_id": signer_id}
    return {
        **signed,
        "signature_ed25519": base64.b64encode(key.sign(canonical(signed))).decode(),
    }


def verify_receipt_signature(
    receipt: dict, registry: dict, now: datetime | None = None
) -> None:
    required = {
        "schema",
        "connection_id",
        "tested_at",
        "expires_at",
        "probe_type",
        "commit_sha",
        "environment",
        "result",
        "http_status",
        "receipt_nonce",
        "signer_id",
        "signature_ed25519",
    }
    if (
        set(receipt) != required
        or receipt.get("schema") != "dreamco.runtime_connection_probe.v1"
        or receipt.get("connection_id") not in CONNECTION_IDS
        or receipt.get("environment") not in {"sandbox", "production"}
        or not SHA_RE.fullmatch(receipt.get("commit_sha", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", receipt.get("receipt_nonce", ""))
    ):
        raise ProbeError("invalid_signed_receipt")
    expected_types = {
        "github": "authenticated_repository_metadata",
        "custom_app": "authenticated_read_only_api_health",
        "local_device": "authenticated_signed_device_challenge",
    }
    code = receipt["http_status"]
    if (
        receipt["result"] != "success"
        or type(code) is not int
        or not 200 <= code < 300
        or receipt["probe_type"] != expected_types[receipt["connection_id"]]
    ):
        raise ProbeError("invalid_probe_success_contract")
    now = now or datetime.now(UTC)
    tested, expires = instant(receipt["tested_at"]), instant(receipt["expires_at"])
    if not tested <= now + timedelta(
        seconds=30
    ) or not now < expires <= tested + timedelta(days=7):
        raise ProbeError("receipt_expired_or_invalid_time")
    key = trusted_key(
        registry, receipt["signer_id"], receipt["environment"], receipt["connection_id"]
    )
    verify_signature(
        key,
        {k: v for k, v in receipt.items() if k != "signature_ed25519"},
        receipt["signature_ed25519"],
    )


def private_file(path: Path, root: Path) -> bytes:
    if path.is_symlink() or path.resolve().is_relative_to(root.resolve()):
        raise ProbeError("private_config_must_be_outside_repository")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        actual = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(actual.st_mode)
            or actual.st_mode & 0o077
            or actual.st_uid != os.getuid()
            or actual.st_size > MAX_CONFIG
        ):
            raise ProbeError("private_file_permissions_invalid")
        data = stream.read(MAX_CONFIG + 1)
        if len(data) > MAX_CONFIG:
            raise ProbeError("private_file_too_large")
        return data


def load_signing_key(path: Path, root: Path) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(private_file(path, root), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ProbeError("signing_key_type_invalid")
    return key


def safe_workspace_path(root: Path, relative: Path) -> Path:
    current = root
    for part in relative.parts:
        if part in {"..", "."}:
            raise ProbeError("unsafe_evidence_path")
        current = current / part
        if current.is_symlink():
            raise ProbeError("unsafe_evidence_path")
    if not current.resolve().is_relative_to(root.resolve()):
        raise ProbeError("unsafe_evidence_path")
    return current


def persist_receipt(root: Path, receipt: dict, registry: dict) -> Path:
    """Propose local evidence files only; no automatic commit or publication."""
    verify_receipt_signature(receipt, registry)
    directory = safe_workspace_path(root, PROBES)
    directory.mkdir(parents=True, exist_ok=True)
    relative = PROBES / (
        receipt["connection_id"] + "-" + receipt["receipt_nonce"] + ".json"
    )
    path = safe_workspace_path(root, relative)
    manifest = safe_workspace_path(root, MANIFEST)
    lock = safe_workspace_path(root, Path(str(MANIFEST) + ".lock"))
    fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    temporary = manifest.with_name(manifest.name + "." + secrets.token_hex(12) + ".tmp")
    try:
        data = json.loads(manifest.read_text())
        if data.get("schema") != "dreamco.runtime_connection_evidence.v1":
            raise ProbeError("invalid_evidence_manifest")
        raw = canonical(receipt) + b"\n"
        with os.fdopen(
            os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644),
            "wb",
        ) as output:
            output.write(raw)
        row = {
            k: receipt[k]
            for k in ("connection_id", "tested_at", "probe_type", "commit_sha")
        }
        row.update(
            status=(
                "runtime_verified"
                if receipt["environment"] == "production"
                else "sandbox_verified"
            ),
            evidence_reference=relative.as_posix(),
            evidence_sha256=hashlib.sha256(raw).hexdigest(),
        )
        data["evidence"] = [
            r
            for r in data.get("evidence", [])
            if r.get("connection_id") != receipt["connection_id"]
        ] + [row]
        with os.fdopen(
            os.open(
                temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644
            ),
            "wb",
        ) as output:
            output.write(json.dumps(data, indent=2).encode() + b"\n")
        os.replace(temporary, manifest)
    finally:
        temporary.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
    return relative


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--connection", required=True, choices=sorted(CONNECTION_IDS))
    parser.add_argument(
        "--config",
        required=True,
        type=Path,
        help="Owner-reviewed private host config outside repository, mode 0600",
    )
    args = parser.parse_args()
    try:
        config = json.loads(private_file(args.config, ROOT))
        if (
            config.get("schema") != "dreamco.runtime_probe_host_config.v1"
            or config.get("owner_approved") is not True
            or args.connection not in config.get("approved_connections", [])
        ):
            raise ProbeError("owner_configuration_not_approved")
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        if (
            head != config.get("commit_sha")
            or head != os.environ.get("BUDDY_DEPLOYED_COMMIT_SHA")
            or config.get("environment") != os.environ.get("BUDDY_DEPLOYED_ENVIRONMENT")
        ):
            raise ProbeError("deployment_commit_or_environment_mismatch")
        changed = subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD", "--"], cwd=ROOT, text=True
        ).splitlines()
        if any(
            path != MANIFEST.as_posix() and not path.startswith(PROBES.as_posix() + "/")
            for path in changed
        ):
            raise ProbeError("dirty_runtime_checkout")
        untracked = (
            subprocess.check_output(
                ["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT
            )
            .decode()
            .split("\0")
        )
        if any(
            path and not path.startswith(PROBES.as_posix() + "/") for path in untracked
        ):
            raise ProbeError("untracked_runtime_checkout")
        registry = json.loads(safe_workspace_path(ROOT, TRUST).read_text())
        key = load_signing_key(Path(config["signing_key_file"]), ROOT)
        expected = trusted_key(
            registry, config["signer_id"], config["environment"], args.connection
        )
        if expected.public_bytes_raw() != key.public_key().public_bytes_raw():
            raise ProbeError("signer_private_key_mismatch")
        if not sys.stdin.isatty():
            raise ProbeError("interactive_owner_approval_required")
        endpoint = (
            GITHUB_REPO
            if args.connection == "github"
            else config.get(
                (
                    "custom_app_endpoint"
                    if args.connection == "custom_app"
                    else "device_endpoint"
                ),
                "",
            )
        )
        validate_endpoint(endpoint)
        print(
            f"Read-only {args.connection} probe for {config['environment']} using reviewed endpoint {endpoint}; local signed evidence only."
        )
        if (
            input(f"Type APPROVE {args.connection} to run the probe: ")
            != f"APPROVE {args.connection}"
        ):
            raise ProbeError("owner_did_not_approve")
        payload = perform_probe(
            args.connection, config, os.environ.get(TOKEN_ENV[args.connection], "")
        )
        path = persist_receipt(
            ROOT, sign_receipt(payload, key, registry, config["signer_id"]), registry
        )
        print(f"Signed local evidence proposed: {path}; review and commit separately.")
        return 0
    except ProbeError as exc:
        print(f"Probe blocked: {exc}", file=sys.stderr)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        print(
            "Probe blocked: invalid configuration, unavailable runtime or evidence write failure",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
