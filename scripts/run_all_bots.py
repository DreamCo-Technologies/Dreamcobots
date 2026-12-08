"""Run approved, local, plan-only compiled bots from nested JSON manifests."""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_PREFIX = "runtime.compiled_bots."


def _safe_module(entry_point: str) -> str:
    path = Path(entry_point)
    if path.is_absolute() or ".." in path.parts or path.suffix != ".py":
        raise ValueError(f"Unsafe bot entry_point: {entry_point}")
    parts = path.with_suffix("").parts
    if len(parts) < 3 or parts[:2] != ("runtime", "compiled_bots"):
        raise ValueError(f"Only reviewed runtime.compiled_bots modules may execute: {entry_point}")
    return ".".join(parts)


def discover(root: Path) -> list[dict[str, Any]]:
    rows = []
    for manifest in sorted((root / "divisions").rglob("bots.json")):
        raw = json.loads(manifest.read_text(encoding="utf-8"))
        bots = raw.get("bots", []) if isinstance(raw, dict) else raw
        if not isinstance(bots, list):
            raise ValueError(f"Invalid manifest shape: {manifest}")
        for row in bots:
            if not isinstance(row, dict):
                raise ValueError(f"Invalid bot row in {manifest}")
            row = dict(row)
            row["_manifest"] = manifest.relative_to(root).as_posix()
            rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", type=Path, default=Path("logs/offline_bot_run.json"))
    args = parser.parse_args()
    root = args.root.resolve()
    os.environ.setdefault("OFFLINE_MODE", "1")
    bots = discover(root)
    results = []
    errors = []
    seen = set()
    for bot in bots:
        bot_id = bot.get("id")
        if not isinstance(bot_id, str) or not bot_id or bot_id in seen:
            errors.append(f"missing or duplicate bot id: {bot_id!r}")
            continue
        seen.add(bot_id)
        status = str(bot.get("status", "")).lower()
        entry = str(bot.get("entry_point", ""))
        path = (root / entry).resolve()
        if not path.is_file() or (path != root and root not in path.parents):
            errors.append(f"{bot_id}: entry point missing or outside repository: {entry}")
            continue
        if status not in {"active", "ready", "online", "enabled"}:
            results.append({"bot_id": bot_id, "status": "skipped", "reason": f"manifest status is {status or 'unset'}"})
            continue
        if args.dry_run:
            results.append({"bot_id": bot_id, "status": "would_run", "entry_point": entry})
            continue
        try:
            module_name = _safe_module(entry)
            module = importlib.import_module(module_name)
            factory = getattr(module, "create", None)
            if not callable(factory):
                raise ValueError("compiled bot module must expose create()")
            instance = factory()
            if getattr(instance, "autonomy_ceiling", None) != "plan_only":
                raise ValueError("bot autonomy_ceiling must be plan_only")
            result = instance.run({"execution_mode": "offline", "external_actions": False})
            if result.get("status") != "success" or result.get("data", {}).get("live_actions") != []:
                raise ValueError("bot did not return a safe plan-only result")
            results.append({"bot_id": bot_id, "status": "completed", "result": result})
        except Exception as exc:
            errors.append(f"{bot_id}: {type(exc).__name__}: {exc}")
            results.append({"bot_id": bot_id, "status": "failed", "error": f"{type(exc).__name__}: {exc}"})
    payload = {
        "schema": "dreamco.offline_bot_cycle.v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": "dry_run" if args.dry_run else "offline",
        "discovered": len(bots),
        "completed": sum(row["status"] == "completed" for row in results),
        "would_run": sum(row["status"] == "would_run" for row in results),
        "skipped": sum(row["status"] == "skipped" for row in results),
        "failed": sum(row["status"] == "failed" for row in results),
        "errors": errors,
        "results": results,
        "status": "PASS" if not errors else "FAIL",
    }
    report = args.report if args.report.is_absolute() else root / args.report
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
