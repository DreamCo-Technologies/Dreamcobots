#!/usr/bin/env python3
"""Read-only, explicitly opt-in probes against an already-deployed production runtime."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "config/generated/live-production-runtime-smoke.json"
EVIDENCE_REFERENCE = "config/generated/live-production-runtime-smoke.json"
TIMEOUT_SECONDS = 10


def validate_https_url(value: str) -> tuple[str, str]:
    """Reject credentials, fragments, local hosts, and non-HTTPS probe targets."""
    parsed = urllib.parse.urlsplit(value.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("production probe URL must be HTTPS and include a host")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("production probe URL must not contain credentials, query, or fragment")
    host = parsed.hostname.lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal", ".test")):
        raise ValueError("production probe URL must not target a local or test hostname")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address and (address.is_private or address.is_loopback or address.is_link_local or address.is_reserved):
        raise ValueError("production probe URL must not target a private or reserved IP address")
    return value.rstrip("/"), host


def request_json(url: str, token: str = "", timeout: int = TIMEOUT_SECONDS):
    """Perform one GET and return status, parsed JSON, raw bytes, and a safe error code."""
    headers = {"Accept": "application/json", "User-Agent": "DreamCo-ReadOnly-Production-Smoke/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                parsed = {}
            return response.status, parsed if isinstance(parsed, dict) else {}, raw, None
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed = {}
        return exc.code, parsed if isinstance(parsed, dict) else {}, raw, f"http_{exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, {}, b"", type(exc).__name__


def build_receipt(
    *,
    health_status: int | None,
    health: dict[str, Any],
    health_raw: bytes,
    health_error: str | None,
    readiness_status: int | None,
    readiness: dict[str, Any],
    readiness_raw: bytes,
    readiness_error: str | None,
    health_url: str,
    readiness_url: str,
    target_host: str,
    commit_sha: str,
    run_id: str,
    run_attempt: str,
    tested_at: str | None = None,
) -> dict[str, Any]:
    checks_doc = readiness.get("checks")
    checks_doc = checks_doc if isinstance(checks_doc, dict) else {}
    checks = {
        "database_configured": checks_doc.get("databaseConfigured") is True,
        "database_healthy": checks_doc.get("databaseHealthy") is True,
        "route_runtime_initialized": (
            checks_doc.get("routeRuntimeInitialized") is True
            and checks_doc.get("routeRuntimeFailure") is None
            and health.get("routeRuntimeInitialized") is True
            and health.get("routeRuntimeFailure") is None
            and health.get("runtimeMode") == "full"
        ),
    }
    external_configuration = {
        "stripe": checks_doc.get("stripeConfigured") is True,
        "stripe_webhook": checks_doc.get("stripeWebhookConfigured") is True,
        "openai": checks_doc.get("openaiConfigured") is True,
    }
    application_ready = readiness.get("ready") is True
    try:
        commit = commit_sha.lower()
        valid_commit = re.fullmatch(r"[0-9a-f]{40}", commit) is not None
    except AttributeError:
        commit, valid_commit = "", False
    try:
        workflow_run_id = int(run_id)
        workflow_attempt = int(run_attempt)
        valid_run = workflow_run_id > 0 and workflow_attempt > 0
    except (TypeError, ValueError):
        workflow_run_id, workflow_attempt, valid_run = 0, 0, False
    failures = []
    if not valid_commit:
        failures.append("missing_or_invalid_workflow_commit_binding")
    if not valid_run:
        failures.append("missing_or_invalid_workflow_run_binding")
    if health_status != 200 or health.get("ok") is not True:
        failures.append("live_health_probe_failed")
    if health.get("environment") != "production":
        failures.append("target_environment_not_confirmed_production")
    if readiness_status != 200 or not application_ready:
        failures.append("live_application_readiness_failed")
    for name, passed in checks.items():
        if not passed:
            failures.append(name)
    for name, passed in external_configuration.items():
        if not passed:
            failures.append(f"external_configuration_missing:{name}")
    if health_error:
        failures.append(f"health_probe_error:{health_error}")
    if readiness_error:
        failures.append(f"readiness_probe_error:{readiness_error}")
    target_url_hash = hashlib.sha256(f"{health_url}\n{readiness_url}".encode("utf-8")).hexdigest()
    receipt = {
        "schema": "dreamco.live_production_runtime_smoke.v1",
        "environment": "production",
        "probe_id": str(uuid.uuid4()),
        "tested_at": tested_at or datetime.now(timezone.utc).isoformat(),
        "commit_sha": commit if valid_commit else None,
        "run_id": workflow_run_id if valid_run else None,
        "run_attempt": workflow_attempt if valid_run else None,
        "target_host": target_host,
        "target_url_sha256": target_url_hash,
        "health_status": health_status,
        "readiness_status": readiness_status,
        "application_ready": application_ready,
        "checks": checks,
        "external_configuration": external_configuration,
        "health_payload_sha256": hashlib.sha256(health_raw).hexdigest() if health_raw else None,
        "readiness_payload_sha256": hashlib.sha256(readiness_raw).hexdigest() if readiness_raw else None,
        "evidence_reference": EVIDENCE_REFERENCE,
        "read_only": True,
        "writes_performed": False,
        "deployment_performed": False,
        "passed": not failures,
        "failures": sorted(set(failures)),
        "truth_boundary": (
            "Read-only HTTP GET probes to an already-deployed production runtime. "
            "No data writes, deployments, credential changes, or provider API mutations are performed. "
            "The receipt is bound to the GitHub workflow run and commit."
        ),
    }
    return receipt


def main() -> int:
    base = os.environ.get("DREAMCO_LIVE_PRODUCTION_URL", "")
    commit_sha = os.environ.get("GITHUB_SHA", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    token = os.environ.get("DREAMCO_LIVE_SMOKE_TOKEN", "")
    health_url = readiness_url = ""
    target_host = ""
    health_status = readiness_status = None
    health, readiness = {}, {}
    health_raw = readiness_raw = b""
    health_error = readiness_error = None

    try:
        base_url, target_host = validate_https_url(base)
        health_url, health_host = validate_https_url(
            os.environ.get("DREAMCO_LIVE_PRODUCTION_HEALTH_URL", f"{base_url}/api/health")
        )
        readiness_url, readiness_host = validate_https_url(
            os.environ.get("DREAMCO_LIVE_PRODUCTION_READY_URL", f"{base_url}/api/ready")
        )
        if health_host != target_host or readiness_host != target_host:
            raise ValueError("health and readiness endpoints must use the configured production host")
        health_status, health, health_raw, health_error = request_json(health_url, token)
        readiness_status, readiness, readiness_raw, readiness_error = request_json(readiness_url, token)
    except ValueError as exc:
        health_error = str(exc)

    receipt = build_receipt(
        health_status=health_status, health=health, health_raw=health_raw, health_error=health_error,
        readiness_status=readiness_status, readiness=readiness, readiness_raw=readiness_raw,
        readiness_error=readiness_error, health_url=health_url, readiness_url=readiness_url,
        target_host=target_host, commit_sha=commit_sha, run_id=run_id, run_attempt=run_attempt,
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "passed": receipt["passed"],
        "environment": receipt["environment"],
        "health_status": receipt["health_status"],
        "readiness_status": receipt["readiness_status"],
        "application_ready": receipt["application_ready"],
        "external_configuration": receipt["external_configuration"],
        "read_only": receipt["read_only"],
        "deployment_performed": receipt["deployment_performed"],
        "failures": receipt["failures"],
        "evidence_reference": receipt["evidence_reference"],
    }, indent=2))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
