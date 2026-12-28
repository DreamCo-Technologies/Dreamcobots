"""Run one bounded, offline fleet cycle from the canonical Buddy bot manifest.

This is a scheduler entry point, not a daemon: it runs eligible bots once,
writes machine-readable evidence, optionally alerts Discord on failures, and exits.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from buddy.fleet_runtime import FleetExecutor  # noqa: E402
from buddy.fleet_runtime.contract import load_fixtures  # noqa: E402
from buddy.fleet_runtime.smoke import fixture_smoke, generic_smoke  # noqa: E402


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _run_bot(executor: FleetExecutor, slug: str, fixture: dict[str, Any] | None,
             max_retries: int, retry_delay: float) -> dict[str, Any]:
    last: dict[str, Any] = {}
    attempts = 0
    for attempt in range(max_retries + 1):
        attempts = attempt + 1
        try:
            generic = generic_smoke(executor, slug)
            fixture_result = fixture_smoke(executor, slug, fixture) if fixture else None
            passed = bool(generic.get("passed")) and (
                fixture_result is None or bool(fixture_result.get("passed"))
            )
            last = {
                "bot": slug,
                "status": "passed" if passed else "failed",
                "attempts": attempts,
                "generic_smoke": {
                    "passed": bool(generic.get("passed")),
                    "failures": generic.get("failures", []),
                },
                "fixture_smoke": None if fixture_result is None else {
                    "passed": bool(fixture_result.get("passed")),
                    "failures": fixture_result.get("failures", []),
                },
            }
            if passed or attempt == max_retries:
                return last
        except Exception as exc:  # bounded retry; failure is retained as evidence
            last = {
                "bot": slug,
                "status": "error",
                "attempts": attempts,
                "error": {"type": type(exc).__name__, "message": str(exc)[:500]},
            }
            if attempt == max_retries:
                return last
        delay = min(retry_delay * (2 ** attempt), 5.0)
        if delay > 0:
            time.sleep(delay + random.uniform(0, delay * 0.1))
    return last


def build_discord_payload(report: dict[str, Any]) -> dict[str, Any]:
    failures = report.get("failed_bots", [])
    description = (
        f"Scheduled fleet cycle **{report.get('cycle_id', 'unknown')}** completed "
        f"with {len(failures)} failing bot(s)."
    )[:4096]
    fields = [
        {"name": "Eligible", "value": str(report.get("eligible_count", 0)), "inline": True},
        {"name": "Passed", "value": str(report.get("passed_count", 0)), "inline": True},
        {"name": "Failed", "value": str(len(failures)), "inline": True},
        {"name": "Skipped by policy", "value": str(report.get("policy_skipped_count", 0)), "inline": True},
    ]
    if failures:
        names = ", ".join(str(item.get("bot", "unknown")) for item in failures[:12])
        fields.append({"name": "Failing bots", "value": names[:1024] or "See run artifact", "inline": False})
    return {
        "username": "DreamCo Fleet Monitor",
        "allowed_mentions": {"parse": []},
        "embeds": [{
            "title": "DreamCo scheduled bot cycle",
            "description": description,
            "color": 15158332 if failures else 3066993,
            "fields": fields[:25],
            "timestamp": report.get("completed_at", utc_now()),
        }],
    }


def send_discord_alert(report: dict[str, Any], webhook_url: str | None = None,
                       timeout: float = 8.0) -> dict[str, Any]:
    target = (webhook_url or os.getenv("BOT_ALERT_WEBHOOK_URL", "")).strip()
    if not target:
        return {"configured": False, "sent": False, "reason": "BOT_ALERT_WEBHOOK_URL is not configured"}
    parsed = urlparse(target)
    if parsed.scheme != "https" or parsed.hostname not in {"discord.com", "discordapp.com"} or not parsed.path.startswith("/api/webhooks/"):
        return {"configured": True, "sent": False, "reason": "Webhook must be an HTTPS Discord webhook URL"}
    body = json.dumps(build_discord_payload(report), separators=(",", ":")).encode("utf-8")
    request = Request(target, data=body, headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "DreamCo-Fleet-Monitor/1.0",
    }, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            return {"configured": True, "sent": 200 <= response.status < 300, "http_status": response.status}
    except HTTPError as exc:
        # Never print or persist the webhook URL/token.
        try:
            response_body = exc.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            response_body = ""
        return {"configured": True, "sent": False, "http_status": exc.code, "response": response_body}
    except (URLError, TimeoutError, OSError) as exc:
        return {"configured": True, "sent": False, "error": type(exc).__name__, "message": str(exc)[:300]}


def run_cycle(max_retries: int = 1, retry_delay: float = 0.25) -> tuple[dict[str, Any], int]:
    started = utc_now()
    executor = FleetExecutor(env={})
    fixtures = load_fixtures().get("fixtures", {})
    eligible: list[str] = []
    skipped: list[dict[str, str]] = []
    for slug in sorted(executor.bots):
        manifest = executor.manifest(slug)
        if manifest.get("enabled") is False:
            skipped.append({"bot": slug, "reason": "disabled"})
            continue
        # Every enabled catalog entry receives one deterministic offline smoke
        # execution. run_policy governs real-world actions, not sandbox tests;
        # FleetExecutor's default mode never performs live external actions.
        eligible.append(slug)

    results = [_run_bot(executor, slug, fixtures.get(slug), max_retries, retry_delay) for slug in eligible]
    failed = [item for item in results if item.get("status") != "passed"]
    report: dict[str, Any] = {
        "schema": "dreamco.scheduled_fleet_cycle.v1",
        "cycle_id": started,
        "started_at": started,
        "completed_at": utc_now(),
        "execution_mode": "offline_sandbox",
        "catalog_source": "config/bots/bot-manifests.generated.json",
        "catalog_bot_count": len(executor.bots),
        "single_cycle": True,
        "daemon_started": False,
        "live_external_actions_taken": False,
        "eligible_count": len(eligible),
        "passed_count": len(results) - len(failed),
        "failed_count": len(failed),
        "policy_skipped_count": len(skipped),
        "failed_bots": failed,
        "policy_skipped": skipped,
        "results": results,
        "status": "completed" if eligible and not failed else (
            "completed_with_failures" if failed else "blocked_no_eligible_bots"
        ),
    }
    if failed or not eligible:
        report["discord_alert"] = send_discord_alert(report)
    exit_code = 0 if eligible and not failed else 1
    return report, exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="", help="optional path for the complete JSON evidence report")
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--retry-delay", type=float, default=0.25)
    args = parser.parse_args(argv)
    if args.max_retries < 0 or args.max_retries > 5 or args.retry_delay < 0:
        parser.error("--max-retries must be 0..5 and --retry-delay must be non-negative")
    try:
        report, exit_code = run_cycle(args.max_retries, args.retry_delay)
    except Exception as exc:
        report = {
            "schema": "dreamco.scheduled_fleet_cycle.v1",
            "cycle_id": utc_now(),
            "started_at": None,
            "completed_at": utc_now(),
            "execution_mode": "offline_sandbox",
            "single_cycle": True,
            "daemon_started": False,
            "live_external_actions_taken": False,
            "eligible_count": 0,
            "passed_count": 0,
            "failed_count": 1,
            "policy_skipped_count": 0,
            "failed_bots": [],
            "status": "initialization_error",
            "error": {"type": type(exc).__name__, "message": str(exc)[:500]},
        }
        report["discord_alert"] = send_discord_alert(report)
        exit_code = 1
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.out:
        output = Path(args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
