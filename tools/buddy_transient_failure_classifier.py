#!/usr/bin/env python3
"""Classify failed GitHub Actions logs and request at most one transient rerun.

The classifier never prints or persists raw logs. It only emits matched signal
names and a bounded action result. Non-transient failures are left for root-cause
triage and the existing governed repair/PR workflow.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

SAFE_RERUN_WORKFLOWS = {
    "Repository Test Matrix",
    "Code Trust Gate",
    "CodeQL Security Scan",
    "Dependency Review",
    "DreamCo PR Quality Gate",
    "DreamCo PR Review Guardian",
    "DreamCo PR Review Manifest",
    "DreamCo Global Reconciliation",
    "DreamCo Production Closure Audit",
    "DreamCo Production Readiness Master List",
    "Five-Minute Repository Health Audit",
    "Buddy Markdown Implementation Gap Audit",
    "Buddy Daily Capability Audit",
    "Buddy DreamCo Repository Learning",
    "Markdown Capability Compiler",
    "Actions Health",
    "Buddy Hourly Fleet Reconciliation",
    "Daily branch health inventory",
}
SAFE_RERUN_EVENTS = {"pull_request", "push", "schedule", "workflow_dispatch"}


def is_safe_rerun_target(workflow_name: str, event: str) -> bool:
    return workflow_name in SAFE_RERUN_WORKFLOWS and event in SAFE_RERUN_EVENTS


TRANSIENT_SIGNALS = {
    "connection_reset": re.compile(r"connection reset by peer|ECONNRESET", re.I),
    "network_timeout": re.compile(r"ETIMEDOUT|connection timed out|TLS handshake timeout", re.I),
    "gateway_502": re.compile(r"502 Bad Gateway|Bad Gateway", re.I),
    "gateway_503": re.compile(r"503 Service Unavailable|Service Unavailable", re.I),
    "gateway_504": re.compile(r"504 Gateway Timeout|Gateway Timeout", re.I),
    "runner_communication": re.compile(r"hosted runner lost communication|runner lost communication", re.I),
    "dns_temporary": re.compile(r"temporary failure in name resolution|could not resolve host", re.I),
    "network_unreachable": re.compile(r"network is unreachable|no route to host", re.I),
}


def classify_log(log_text: str) -> dict:
    matches = sorted(name for name, pattern in TRANSIENT_SIGNALS.items() if pattern.search(log_text))
    return {
        "classification": "TRANSIENT_INFRASTRUCTURE" if matches else "NON_TRANSIENT_OR_UNKNOWN",
        "matched_signals": matches,
        "raw_log_included": False,
    }


def write_report(payload: dict, output: str | None) -> None:
    rendered = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if output:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered, encoding="utf-8")
    print(json.dumps({key: payload[key] for key in ("run_id", "run_attempt", "classification", "action")}, sort_keys=True))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write("# Buddy bounded Actions retry\n\n")
            stream.write(f"- Run: **{payload['run_id']}** (attempt {payload['run_attempt']})\n")
            stream.write(f"- Classification: **{payload['classification']}**\n")
            stream.write(f"- Action: **{payload['action']}**\n")
            stream.write(f"- Signals: `{', '.join(payload['matched_signals']) or 'none'}`\n")
            stream.write("\nRaw logs are not included in this report.\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--run-id", required=True, type=int)
    parser.add_argument("--run-attempt", required=True, type=int)
    parser.add_argument("--workflow-name", required=True)
    parser.add_argument("--event", required=True)
    parser.add_argument("--output", default="reports/actions-transient-retry.json")
    args = parser.parse_args()
    payload = {
        "schema": "dreamco.actions_transient_retry.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": args.repo,
        "run_id": args.run_id,
        "run_attempt": args.run_attempt,
        "workflow_name": args.workflow_name,
        "event": args.event,
        "classification": "NOT_EVALUATED",
        "matched_signals": [],
        "action": "NO_ACTION",
        "raw_log_included": False,
    }
    if args.run_attempt != 1:
        payload["action"] = "SKIPPED_RETRY_LIMIT_REACHED"
        write_report(payload, args.output)
        return 0
    if not is_safe_rerun_target(args.workflow_name, args.event):
        payload["action"] = "SKIPPED_WORKFLOW_OR_EVENT_NOT_ALLOWLISTED"
        write_report(payload, args.output)
        return 0

    view = subprocess.run(
        ["gh", "run", "view", str(args.run_id), "--log-failed", "--repo", args.repo],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if view.returncode != 0:
        payload["classification"] = "LOG_RETRIEVAL_FAILED"
        payload["action"] = "NO_RETRY_ESCALATE_LOG_ACCESS"
        write_report(payload, args.output)
        return 0

    classification = classify_log(view.stdout + "\n" + view.stderr)
    payload.update(classification)
    if classification["classification"] != "TRANSIENT_INFRASTRUCTURE":
        payload["action"] = "NO_RETRY_ROOT_CAUSE_TRIAGE_REQUIRED"
        write_report(payload, args.output)
        return 0

    rerun = subprocess.run(
        ["gh", "run", "rerun", str(args.run_id), "--failed", "--repo", args.repo],
        capture_output=True, text=True, timeout=120, check=False,
    )
    payload["action"] = "RERUN_FAILED_JOBS_REQUESTED" if rerun.returncode == 0 else "RERUN_REQUEST_FAILED"
    if rerun.returncode != 0:
        payload["rerun_error_class"] = "GITHUB_ACTIONS_API_ERROR"
    write_report(payload, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
