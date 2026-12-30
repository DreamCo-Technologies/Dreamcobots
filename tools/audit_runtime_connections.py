from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import re
import secrets
import subprocess
import threading
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "website" / "data" / "buddy-connection-catalog.json"
EVIDENCE = ROOT / "config" / "runtime-connection-evidence.json"
OUT = ROOT / "config" / "generated" / "runtime-connection-readiness.json"
REPORT = ROOT / "reports" / "RUNTIME_CONNECTION_READINESS.md"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
PROBE_ROOT = Path("artifacts/telemetry/runtime-probes")


def valid_timestamp(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_probe_receipt(root: Path, evidence: dict) -> tuple[bool, str]:
    """Require a committed, hash-pinned probe receipt before trusting a status."""
    status = evidence.get("status")
    if status not in {"runtime_verified", "sandbox_verified"}:
        return False, "status_not_verifiable"
    required = {
        "connection_id",
        "status",
        "tested_at",
        "probe_type",
        "evidence_reference",
        "evidence_sha256",
        "commit_sha",
    }
    if not required.issubset(evidence):
        return False, "missing_evidence_fields"
    if not valid_timestamp(evidence.get("tested_at")):
        return False, "invalid_tested_at"
    if (
        not isinstance(evidence.get("probe_type"), str)
        or not evidence["probe_type"].strip()
    ):
        return False, "invalid_probe_type"
    if not isinstance(evidence.get("commit_sha"), str) or not SHA_RE.fullmatch(
        evidence["commit_sha"]
    ):
        return False, "invalid_commit_sha"
    reference = evidence.get("evidence_reference")
    if not isinstance(reference, str):
        return False, "invalid_evidence_reference"
    relative = Path(reference)
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or relative.parts[: len(PROBE_ROOT.parts)] != PROBE_ROOT.parts
    ):
        return False, "probe_reference_outside_allowlisted_directory"
    path = (root / relative).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return False, "probe_reference_escapes_repository"
    if not path.is_file():
        return False, "probe_receipt_missing"
    raw = path.read_bytes()
    if evidence.get("evidence_sha256") != hashlib.sha256(raw).hexdigest():
        return False, "probe_receipt_hash_mismatch"
    try:
        receipt = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False, "probe_receipt_invalid_json"
    if (
        not isinstance(receipt, dict)
        or receipt.get("schema") != "dreamco.runtime_connection_probe.v1"
    ):
        return False, "probe_receipt_schema_mismatch"
    for field in ("connection_id", "tested_at", "probe_type", "commit_sha"):
        if receipt.get(field) != evidence.get(field):
            return False, "probe_" + field + "_mismatch"
    expected_environment = "production" if status == "runtime_verified" else "sandbox"
    if receipt.get("environment") != expected_environment:
        return False, "probe_environment_mismatch"
    if receipt.get("result") != "success":
        return False, "probe_not_successful"
    http_status = receipt.get("http_status")
    if (
        isinstance(http_status, bool)
        or not isinstance(http_status, int)
        or not 200 <= http_status < 300
    ):
        return False, "probe_http_status_not_successful"
    return True, "verified_probe_receipt"


def build_readiness(catalog: dict, evidence_doc: dict, root: Path) -> dict:
    evidence_by = {
        row.get("connection_id"): row
        for row in evidence_doc.get("evidence", [])
        if isinstance(row, dict) and row.get("connection_id")
    }
    rows, errors = [], []
    for profile in catalog.get("platform_profiles", []):
        cid = profile.get("id")
        evidence = evidence_by.get(cid)
        if evidence and evidence.get("status") in {
            "runtime_verified",
            "sandbox_verified",
        }:
            valid, reason = validate_probe_receipt(root, evidence)
            if valid:
                state = evidence["status"]
            else:
                state = "blocked"
                errors.append({"connection_id": cid, "reason": reason})
        elif evidence and evidence.get("status") in {"blocked", "revoked"}:
            state = evidence["status"]
        else:
            auth = profile.get("auth_method")
            auth_row = next(
                (x for x in catalog.get("auth_methods", []) if x.get("id") == auth),
                None,
            )
            auth_status = (auth_row or {}).get("status")
            if auth_status == "adapter_ready":
                state = "adapter_ready"
            elif auth_status in {"user_handoff", "configuration_required"}:
                state = "credentials_required"
            else:
                state = "declared"
        rows.append(
            {
                "connection_id": cid,
                "label": profile.get("label"),
                "contract": profile.get("contract"),
                "auth_method": profile.get("auth_method"),
                "state": state,
                "runtime_verified": state == "runtime_verified",
                "evidence_reference": (evidence or {}).get("evidence_reference"),
                "tested_at": (evidence or {}).get("tested_at"),
            }
        )
    verified = sum(1 for row in rows if row["runtime_verified"])
    return {
        "schema": "dreamco.runtime_connection_readiness.v1",
        "connection_count": len(rows),
        "runtime_verified_count": verified,
        "all_declared_runtime_connections_verified": bool(rows)
        and verified == len(rows),
        "connections": rows,
        "evidence_validation_errors": errors,
        "truth_boundary": evidence_doc["truth_rule"],
    }


def _clean_commit(root: Path) -> str:
    """Bind a receipt to this checkout rather than a caller-supplied SHA."""
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    commit = result.stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    if not SHA_RE.fullmatch(commit) or status.stdout.strip():
        raise RuntimeError(
            "A clean committed source checkout is required for a probe receipt."
        )
    return commit


def _probe_local_bridge_health() -> tuple[int, int]:
    """Exercise the actual bridge handler over a fresh isolated loopback socket."""
    # Both module and documented direct-script invocation are supported.
    if __package__:
        from .buddy_local_bridge import BridgeState, BuddyLocalHandler
    else:
        from buddy_local_bridge import BridgeState, BuddyLocalHandler

    suppressed_request_logs = 0

    class SandboxHealthHandler(BuddyLocalHandler):
        # The normal bridge also serves static files and approved action routes.
        # This ephemeral probe exposes ONLY its genuine read-only health handler.
        def do_GET(self) -> None:
            if self.path != "/api/local/health":
                self._json(HTTPStatus.NOT_FOUND, {"ok": False})
                return
            super().do_GET()

        def do_HEAD(self) -> None:
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

        def do_POST(self) -> None:
            self._json(HTTPStatus.METHOD_NOT_ALLOWED, {"ok": False})

        def log_message(self, _format: str, *_args: object) -> None:
            # Count suppressed messages without retaining or formatting request data.
            # The cap prevents even a burst of local traffic growing diagnostic state.
            nonlocal suppressed_request_logs
            suppressed_request_logs = min(suppressed_request_logs + 1, 255)

    session_token = secrets.token_urlsafe(32)
    with ThreadingHTTPServer(("127.0.0.1", 0), SandboxHealthHandler) as server:
        server.bridge_state = BridgeState(token=session_token)  # type: ignore[attr-defined]
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:

            def request(
                method: str, path: str, headers: dict[str, str]
            ) -> tuple[int, bytes]:
                connection = http.client.HTTPConnection(
                    "127.0.0.1", server.server_port, timeout=5
                )
                try:
                    connection.request(method, path, headers=headers)
                    response = connection.getresponse()
                    body = response.read(8193)
                    if len(body) > 8192:
                        raise RuntimeError(
                            "Sandbox bridge returned an oversized health response."
                        )
                    return response.status, body
                finally:
                    connection.close()

            def request_health(headers: dict[str, str]) -> tuple[int, dict]:
                status, body = request("GET", "/api/local/health", headers)
                document = json.loads(body)
                if not isinstance(document, dict):
                    raise TypeError(
                        "Sandbox bridge returned an invalid health response."
                    )
                return status, document

            get_other, _ = request("GET", "/", {})
            head_other, _ = request("HEAD", "/", {})
            post_other, _ = request("POST", "/api/local/pause", {})
            unauthorized, denied = request_health({})
            wrong_session, invalid = request_health({"Authorization": "Bearer invalid"})
            authorized, ready = request_health(
                {"Authorization": f"Bearer {session_token}"}
            )
            if (
                suppressed_request_logs < 6
                or get_other != HTTPStatus.NOT_FOUND
                or head_other != HTTPStatus.METHOD_NOT_ALLOWED
                or post_other != HTTPStatus.METHOD_NOT_ALLOWED
                or unauthorized != HTTPStatus.UNAUTHORIZED
                or denied.get("ok") is not False
                or wrong_session != HTTPStatus.UNAUTHORIZED
                or invalid.get("ok") is not False
                or authorized != HTTPStatus.OK
                or ready.get("ok") is not True
                or ready.get("connected") is not True
                or ready.get("schema") != "dreamco.buddy_local_bridge.v1"
                or ready.get("host") != "127.0.0.1"
                or ready.get("retention") != "memory_only_last_50_events"
                or ready.get("audit") != []
            ):
                raise RuntimeError(
                    "Sandbox bridge health/authentication contract failed."
                )
            return unauthorized, authorized
        finally:
            server.shutdown()
            worker.join(timeout=5)


def write_local_sandbox_receipt(root: Path) -> dict:
    """Write only genuine sandbox evidence; never promote the canonical ledger."""
    root = root.resolve()
    catalog = json.loads(
        (root / "website/data/buddy-connection-catalog.json").read_text(
            encoding="utf-8"
        )
    )
    if (
        sum(
            profile.get("id") == "local_device"
            for profile in catalog["platform_profiles"]
        )
        != 1
    ):
        raise RuntimeError(
            "The canonical local-device connection is missing or ambiguous."
        )
    commit = _clean_commit(root)
    unauthorized, authorized = _probe_local_bridge_health()
    if (unauthorized, authorized) != (HTTPStatus.UNAUTHORIZED, HTTPStatus.OK):
        raise RuntimeError("Sandbox bridge health/authentication contract failed.")
    if _clean_commit(root) != commit:
        raise RuntimeError("Source checkout changed during the sandbox probe.")
    tested_at = datetime.now(UTC)
    receipt = {
        "schema": "dreamco.runtime_connection_probe.v1",
        "connection_id": "local_device",
        "tested_at": tested_at.isoformat(),
        "probe_type": "isolated_loopback_authenticated_health",
        "commit_sha": commit,
        "environment": "sandbox",
        "result": "success",
        "http_status": authorized,
        "unauthenticated_http_status": unauthorized,
        "scope": "ephemeral local bridge process; no owner device or external provider connection",
    }
    relative = (
        PROBE_ROOT
        / f"local-device-sandbox-{commit}-{tested_at.strftime('%Y%m%dT%H%M%S%fZ')}.json"
    )
    path = root / relative
    if path.resolve() != path:
        raise RuntimeError("Sandbox receipt path must not traverse a symlink.")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with path.open("xb") as stream:
        stream.write(raw)
    # Ready for separate review/ledger admission, but does not modify any ledger.
    return {
        "connection_id": receipt["connection_id"],
        "status": "sandbox_verified",
        "tested_at": receipt["tested_at"],
        "probe_type": receipt["probe_type"],
        "evidence_reference": relative.as_posix(),
        "evidence_sha256": hashlib.sha256(raw).hexdigest(),
        "commit_sha": commit,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit runtime connection evidence without promoting claims."
    )
    parser.add_argument(
        "--probe-local-sandbox",
        action="store_true",
        help="Run a fresh isolated read-only loopback bridge probe and print a sandbox-only receipt candidate.",
    )
    args = parser.parse_args()
    if args.probe_local_sandbox:
        try:
            candidate = write_local_sandbox_receipt(ROOT)
        except (
            OSError,
            ValueError,
            RuntimeError,
            KeyError,
            TypeError,
            http.client.HTTPException,
            subprocess.SubprocessError,
        ):
            # Avoid exposing exception contents if a transport or environment fails.
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": "Local sandbox probe failed; no successful evidence admitted.",
                    }
                )
            )
            return 1
        print(json.dumps(candidate, indent=2))
        return 0
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    evidence_doc = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    payload = build_readiness(catalog, evidence_doc, ROOT)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Runtime Connection Readiness",
        "",
        f"- Declared platform connections: **{payload['connection_count']}**",
        f"- Runtime verified: **{payload['runtime_verified_count']}**",
        f"- All verified: **{'yes' if payload['all_declared_runtime_connections_verified'] else 'no'}**",
        "",
        "| Connection | State | Auth | Runtime evidence |",
        "| --- | --- | --- | --- |",
    ]
    for row in payload["connections"]:
        lines.append(
            f"| {row['label']} | {row['state']} | {row['auth_method']} | {row['evidence_reference'] or 'none'} |"
        )
    if payload["evidence_validation_errors"]:
        lines.extend(["", "## Invalid evidence receipts", ""])
        for error in payload["evidence_validation_errors"]:
            lines.append(f"- {error['connection_id']}: {error['reason']}")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": not payload["evidence_validation_errors"],
                "connections": payload["connection_count"],
                "runtime_verified": payload["runtime_verified_count"],
                "all_verified": payload["all_declared_runtime_connections_verified"],
                "invalid_evidence": len(payload["evidence_validation_errors"]),
            },
            indent=2,
        )
    )
    return 0 if not payload["evidence_validation_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
