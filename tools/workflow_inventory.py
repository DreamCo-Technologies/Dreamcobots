#!/usr/bin/env python3
"""Inventory GitHub Actions workflow triggers, scope, permissions and execution controls."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = Path(".github/workflows")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class WorkflowInventoryError(ValueError):
    """Workflow inventory cannot be produced safely."""


def _events(on_value: Any) -> tuple[list[str], dict[str, Any]]:
    if isinstance(on_value, str):
        return [on_value], {}
    if isinstance(on_value, list):
        return [str(item) for item in on_value], {}
    if isinstance(on_value, dict):
        return sorted(str(key) for key in on_value), on_value
    return [], {}


def _find_uses(value: Any, found: list[str]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "uses" and isinstance(item, str):
                found.append(item)
            else:
                _find_uses(item, found)
    elif isinstance(value, list):
        for item in value:
            _find_uses(item, found)


def _action_is_pinned(reference: str) -> bool:
    if reference.startswith("./"):
        return True
    if reference.startswith("docker://"):
        return "@sha256:" in reference
    if "@" not in reference:
        return False
    ref = reference.rsplit("@", 1)[1]
    return bool(SHA_RE.fullmatch(ref))


def inspect_workflow(path: Path, root: Path = ROOT) -> dict[str, Any]:
    relative = path.relative_to(root).as_posix()
    try:
        raw = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise WorkflowInventoryError(f"workflow_parse_failed:{relative}") from exc
    if not isinstance(raw, dict):
        raise WorkflowInventoryError(f"workflow_root_must_be_mapping:{relative}")

    events, event_config = _events(raw.get("on"))
    path_filters: dict[str, dict[str, list[str]]] = {}
    broad_pull_request = False
    for event in events:
        config = event_config.get(event) if isinstance(event_config, dict) else None
        if isinstance(config, dict):
            paths = config.get("paths", [])
            ignored = config.get("paths-ignore", [])
            if isinstance(paths, str):
                paths = [paths]
            if isinstance(ignored, str):
                ignored = [ignored]
            if paths or ignored:
                path_filters[event] = {
                    "paths": [str(item) for item in paths] if isinstance(paths, list) else [],
                    "paths_ignore": [str(item) for item in ignored] if isinstance(ignored, list) else [],
                }
        if event in {"pull_request", "pull_request_target"} and event not in path_filters:
            broad_pull_request = True

    jobs = raw.get("jobs", {})
    if not isinstance(jobs, dict):
        jobs = {}
    uses: list[str] = []
    _find_uses(jobs, uses)
    mutable_uses = sorted({item for item in uses if not _action_is_pinned(item)})
    jobs_without_timeout = sorted(
        str(name) for name, job in jobs.items()
        if isinstance(job, dict) and "timeout-minutes" not in job
    )
    runner_values = []
    for job in jobs.values():
        if not isinstance(job, dict) or job.get("runs-on") is None:
            continue
        runner = job["runs-on"]
        if isinstance(runner, list):
            runner_values.append(", ".join(str(value) for value in runner))
        elif isinstance(runner, str):
            runner_values.append(runner)
        else:
            runner_values.append(json.dumps(runner, sort_keys=True))
    return {
        "path": relative,
        "name": str(raw.get("name", path.stem)),
        "events": events,
        "path_filters": path_filters,
        "broad_pull_request_trigger": broad_pull_request,
        "job_count": len(jobs),
        "job_names": [str(name) for name in jobs],
        "runs_on": sorted(set(runner_values)),
        "permissions": raw.get("permissions"),
        "has_concurrency_control": "concurrency" in raw or any(
            isinstance(job, dict) and "concurrency" in job for job in jobs.values()
        ),
        "jobs_without_timeout": jobs_without_timeout,
        "action_references": sorted(set(uses)),
        "mutable_action_references": mutable_uses,
    }


def build_inventory(root: Path = ROOT) -> dict[str, Any]:
    directory = root / WORKFLOW_DIR
    if not directory.is_dir():
        raise WorkflowInventoryError("workflow_directory_missing")
    paths = sorted(
        path for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in {".yml", ".yaml"}
    )
    workflows = [inspect_workflow(path, root) for path in paths]
    names = Counter(item["name"] for item in workflows)
    duplicate_names = sorted(name for name, count in names.items() if count > 1)
    return {
        "schema": "dreamco.github_actions_workflow_inventory.v1",
        "workflow_count": len(workflows),
        "broad_pull_request_workflow_count": sum(item["broad_pull_request_trigger"] for item in workflows),
        "workflow_with_path_filters_count": sum(bool(item["path_filters"]) for item in workflows),
        "workflow_without_concurrency_count": sum(not item["has_concurrency_control"] for item in workflows),
        "jobs_without_timeout_count": sum(len(item["jobs_without_timeout"]) for item in workflows),
        "mutable_action_reference_count": sum(len(item["mutable_action_references"]) for item in workflows),
        "duplicate_workflow_names": duplicate_names,
        "workflows": workflows,
        "truth_boundary": "This is a structural inventory only. It does not determine whether workflows are redundant, required by branch protection, safe to disable, or successful on a particular commit.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    try:
        report = build_inventory(args.repo_root.resolve())
        rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(rendered, encoding="utf-8")
        summary = {key: value for key, value in report.items() if key != "workflows"}
        summary["report_path"] = str(args.report) if args.report else None
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    except (WorkflowInventoryError, OSError) as exc:
        print(json.dumps({"gate_passed": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
