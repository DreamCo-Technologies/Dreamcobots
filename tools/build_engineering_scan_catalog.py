#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = Path("config/engineering-scan-catalog.json")
RUN_CONFIG_PATH = Path("config/run-everything-now.json")
RUNNER_PATH = Path("tools/run_everything_now.py")
OUTPUT_PATH = Path("config/generated/engineering-scan-catalog-latest.json")
PUBLIC_CATALOG_PATH = Path("website/data/engineering-scan-catalog.json")
REPORT_PATH = Path("reports/ENGINEERING_SCAN_CATALOG.md")
ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,79}$")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_run_steps(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(
                isinstance(target, ast.Name) and target.id == "MAX_STEPS"
                for target in targets
            ):
                value = node.value
                if not isinstance(value, (ast.List, ast.Tuple)):
                    raise ValueError("MAX_STEPS must be a literal list or tuple")
                names: set[str] = set()
                for item in value.elts:
                    if not isinstance(item, (ast.Tuple, ast.List)) or not item.elts:
                        raise ValueError(
                            "MAX_STEPS entries must be (name, command) tuples"
                        )
                    name = item.elts[0]
                    if not isinstance(name, ast.Constant) or not isinstance(
                        name.value, str
                    ):
                        raise TypeError("MAX_STEPS step names must be string literals")
                    names.add(name.value)
                return names
    raise ValueError("MAX_STEPS declaration was not found")


def safe_source(root: Path, relative: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError(f"unsafe source path: {relative}")
    resolved_root = root.resolve()
    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(resolved_root):
        raise ValueError(f"source escapes repository root: {relative}")
    if (root / candidate).is_symlink():
        raise ValueError(f"symlink sources are not accepted: {relative}")
    if not resolved.is_file():
        raise FileNotFoundError(relative)
    return resolved


def build_snapshot(
    root: Path = ROOT, generated_at: str | None = None
) -> dict[str, Any]:
    catalog_path = root / CATALOG_PATH
    run_config_path = root / RUN_CONFIG_PATH
    runner_path = root / RUNNER_PATH
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    run_config = json.loads(run_config_path.read_text(encoding="utf-8"))
    if catalog.get("schema") != "dreamco.engineering_scan_catalog.v1":
        raise ValueError("unsupported engineering scan catalog schema")
    scans = catalog.get("scans")
    if not isinstance(scans, list) or not scans:
        raise ValueError("catalog scans must be a non-empty array")

    run_steps = extract_run_steps(runner_path)
    daily_steps = set(run_config.get("daily_steps", []))
    repository = os.environ.get("GITHUB_REPOSITORY") or catalog.get("repository")
    commit_sha = os.environ.get("GITHUB_SHA")
    seen: set[str] = set()
    errors: list[str] = []
    entries: list[dict[str, Any]] = []

    for scan in scans:
        scan_id = scan.get("id", "")
        if not isinstance(scan_id, str) or not ID_RE.fullmatch(scan_id):
            errors.append(f"invalid scan id: {scan_id!r}")
        elif scan_id in seen:
            errors.append(f"duplicate scan id: {scan_id}")
        seen.add(scan_id)

        source_evidence = []
        source_paths = scan.get("source_paths", [])
        if not isinstance(source_paths, list) or not source_paths:
            errors.append(f"{scan_id}: source_paths must be a non-empty array")
            source_paths = []
        for source in source_paths:
            try:
                path = safe_source(root, source)
                item = {
                    "path": source,
                    "sha256": sha256_file(path),
                    "url": (
                        f"https://github.com/{repository}/blob/{commit_sha}/{source}"
                        if repository and commit_sha
                        else None
                    ),
                }
                source_evidence.append(item)
            except (OSError, ValueError) as exc:
                errors.append(f"{scan_id}: source {source}: {exc}")

        execution = scan.get("execution") or {}
        kind = execution.get("kind")
        status = "wired"
        wired_to_run_everything = False
        included_in_daily_mode = False
        scheduled = False
        cadence = execution.get("cadence")
        if kind == "run_everything_step":
            target = execution.get("target")
            wired_to_run_everything = isinstance(target, str) and target in run_steps
            if not wired_to_run_everything:
                status = "not_wired"
                errors.append(f"{scan_id}: Run Everything step is missing: {target!r}")
            if execution.get("daily") and target not in daily_steps:
                status = "not_wired"
                errors.append(
                    f"{scan_id}: marked daily but absent from daily_steps: {target!r}"
                )
            included_in_daily_mode = bool(
                execution.get("daily")
                and wired_to_run_everything
                and target in daily_steps
            )
        elif kind == "reusable_workflow":
            target = execution.get("target")
            job_id = execution.get("job_id")
            modes = execution.get("modes", [])
            try:
                safe_source(root, target)
                runner_workflow = safe_source(
                    root, ".github/workflows/run-everything-now.yml"
                )
                runner_text = runner_workflow.read_text(encoding="utf-8")
                uses_target = f"uses: ./{target}" in runner_text
                job_declared = (
                    isinstance(job_id, str)
                    and re.search(rf"(?m)^  {re.escape(job_id)}:", runner_text)
                    is not None
                )
                modes_wired = (
                    isinstance(modes, list)
                    and bool(modes)
                    and all(
                        f"github.event.inputs.mode == '{mode}'" in runner_text
                        for mode in modes
                    )
                )
                wired_to_run_everything = uses_target and job_declared and modes_wired
                if not wired_to_run_everything:
                    status = "not_wired"
                    errors.append(
                        f"{scan_id}: reusable workflow/job is not connected to Run Everything"
                    )
                if execution.get("daily") and "daily" not in modes:
                    status = "not_wired"
                    errors.append(
                        f"{scan_id}: reusable workflow is marked daily but has no daily mode"
                    )
                included_in_daily_mode = bool(
                    wired_to_run_everything and "daily" in modes
                )
            except (OSError, ValueError) as exc:
                status = "invalid"
                errors.append(f"{scan_id}: reusable workflow target: {exc}")
        elif kind == "workflow":
            target = execution.get("target")
            try:
                workflow_path = safe_source(root, target)
                workflow_text = workflow_path.read_text(encoding="utf-8")
                scheduled = "schedule:" in workflow_text and "cron:" in workflow_text
                if not scheduled:
                    status = "invalid"
                    errors.append(
                        f"{scan_id}: workflow has no verified schedule trigger"
                    )
                else:
                    status = "scheduled"
            except (OSError, ValueError) as exc:
                status = "invalid"
                errors.append(f"{scan_id}: workflow target: {exc}")
        elif kind == "external_connector":
            status = "external_dependency"
            if not scan.get("blocker"):
                errors.append(
                    f"{scan_id}: external connector must document its blocker"
                )
        else:
            status = "not_wired"
            errors.append(f"{scan_id}: unsupported execution kind: {kind!r}")

        entries.append(
            {
                "id": scan_id,
                "domain": scan.get("domain"),
                "title": scan.get("title"),
                "purpose": scan.get("purpose"),
                "source_evidence": source_evidence,
                "execution": execution,
                "status": status,
                "wired_to_run_everything": wired_to_run_everything,
                "included_in_daily_mode": included_in_daily_mode,
                "scheduled": scheduled,
                "cadence": cadence,
                "blocker": scan.get("blocker"),
            }
        )

    external_count = sum(item["status"] == "external_dependency" for item in entries)
    wired_count = sum(item["wired_to_run_everything"] for item in entries)
    daily_count = sum(item["included_in_daily_mode"] for item in entries)
    scheduled_count = sum(item["scheduled"] for item in entries)
    result = {
        "schema": "dreamco.engineering_scan_catalog_result.v1",
        "generated_at": generated_at or datetime.now(UTC).isoformat(),
        "repository": repository,
        "commit_sha": commit_sha,
        "workflow_run_id": os.environ.get("GITHUB_RUN_ID"),
        "catalog_version": catalog.get("version"),
        "catalog_sha256": sha256_file(catalog_path),
        "scan_count": len(entries),
        "wired_count": wired_count,
        "daily_count": daily_count,
        "scheduled_count": scheduled_count,
        "external_dependency_count": external_count,
        "invalid_count": len(errors),
        "status": (
            "invalid"
            if errors
            else ("valid_with_external_dependencies" if external_count else "valid")
        ),
        "errors": errors,
        "entries": entries,
        "truth_boundary": "Catalog presence and source hashes prove traceability only; they do not prove that a scan passed, an integration is connected, a model is trained, or a system is production-ready.",
    }
    return result


PUBLIC_COUNT_KEYS = (
    "scan_count",
    "wired_count",
    "daily_count",
    "scheduled_count",
    "external_dependency_count",
    "invalid_count",
)
PUBLIC_ENTRY_KEYS = (
    "id",
    "domain",
    "status",
    "wired_to_run_everything",
    "included_in_daily_mode",
    "scheduled",
)


def public_snapshot(result: dict[str, Any]) -> dict[str, Any]:
    """Publish only status labels and counts, never source paths, commands or excerpts."""
    return {
        "schema": "dreamco.engineering_scan_catalog_public.v1",
        "catalog_sha256": result["catalog_sha256"],
        "status": result["status"],
        "counts": {key: result[key] for key in PUBLIC_COUNT_KEYS},
        "entries": [
            {key: entry[key] for key in PUBLIC_ENTRY_KEYS}
            for entry in result["entries"]
        ],
        "scope": "Public wiring inventory only. No execution or production readiness claim.",
    }


def write_outputs(root: Path, result: dict[str, Any]) -> None:
    output = root / OUTPUT_PATH
    report = root / REPORT_PATH
    output.parent.mkdir(parents=True, exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    lines = [
        "# Engineering Scan Catalog",
        "",
        f"- Generated: {result['generated_at']}",
        f"- Repository: {result.get('repository') or 'unknown'}",
        f"- Commit: {result.get('commit_sha') or 'local/unbound'}",
        f"- Catalog SHA-256: {result['catalog_sha256']}",
        f"- Scans: {result['scan_count']}",
        f"- Wired to Run Everything: {result['wired_count']}",
        f"- Included in daily mode: {result['daily_count']}",
        f"- Existing scheduled workflows: {result['scheduled_count']}",
        f"- External dependencies: {result['external_dependency_count']}",
        f"- Invalid entries: {result['invalid_count']}",
        f"- Status: {result['status']}",
        "",
        "| Scan | Domain | Execution | Run Everything | Daily mode | Scheduled | Status |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for item in result["entries"]:
        execution = item["execution"]
        target = execution.get("target", "")
        lines.append(
            f"| {item['id']} | {item.get('domain') or ''} | {execution.get('kind')}:{target} | "
            f"{'yes' if item['wired_to_run_everything'] else 'no'} | "
            f"{'yes' if item['included_in_daily_mode'] else 'no'} | {'yes' if item['scheduled'] else 'no'} | {item['status']} |"
        )
    if result["errors"]:
        lines.extend(["", "## Catalog validation errors", ""])
        lines.extend(f"- {error}" for error in result["errors"])
    lines.extend(["", "## External dependencies", ""])
    for item in result["entries"]:
        if item["status"] == "external_dependency":
            lines.append(f"- **{item['title']}**: {item.get('blocker')}")
    lines.extend(
        [
            "",
            "## Evidence boundary",
            "",
            result["truth_boundary"],
            "",
        ]
    )
    report.write_text("\n".join(lines), encoding="utf-8")
    public_catalog = root / PUBLIC_CATALOG_PATH
    public_catalog.parent.mkdir(parents=True, exist_ok=True)
    public_catalog.write_text(
        json.dumps(public_snapshot(result), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate and publish the machine-readable DreamCo scan catalog."
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        result = build_snapshot(args.root)
        write_outputs(args.root, result)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(f"engineering scan catalog invalid: {exc}")
        return 1
    print(
        json.dumps(
            {
                "status": result["status"],
                "scan_count": result["scan_count"],
                "wired_count": result["wired_count"],
                "daily_count": result["daily_count"],
                "scheduled_count": result["scheduled_count"],
                "external_dependency_count": result["external_dependency_count"],
                "invalid_count": result["invalid_count"],
                "output": str(OUTPUT_PATH),
            },
            indent=2,
        )
    )
    return 1 if result["invalid_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
