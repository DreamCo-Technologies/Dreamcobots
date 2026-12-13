#!/usr/bin/env python3
from __future__ import annotations
import json
import os
import re
import signal
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "config" / "generated" / "production-runtime-smoke.json"
LOG = ROOT / "artifacts" / "production-runtime-server.log"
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


def evaluate_runtime_evidence(health: dict[str, Any] | None, readiness: dict[str, Any] | None) -> dict[str, Any]:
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
        "smoke_scope": "isolated_ci_production_mode",
        "core_smoke_passed": bool(route_initialized and database_configured and database_healthy),
        "passed": bool(route_initialized and database_configured and database_healthy),
    }


def _redact_diagnostic(value: str, secrets: tuple[str, ...] = ()) -> str:
    result = value.strip()
    for secret in secrets:
        if secret:
            result = result.replace(secret, "[REDACTED]")
    result = re.sub(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", result)
    result = re.sub(r"(?i)(postgres(?:ql)?://)[^@\s]+@", r"\1[REDACTED]@", result)
    result = re.sub(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*[^\s,;]+", r"\1=[REDACTED]", result)
    return result[:1200]


def extract_route_runtime_diagnostics(log_text: str, secrets: tuple[str, ...] = ()) -> list[str]:
    """Return only route-registration diagnostics, never arbitrary server logs."""
    return [
        _redact_diagnostic(line, secrets)
        for line in log_text.splitlines()
        if "DreamCo full route runtime unavailable" in line
    ][-5:]


def _sensitive_environment_values() -> tuple[str, ...]:
    markers = ("SECRET", "TOKEN", "PASSWORD", "API_KEY", "DATABASE_URL")
    return tuple(value for key, value in os.environ.items()
                 if value and len(value) >= 6 and any(marker in key.upper() for marker in markers))


def main() -> int:
    env = dict(os.environ)
    env.update({"NODE_ENV": "production", "PORT": str(PORT), "HOST": "127.0.0.1",
                "DREAMCO_DISABLE_AUTO_SYNC": "1", "DREAMCO_RUNTIME_SMOKE": "1",
                "DREAMCO_RUNTIME_SMOKE_KEY": "dreamco-runtime-smoke-" + "x" * 40})
    LOG.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    health = readiness = None
    error = None
    latency_ms = health_status = readiness_status = server_exit_code = None
    startup_seconds = 0.0

    with LOG.open("w", encoding="utf-8") as server_log:
        proc = subprocess.Popen(["npm", "start"], cwd=ROOT, env=env,
                                stdout=server_log, stderr=subprocess.STDOUT,
                                text=True, start_new_session=True)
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
                error = f"health endpoint did not become ready; server_exit_code={proc.poll()}"
            else:
                try:
                    readiness_status, readiness = request_json(READY_URL)
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                    error = f"readiness endpoint could not be probed: {type(exc).__name__}"
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    proc.wait(timeout=5)
                except Exception:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except Exception:
                        proc.kill()
                    proc.wait(timeout=5)
            server_exit_code = proc.returncode
            server_log.flush()

    log_text = LOG.read_text(encoding="utf-8", errors="replace") if LOG.exists() else ""
    route_diagnostics = extract_route_runtime_diagnostics(log_text, _sensitive_environment_values())
    LOG.unlink(missing_ok=True)
    runtime = evaluate_runtime_evidence(health, readiness)
    passed = bool(health and health_status == 200 and startup_seconds <= STARTUP_BUDGET_SECONDS
                  and latency_ms is not None and latency_ms <= HEALTH_LATENCY_BUDGET_MS
                  and runtime["passed"])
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
        "schema": "dreamco.production_runtime_smoke.v4",
        "smoke_scope": "isolated_ci_production_mode",
        "url": URL,
        "readiness_url": READY_URL,
        "health_status": health_status,
        "readiness_status": readiness_status,
        "server_exit_code": server_exit_code,
        "startup_seconds": startup_seconds,
        "startup_budget_seconds": STARTUP_BUDGET_SECONDS,
        "health_latency_ms": latency_ms,
        "health_latency_budget_ms": HEALTH_LATENCY_BUDGET_MS,
        "health": health,
        "readiness": readiness,
        **runtime,
        "route_runtime_diagnostics": route_diagnostics,
        "core_smoke_passed": passed,
        "passed": passed,
        "failures": failures,
        "error": error,
        "truth_boundary": "This is an isolated CI production-mode smoke. It verifies route registration and a live database probe in the configured test environment. It is not a live production probe and does not prove external provider configuration or deployment readiness.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
