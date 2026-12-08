#!/usr/bin/env python3
"""Run one offline, policy-gated cycle for the canonical DreamCo bot manifest.

This is a scheduler entry point, not a daemon. It reads the generated fleet
manifest, runs deterministic smoke work only for policy-allowed bots, writes a
complete JSON report, optionally alerts Discord, and exits.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_cycle(executor: Any | None = None) -> dict[str, Any]:
    """Execute one deterministic cycle and return a JSON-serializable report."""
    from buddy.fleet_runtime import FleetExecutor
    from buddy.fleet_runtime.contract import load_fixtures
    from buddy.fleet_runtime.smoke import fixture_smoke, generic_smoke

    started_at = utc_now()
    # An empty environment prevents accidental use of live provider credentials.
    executor = executor or FleetExecutor(env={})
    fixtures = load_fixtures().get("fixtures", {})
    rows: list[dict[str, Any]] = []

    for slug in sorted(executor.bots):
        manifest = executor.manifest(slug)
        policy = manifest.get("run_policy", "spec_only")
        if manifest.get("enabled") is False:
            policy = "disabled"
        if policy != "allowed":
            rows.append({
                "bot": slug,
                "status": "skipped",
                "reason": str(policy),
                "live_external_action_taken": False,
            })
            continue

        try:
            generic = generic_smoke(executor, slug)
            fixture = fixtures.get(slug)
            fixture_result = fixture_smoke(executor, slug, fixture) if fixture else None
            passed = bool(generic.get("passed")) and (
                fixture_result is None or bool(fixture_result.get("passed"))
            )
            rows.append({
                "bot": slug,
                "status": "passed" if passed else "failed",
                "generic_smoke": {
                    "passed": bool(generic.get("passed")),
                    "failures": generic.get("failures", []),
                },
                "fixture_smoke": None if fixture_result is None else {
                    "passed": bool(fixture_result.get("passed")),
                    "failures": fixture_result.get("failures", []),
                },
                "live_external_action_taken": False,
            })
        except Exception as exc:  # keep the cycle moving; record every bot outcome
            rows.append({
                "bot": slug,
                "status": "failed",
                "error": {"type": type(exc).__name__, "message": str(exc)[:1000]},
                "live_external_action_taken": False,
            })

    counts = {
        "manifest_bots": len(rows),
        "executed": sum(row["status"] in {"passed", "failed"} for row in rows),
        "passed": sum(row["status"] == "passed" for row in rows),
        "failed": sum(row["status"] == "failed" for row in rows),
        "skipped_by_policy": sum(row["status"] == "skipped" for row in rows),
    }
    return {
        "schema": "dreamco.scheduled_fleet_cycle.v1",
        "status": "completed",
        "started_at": started_at,
        "completed_at": utc_now(),
        "execution_mode": "offline_deterministic",
        "source_manifest": "config/bots/bot-manifests.generated.json",
        "counts": counts,
        "bots": rows,
        "live_external_actions_taken": False,
        "exit_code": 1 if counts["failed"] else 0,
    }


def write_report(report: dict[str, Any], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(report, indent=2, sort_keys=True) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=destination.name + ".", dir=destination.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def send_discord_alert(webhook_url: str, report: dict[str, Any], timeout: float = 8.0) -> dict[str, Any]:
    """Send a bounded Discord embed; reject non-Discord destinations."""
    parsed = urlparse(webhook_url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in {"discord.com", "discordapp.com"}
        or not parsed.path.startswith("/api/webhooks/")
    ):
        return {"attempted": False, "delivered": False, "reason": "invalid_discord_webhook_url"}

    counts = report["counts"]
    failed = [row["bot"] for row in report["bots"] if row["status"] == "failed"]
    description = (
        f"Cycle: {report['status']}\\n"
        f"Executed: {counts['executed']} | Passed: {counts['passed']} | "
        f"Failed: {counts['failed']} | Policy-skipped: {counts['skipped_by_policy']}\\n"
        f"Mode: {report['execution_mode']} (no live external actions)"
    )
    if failed:
        description += "\\nFailed bots: " + ", ".join(failed[:20])
    payload = {
        "embeds": [{
            "title": "DreamCo scheduled fleet cycle",
            "description": description[:4000],
            "color": 15158332 if counts["failed"] else 3066993,
            "timestamp": report["completed_at"],
            "footer": {"text": "DreamCo Fleet Runtime • offline deterministic evidence"},
        }]
    }
    request = urlrequest.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "DreamCoFleetRunner/1.0"},
        method="POST",
    )
    try:
        with urlrequest.urlopen(request, timeout=timeout) as response:
            return {"attempted": True, "delivered": 200 <= response.status < 300, "http_status": response.status}
    except HTTPError as exc:
        return {"attempted": True, "delivered": False, "http_status": exc.code,
                "response": exc.read(400).decode("utf-8", errors="replace")}
    except (URLError, TimeoutError, OSError) as exc:
        return {"attempted": True, "delivered": False, "error": type(exc).__name__}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="artifacts/scheduled-fleet-cycle.json")
    args = parser.parse_args(argv)

    report = run_cycle()
    webhook = os.getenv("BOT_ALERT_WEBHOOK_URL", "").strip()
    if webhook and (report["counts"]["failed"] or os.getenv("BOT_ALERT_EVERY_CYCLE") == "1"):
        report["discord_alert"] = send_discord_alert(webhook, report)
    write_report(report, Path(args.out))
    print(json.dumps({
        "schema": report["schema"],
        "status": report["status"],
        "completed_at": report["completed_at"],
        "counts": report["counts"],
        "report": args.out,
        "exit_code": report["exit_code"],
        "discord_alert": report.get("discord_alert", {"attempted": False}),
    }, sort_keys=True))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
