#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "config" / "generated" / "production-runtime-smoke.json"
PORT = int(os.environ.get("DREAMCO_SMOKE_PORT", "5055"))
URL = f"http://127.0.0.1:{PORT}/api/health"
READY_URL = f"http://127.0.0.1:{PORT}/api/ready"
STARTUP_BUDGET_SECONDS = 30
HEALTH_LATENCY_BUDGET_MS = 1000


def request_json(url: str, timeout: float = 2.0) -> tuple[int, dict[str, Any]]:
    """Read JSON from successful and non-successful HTTP responses."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
            return response.status, body if isinstance(body, dict) else {}
    except urllib.error.HTTPError as error:
        try:
            body = json.loads(error.read().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            body = {}
        return error.code, body if isinstance(body, dict) else {}


def evaluate_runtime_evidence(
    health: dict[str, Any] | None,
    readiness: dict[str, Any] | None,
) -> dict[str, Any]:
    """Require registered routes and a successful DB probe; report providers separately."""
    health = health if isinstance(health, dict) else {}
    readiness = readiness if isinstance(readiness, dict) else {}
    checks = readiness.get("checks")
    checks = checks if isinstance(checks, dict) else {}
    route_initialized = (
        health.get("routeRuntimeInitialized") is True
        and checks.get("routeRuntimeInitialized") is True
        and health.get("runtimeMode") == "full"
        and health.get("routeRuntimeFailure") is None
        and checks.get("routeRuntimeFailure") is None
    )
    database_configured = checks.get("databaseConfigured") is True
    database_healthy = checks.get("databaseHealthy") is True
    external_configuration = {
        "stripe": checks.get("stripeConfigured") is True,
        "stripe_webhook": checks.get("stripeWebhookConfigured") is True,
        "openai": checks.get("openaiConfigured") is True,
    }
    return {
        "route_runtime_initialized": route_initialized,
        "database_configured": database_configured,
        "database_healthy": database_healthy,
        "application_ready": readiness.get("ready") is True,
        "external_configuration": external_configuration,
        "passed": bool(route_initialized and database_configured and database_healthy),
    }


def main() -> int:
    env = dict(os.environ)
    env.update({
        "NODE_ENV": "production",
        "PORT": str(PORT),
        "HOST": "127.0.0.1",
        "DREAMCO_DISABLE_AUTO_SYNC": "1",
    })
    started = time.perf_counter()
    proc = subprocess.Popen(
        ["npm", "start"], cwd=ROOT, env=env, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, start_new_session=True,
    )
    health = None
    readiness = None
    error = None
    latency_ms = None
    health_status = None
    readiness_status = None
    startup_seconds = 0.0
    try:
        deadline = time.time() + STARTUP_BUDGET_SECONDS
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                request_started = time.perf_counter()
                health_status, body = request_json(URL)
                latency_ms = round((time.perf_counter() - request_started) * 1000, 2)
                if health_status == 200 and body.get("ok") is True:
                    health = body
                    break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                time.sleep(0.4)
            time.sleep(0.2)
        startup_seconds = round(time.perf_counter() - started, 3)
        if health is None:
            stdout, stderr = proc.communicate(timeout=2) if proc.poll() is not None else ("", "")
            error = f"health endpoint did not become ready; stdout={stdout[-1500:]}; stderr={stderr[-1500:]}"
        else:
            try:
                readiness_status, readiness = request_json(READY_URL)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                error = f"readiness endpoint could not be probed: {exc}"
    finally:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except Exception:
                    pass
    try:
        stdout, stderr = proc.communicate(timeout=2)
    except Exception as exc:
        stdout, stderr = "", f"Unable to collect server startup logs: {exc}"
    startup_log_tail = ((stdout or "") + "\\n" + (stderr or ""))[-6000:]

    runtime = evaluate_runtime_evidence(health, readiness)
    passed = bool(
        health and health_status == 200
        and startup_seconds <= STARTUP_BUDGET_SECONDS
        and latency_ms is not None and latency_ms <= HEALTH_LATENCY_BUDGET_MS
        and runtime["passed"]
    )
    failures = []
    if not health:
        failures.append("health_endpoint_unavailable")
    if health and not runtime["route_runtime_initialized"]:
        failures.append("application_routes_not_registered")
    if not runtime["database_configured"]:
        failures.append("database_not_configured")
    if not runtime["database_healthy"]:
        failures.append("database_health_probe_failed")
    if latency_ms is None or latency_ms > HEALTH_LATENCY_BUDGET_MS:
        failures.append("health_latency_budget_exceeded")
    if error:
        failures.append(error)

    payload = {
        "schema": "dreamco.production_runtime_smoke.v2",
        "url": URL,
        "readiness_url": READY_URL,
        "health_status": health_status,
        "readiness_status": readiness_status,
        "startup_seconds": startup_seconds,
        "startup_budget_seconds": STARTUP_BUDGET_SECONDS,
        "health_latency_ms": latency_ms,
        "health_latency_budget_ms": HEALTH_LATENCY_BUDGET_MS,
        "health": health,
        "readiness": readiness,
        "startup_log_tail": startup_log_tail,
        **runtime,
        "passed": passed,
        "failures": failures,
        "error": error,
        "truth_boundary": "This verifies route registration and a live database probe in the configured test environment. Stripe, webhook, OpenAI, other external providers, and the live deployment are reported separately and are not claimed connected by this smoke test.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
