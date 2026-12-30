#!/usr/bin/env python3
"""Run every landed update builder from this chat in one sandbox pipeline."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "config" / "generated" / "build-updates-now.json"
OUT_MD = ROOT / "reports" / "BUILD_UPDATES_NOW.md"

STEPS = [
    (
        "scan_bot_fleet",
        [
            sys.executable,
            "tools/scan_bot_fleet.py",
            "--worklist",
            "reports/AUTONOMOUS_WORKLIST.md",
        ],
    ),
    ("compile_md_bots", [sys.executable, "tools/compile_md_bots.py"]),
    (
        "build_dream_systems",
        [sys.executable, "tools/build_dream_systems.py", "--mode", "all"],
    ),
    ("place_original_bots", [sys.executable, "tools/place_original_bots.py"]),
    ("register_grok_team", [sys.executable, "tools/register_grok_team.py"]),
    ("build_grok_bot_twins", [sys.executable, "tools/build_grok_bot_twins.py"]),
    (
        "route_grok_twins",
        [sys.executable, "tools/route_grok_twins.py", "--slug", "buddy-bot"],
    ),
    ("prove_buddy_learning", [sys.executable, "tools/prove_buddy_learning.py"]),
]


def run_step(name: str, cmd: list[str]) -> dict:
    script = ROOT / Path(cmd[1])
    if not script.exists():
        return {
            "name": name,
            "ok": False,
            "exit_code": 127,
            "detail": f"missing {script.relative_to(ROOT)}",
        }
    try:
        result = subprocess.run(
            cmd, cwd=ROOT, capture_output=True, text=True, timeout=180, check=False
        )
    except subprocess.TimeoutExpired:
        return {
            "name": name,
            "ok": False,
            "exit_code": 124,
            "detail": "builder timed out",
        }
    return {
        "name": name,
        "ok": result.returncode == 0,
        "exit_code": result.returncode,
        "stdout_tail": (result.stdout or "")[-1500:],
        "stderr_tail": (result.stderr or "")[-1500:],
    }


def run_pipeline() -> list[dict]:
    results = []
    for name, cmd in STEPS:
        if name == "route_grok_twins":
            # A prior receipt is unusable for the current catalog, including on timeout.
            (ROOT / "config" / "generated" / "grok-twin-route.json").unlink(
                missing_ok=True
            )
            if not any(
                item["name"] == "build_grok_bot_twins" and item["ok"]
                for item in results
            ):
                results.append(
                    {
                        "name": name,
                        "ok": False,
                        "exit_code": 1,
                        "detail": "blocked by unsuccessful current Grok twin catalog build",
                    }
                )
                continue
        results.append(run_step(name, cmd))
    return results


def main() -> int:
    started = datetime.now(UTC).isoformat()
    results = run_pipeline()
    payload = {
        "schema": "dreamco.build_updates_now.v1",
        "generated_at": started,
        "passed": sum(item["ok"] for item in results),
        "failed": sum(not item["ok"] for item in results),
        "results": results,
        "truth_boundary": "Builders generate sandbox catalogs, placement ledgers, and local learning evidence fixtures. They do not prove new model training or authorize provider calls, live money, outreach, or production autonomy.",
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Build Updates Now",
        "",
        f"- Passed: **{payload['passed']}/{len(results)}**",
        f"- Failed: **{payload['failed']}**",
        "",
        "| Step | OK | Exit |",
        "| --- | --- | --- |",
    ]
    for item in results:
        lines.append(f"| `{item['name']}` | {item['ok']} | {item['exit_code']} |")
    lines += ["", payload["truth_boundary"]]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": payload["failed"] == 0,
                "passed": payload["passed"],
                "failed": payload["failed"],
            },
            indent=2,
        )
    )
    return 0 if payload["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
