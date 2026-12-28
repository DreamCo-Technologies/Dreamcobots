"""Build a fail-closed, privacy-minimized public telemetry projection.

Only explicit allowlisted fields from canonical registries and aggregate-only
telemetry inputs are exported. Raw SQLite databases, raw JSONL training rows,
prompts, completions, credentials, environment values and arbitrary logs are
never scanned or exported.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "dreamco.public_radar.v1"
MODEL_METRIC_FIELDS = {
    "model_id",
    "benchmark_id",
    "suite",
    "score_percent",
    "pass_rate_percent",
    "latency_ms",
    "memory_mb",
    "evaluated_at",
    "commit_sha",
    "model_revision",
    "holdout_status",
    "evidence_sha256",
}
DATA_FACTORY_FIELDS = {
    "generated_at",
    "sample_count",
    "accepted_count",
    "rejected_count",
    "max_ngram_overlap_percent",
    "deduplication_rejection_rate_percent",
    "division_coverage_percent",
    "provenance_counts",
}
TRAINED_STATES = {
    "TRAINED",
    "TRAINED_UNVALIDATED",
    "TRAINED_NOT_EVALUATED",
    "BENCHMARKED",
    "CERTIFIED",
    "PRODUCTION_VERIFIED",
}
FORBIDDEN_KEYS = {
    "prompt",
    "prompts",
    "completion",
    "completions",
    "response",
    "responses",
    "messages",
    "raw_text",
    "raw_row",
    "training_row",
    "email",
    "phone",
    "customer_id",
    "user_id",
    "api_key",
    "token",
    "secret",
    "password",
    "authorization",
    "webhook_url",
    "private_key",
    "safetensors",
    "gguf",
}
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
PUBLIC_RUN_URL_RE = re.compile(
    r"^https://github\.com/DreamCo-Technologies/Dreamcobots/actions/runs/[1-9][0-9]*$"
)
SENSITIVE_VALUE_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{12,}|AKIA[0-9A-Z]{16})"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}"
    r"|(?<![A-Za-z0-9])(?:/home/|/var/|/etc/|[A-Za-z]:\\)",
    re.IGNORECASE,
)


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def read_json(path: Path, *, required: bool = True) -> Any:
    if not path.exists():
        if required:
            raise FileNotFoundError(f"Required public-radar source missing: {path}")
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def check_no_forbidden_keys(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).lower()
            if normalized in FORBIDDEN_KEYS or any(
                part in normalized
                for part in ("secret", "password", "credential", "private_key")
            ):
                raise ValueError(f"Forbidden sensitive field at {path}.{key}")
            check_no_forbidden_keys(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            check_no_forbidden_keys(child, f"{path}[{index}]")


def check_no_sensitive_values(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            check_no_sensitive_values(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            check_no_sensitive_values(child, f"{path}[{index}]")
    elif isinstance(value, str) and SENSITIVE_VALUE_RE.search(value):
        raise ValueError(f"Sensitive value pattern detected at {path}")


def number_or_none(
    value: Any, *, minimum: float = 0, maximum: float | None = None
) -> float | None:
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError("Metric must be a finite number")
    if value < minimum or (maximum is not None and value > maximum):
        raise ValueError("Metric outside allowed range")
    return float(value)


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 3)
    position = (len(ordered) - 1) * p
    low = math.floor(position)
    high = math.ceil(position)
    value = ordered[low] + (ordered[high] - ordered[low]) * (position - low)
    return round(value, 3)


def compact_models(registry: dict[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for tier, field in (
        ("masterbot", "masterbot_models"),
        ("domain_specialist", "domain_models"),
    ):
        models = registry.get(field)
        if not isinstance(models, list):
            raise TypeError(f"Model registry field {field} must be an array")
        for item in models:
            if not isinstance(item, dict):
                raise TypeError(f"Invalid model record in {field}")
            model_id = item.get("model_id")
            status = item.get("model_status") or item.get("status")
            if (
                not isinstance(model_id, str)
                or not model_id
                or not isinstance(status, str)
            ):
                raise ValueError(
                    f"Model record in {field} is missing ID or explicit status"
                )
            count = item.get(
                "parameter_count_target", registry.get("parameter_count_target")
            )
            if count is not None and (
                isinstance(count, bool) or not isinstance(count, int) or count < 1
            ):
                raise ValueError(f"Invalid parameter count for {model_id}")
            name = (
                item.get("masterbot_name")
                or item.get("domain_name")
                or item.get("name")
                or model_id
            )
            records.append(
                {
                    "model_id": model_id,
                    "display_name": str(name)[:120],
                    "tier": tier,
                    "parameter_count_target": count,
                    "status": status,
                    "trained": status in TRAINED_STATES,
                }
            )
    if len(records) != registry.get("canonical_model_count"):
        raise ValueError("Model registry count does not match canonical_model_count")
    ids = [item["model_id"] for item in records]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate model IDs in canonical model registry")
    return records


def aggregate_model_metrics(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        record = json.loads(line)
        if not isinstance(record, dict):
            raise TypeError(f"Model aggregate line {line_number} must be an object")
        check_no_forbidden_keys(record, f"model_aggregates[{line_number}]")
        extra = set(record) - MODEL_METRIC_FIELDS
        missing = {
            "model_id",
            "benchmark_id",
            "suite",
            "commit_sha",
            "holdout_status",
        } - set(record)
        if extra or missing:
            raise ValueError(
                f"Model aggregate line {line_number}: unknown={sorted(extra)}, missing={sorted(missing)}"
            )
        if (
            not isinstance(record["model_id"], str)
            or not isinstance(record["benchmark_id"], str)
            or not isinstance(record["suite"], str)
        ):
            raise TypeError(
                f"Model aggregate line {line_number} has invalid identifiers"
            )
        if not isinstance(record["commit_sha"], str) or not SHA_RE.fullmatch(
            record["commit_sha"]
        ):
            raise ValueError(
                f"Model aggregate line {line_number} must pin a 40-character commit SHA"
            )
        if record["holdout_status"] not in {"not_run", "passed", "failed", "blocked"}:
            raise ValueError(
                f"Model aggregate line {line_number} has invalid holdout_status"
            )
        score = number_or_none(record.get("score_percent"), maximum=100)
        pass_rate = number_or_none(record.get("pass_rate_percent"), maximum=100)
        latency = number_or_none(record.get("latency_ms"))
        memory = number_or_none(record.get("memory_mb"))
        if score is None and pass_rate is None and latency is None and memory is None:
            raise ValueError(
                f"Model aggregate line {line_number} contains no measured metric"
            )
        if record.get("evidence_sha256") is not None and not HASH_RE.fullmatch(
            str(record["evidence_sha256"])
        ):
            raise ValueError(
                f"Model aggregate line {line_number} has invalid evidence hash"
            )
        grouped[record["model_id"]].append(
            {
                "benchmark_id": record["benchmark_id"],
                "suite": record["suite"],
                "score_percent": score,
                "pass_rate_percent": pass_rate,
                "latency_ms": latency,
                "memory_mb": memory,
                "evaluated_at": record.get("evaluated_at"),
                "commit_sha": record["commit_sha"],
                "model_revision": record.get("model_revision"),
                "holdout_status": record["holdout_status"],
                "evidence_sha256": record.get("evidence_sha256"),
            }
        )
    result: dict[str, dict[str, Any]] = {}
    for model_id, entries in grouped.items():
        scores = [e["score_percent"] for e in entries if e["score_percent"] is not None]
        pass_rates = [
            e["pass_rate_percent"]
            for e in entries
            if e["pass_rate_percent"] is not None
        ]
        latencies = [e["latency_ms"] for e in entries if e["latency_ms"] is not None]
        memories = [e["memory_mb"] for e in entries if e["memory_mb"] is not None]
        by_suite: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for entry in entries:
            by_suite[entry["suite"]].append(entry)
        suite_metrics = []
        for suite, suite_entries in sorted(by_suite.items()):
            suite_scores = [
                e["score_percent"]
                for e in suite_entries
                if e["score_percent"] is not None
            ]
            suite_pass_rates = [
                e["pass_rate_percent"]
                for e in suite_entries
                if e["pass_rate_percent"] is not None
            ]
            suite_latencies = [
                e["latency_ms"] for e in suite_entries if e["latency_ms"] is not None
            ]
            suite_memories = [
                e["memory_mb"] for e in suite_entries if e["memory_mb"] is not None
            ]
            suite_metrics.append(
                {
                    "suite": suite,
                    "benchmark_count": len(suite_entries),
                    "score_mean_percent": (
                        round(sum(suite_scores) / len(suite_scores), 3)
                        if suite_scores
                        else None
                    ),
                    "pass_rate_mean_percent": (
                        round(sum(suite_pass_rates) / len(suite_pass_rates), 3)
                        if suite_pass_rates
                        else None
                    ),
                    "latency_ms": {
                        "p50": percentile(suite_latencies, 0.50),
                        "p95": percentile(suite_latencies, 0.95),
                        "p99": percentile(suite_latencies, 0.99),
                    },
                    "memory_mb_peak": max(suite_memories) if suite_memories else None,
                }
            )
        result[model_id] = {
            "benchmark_count": len(entries),
            "score_mean_percent": (
                round(sum(scores) / len(scores), 3) if scores else None
            ),
            "pass_rate_mean_percent": (
                round(sum(pass_rates) / len(pass_rates), 3) if pass_rates else None
            ),
            "suite_metrics": suite_metrics,
            "latency_ms": {
                "p50": percentile(latencies, 0.50),
                "p95": percentile(latencies, 0.95),
                "p99": percentile(latencies, 0.99),
            },
            "memory_mb_peak": max(memories) if memories else None,
            "holdout_status": (
                "failed"
                if any(e["holdout_status"] == "failed" for e in entries)
                else (
                    "blocked"
                    if any(e["holdout_status"] == "blocked" for e in entries)
                    else (
                        "passed"
                        if entries
                        and all(e["holdout_status"] == "passed" for e in entries)
                        else "not_run"
                    )
                )
            ),
            "evidence": entries,
        }
    return result


def workflow_summary(path: Path | None) -> dict[str, Any]:
    if path is None or not path.exists():
        return {
            "status": "NOT_AVAILABLE",
            "coverage": "NOT_AVAILABLE",
            "source_window": 0,
            "latest_by_workflow": [],
            "pass_rate_percent": None,
            "success_count": 0,
            "failure_count": 0,
            "in_progress_count": 0,
            "action_required_count": 0,
            "cancelled_count": 0,
            "other_count": 0,
        }
    payload = read_json(path)
    runs = payload.get("workflow_runs", []) if isinstance(payload, dict) else payload
    if not isinstance(runs, list):
        raise TypeError("Workflow run source must contain a workflow_runs array")
    latest: dict[str, dict[str, Any]] = {}
    for run in runs:
        if not isinstance(run, dict):
            continue
        workflow_id = run.get("workflow_id")
        name = run.get("name")
        if not workflow_id or not isinstance(name, str):
            continue
        candidate = {
            "workflow_id": int(workflow_id),
            "name": name[:120],
            "status": (
                run.get("status")
                if run.get("status") in {"queued", "in_progress", "completed"}
                else "unknown"
            ),
            "conclusion": (
                run.get("conclusion")
                if run.get("conclusion")
                in {
                    "success",
                    "failure",
                    "cancelled",
                    "skipped",
                    "timed_out",
                    "action_required",
                    "neutral",
                }
                else None
            ),
            "run_number": (
                run.get("run_number")
                if isinstance(run.get("run_number"), int)
                else None
            ),
            "updated_at": (
                run.get("updated_at")
                if isinstance(run.get("updated_at"), str)
                else None
            ),
            "url": (
                run.get("html_url")
                if isinstance(run.get("html_url"), str)
                and PUBLIC_RUN_URL_RE.fullmatch(run["html_url"])
                else None
            ),
        }
        previous = latest.get(str(workflow_id))
        if previous is None or str(candidate["updated_at"] or "") > str(
            previous["updated_at"] or ""
        ):
            latest[str(workflow_id)] = candidate
    rows = sorted(latest.values(), key=lambda x: x["name"].lower())
    # Report the latest completed outcome per workflow, not every historical run
    # in the API window. Otherwise one old failure can keep the fleet score red
    # after a later successful rerun of that same workflow.
    completed = [
        x
        for x in rows
        if x.get("status") == "completed"
        and x.get("conclusion") in {"success", "failure"}
    ]
    successes = sum(x.get("conclusion") == "success" for x in completed)
    failures = sum(x.get("conclusion") == "failure" for x in completed)
    pass_rate = round(100 * successes / len(completed), 2) if completed else None
    in_progress = sum(x.get("status") in {"queued", "in_progress"} for x in rows)
    action_required = sum(
        x.get("status") == "completed" and x.get("conclusion") == "action_required"
        for x in rows
    )
    cancelled = sum(
        x.get("status") == "completed" and x.get("conclusion") == "cancelled"
        for x in rows
    )
    other = len(rows) - successes - failures - in_progress - action_required - cancelled
    return {
        "status": "AVAILABLE",
        "coverage": "WINDOW_ONLY",
        "source_window": len(runs),
        "latest_by_workflow": rows,
        "pass_rate_percent": pass_rate,
        "success_count": successes,
        "failure_count": failures,
        "in_progress_count": in_progress,
        "action_required_count": action_required,
        "cancelled_count": cancelled,
        "other_count": other,
    }


def issue_summary(path: Path | None) -> dict[str, Any]:
    if path is None or not path.exists():
        return {
            "status": "NOT_AVAILABLE",
            "open_issues": None,
            "open_production_readiness_issues": None,
        }
    payload = read_json(path)
    if not isinstance(payload, dict) or set(payload) != {
        "open_issues",
        "open_production_readiness_issues",
    }:
        raise ValueError(
            "Issue summary must contain only open_issues and open_production_readiness_issues"
        )
    values = {}
    for field, value in payload.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"Issue count {field} must be a non-negative integer")
        values[field] = value
    return {"status": "AVAILABLE", **values}


def build(
    root: Path,
    output: Path,
    runs_path: Path | None,
    commit_sha: str | None,
    issue_counts_path: Path | None = None,
) -> dict[str, Any]:
    registry = read_json(root / "config/model-fleet-120-registry.json")
    specialist = read_json(root / "config/specialist-repository-catalog.json")
    bot_accounting = read_json(
        root / "config/generated/bot-accounting-placement-audit.json", required=False
    )
    connection_readiness = read_json(
        root / "config/generated/runtime-connection-readiness.json", required=False
    )
    router = read_json(root / "config/buddy-model-router.json", required=False)
    open_model_lab = read_json(
        root / "config/generated/buddy_open_model_coding_lab.json", required=False
    )
    models = compact_models(registry)
    model_metrics = aggregate_model_metrics(
        root / "artifacts/telemetry/public-radar/model-aggregates.jsonl"
    )
    generated = utc_now()
    sha = commit_sha or os.environ.get("GITHUB_SHA") or "unknown"
    if sha != "unknown" and not SHA_RE.fullmatch(sha):
        raise ValueError("GITHUB_SHA must be a full 40-character commit SHA")
    runs = workflow_summary(runs_path)
    issues = issue_summary(issue_counts_path)

    leaderboard_models = []
    for model in models:
        metrics = model_metrics.get(model["model_id"])
        leaderboard_models.append(
            {
                **model,
                "benchmark_status": "MEASURED" if metrics else "NOT_MEASURED",
                "metrics": metrics,
            }
        )
    routing_connectors = []
    routing_policy = {
        "default_mode": "NOT_REPORTED",
        "automatic_paid_upgrade": None,
        "paid_use_requires_per_request_approval": None,
        "free_fallback_required": None,
        "connectors": [],
    }
    if router is not None:
        policy = router.get("policy", {})
        for item in router.get("connectors", []):
            if not isinstance(item, dict):
                raise TypeError("Invalid model-router connector record")
            connector_id, label, mode = (
                item.get("id"),
                item.get("label"),
                item.get("mode"),
            )
            if (
                not isinstance(connector_id, str)
                or not isinstance(label, str)
                or mode not in {"free", "premium"}
            ):
                raise ValueError(
                    "Model-router connector is missing safe public identity or mode"
                )
            routing_connectors.append(
                {
                    "id": connector_id,
                    "label": label[:120],
                    "mode": mode,
                    "protocol": str(item.get("protocol", "unknown"))[:80],
                    "implementation_status": str(
                        item.get("implementation_status", "unknown")
                    )[:80],
                    "availability": str(item.get("availability", "unknown"))[:80],
                    "task_types": [
                        str(x)[:80]
                        for x in item.get("task_types", [])
                        if isinstance(x, str)
                    ][:30],
                }
            )
        routing_policy = {
            "default_mode": router.get("default_mode", "NOT_REPORTED"),
            "automatic_paid_upgrade": policy.get("automatic_paid_upgrade"),
            "paid_use_requires_per_request_approval": policy.get(
                "paid_use_requires_per_request_approval"
            ),
            "free_fallback_required": policy.get("free_fallback_required"),
            "connectors": routing_connectors,
        }
    external_catalog = {
        "status": "NOT_REPORTED",
        "catalog_reviewed_on": None,
        "stale_after_days": None,
        "model_family_count": 0,
        "hosted_provider_model_count": 0,
        "artifact_source_count": 0,
        "inference_provider_count": 0,
        "model_families": [],
        "hosted_provider_models": [],
        "artifact_sources": [],
        "inference_providers": [],
        "weight_access_classes": [],
        "capability_areas": [],
    }
    if open_model_lab is not None:
        safe_families = []
        for item in open_model_lab.get("model_families", []):
            if not isinstance(item, dict):
                raise TypeError("Invalid external model family record")
            variants = []
            for variant in item.get("checkpoint_variants", []):
                if not isinstance(variant, dict):
                    continue
                size = number_or_none(variant.get("download_size_gb"))
                variants.append(
                    {
                        "id": str(variant.get("id", "unknown"))[:80],
                        "repository": str(variant.get("repository", ""))[:160],
                        "download_size_gb": size,
                    }
                )
            safe_families.append(
                {
                    "id": str(item.get("id", ""))[:120],
                    "label": str(item.get("label", ""))[:160],
                    "developer": str(item.get("developer", ""))[:120],
                    "access": str(item.get("access", "unknown"))[:80],
                    "license": str(item.get("license", "unknown"))[:500],
                    "official_source": (
                        item.get("official_source")
                        if isinstance(item.get("official_source"), str)
                        and item.get("official_source", "").startswith("https://")
                        else None
                    ),
                    "model_id": str(item.get("model_id", ""))[:160],
                    "architecture": str(item.get("architecture", ""))[:240],
                    "modalities": [
                        str(x)[:40]
                        for x in item.get("modalities", [])
                        if isinstance(x, str)
                    ][:20],
                    "context_window_tokens": (
                        item.get("context_window_tokens")
                        if isinstance(item.get("context_window_tokens"), int)
                        else None
                    ),
                    "maximum_output_tokens": (
                        item.get("maximum_output_tokens")
                        if isinstance(item.get("maximum_output_tokens"), int)
                        else None
                    ),
                    "weight_formats": [
                        str(x)[:40]
                        for x in item.get("weight_formats", [])
                        if isinstance(x, str)
                    ][:20],
                    "checkpoint_variants": variants,
                    "exact_checkpoint_review_required": item.get(
                        "exact_checkpoint_review_required"
                    )
                    is True,
                }
            )
        safe_frontier = []
        for item in open_model_lab.get("frontier_references", []):
            if not isinstance(item, dict):
                continue
            pricing = item.get("pricing_usd_per_million_tokens")
            safe_pricing = pricing if isinstance(pricing, dict) else None
            safe_frontier.append(
                {
                    "id": str(item.get("id", ""))[:120],
                    "label": str(item.get("label", ""))[:160],
                    "provider": str(item.get("provider", ""))[:80],
                    "access": str(item.get("access", "unknown"))[:80],
                    "official_source": (
                        item.get("official_source")
                        if isinstance(item.get("official_source"), str)
                        and item.get("official_source", "").startswith("https://")
                        else None
                    ),
                    "exact_model_id_required_at_run": item.get(
                        "exact_model_id_required_at_run"
                    )
                    is True,
                    "exact_model_id": str(item.get("exact_model_id", ""))[:160],
                    "inference_profiles": [
                        str(x)[:160]
                        for x in item.get("inference_profiles", [])
                        if isinstance(x, str)
                    ][:20],
                    "adapter_status": str(item.get("adapter_status", "unknown"))[:80],
                    "free_tier": item.get("free_tier") is True,
                    "paid_approval_required": item.get("paid_approval_required")
                    is True,
                    "pricing_usd_per_million_tokens": safe_pricing,
                }
            )
        safe_artifact_sources = []
        for item in open_model_lab.get("model_artifact_sources", []):
            if not isinstance(item, dict):
                continue
            safe_artifact_sources.append(
                {
                    "id": str(item.get("id", ""))[:120],
                    "name": str(item.get("name", ""))[:160],
                    "url": (
                        item.get("url")
                        if isinstance(item.get("url"), str)
                        and item.get("url", "").startswith("https://")
                        else None
                    ),
                    "access": str(item.get("access", "unknown"))[:100],
                    "metadata_status": str(item.get("metadata_status", "unknown"))[
                        :100
                    ],
                    "integration_status": str(
                        item.get("integration_status", "unknown")
                    )[:100],
                    "router_connector_id": str(item.get("router_connector_id", ""))[
                        :120
                    ],
                    "exact_checkpoint_license_review_required": item.get(
                        "exact_checkpoint_license_review_required"
                    )
                    is True,
                    "automatic_download": item.get("automatic_download") is True,
                    "automatic_execution": item.get("automatic_execution") is True,
                }
            )
        safe_inference_providers = []
        for item in open_model_lab.get("inference_provider_matrix", []):
            if not isinstance(item, dict):
                continue
            safe_inference_providers.append(
                {
                    "id": str(item.get("id", item.get("connector_id", "")))[:120],
                    "provider": str(item.get("provider", ""))[:120],
                    "mode": str(item.get("mode", "unknown"))[:40],
                    "protocol": str(item.get("protocol", "unknown"))[:80],
                    "implementation_status": str(
                        item.get("implementation_status", "unknown")
                    )[:80],
                    "configuration_status": str(
                        item.get("configuration_status", "unknown")
                    )[:80],
                    "paid_calls_automatic": item.get("paid_calls_automatic") is True,
                    "connection_truth": str(item.get("connection_truth", "unknown"))[
                        :120
                    ],
                }
            )
        safe_weight_classes = []
        for item in open_model_lab.get("weight_access_classes", []):
            if not isinstance(item, dict):
                continue
            safe_weight_classes.append(
                {
                    "id": str(item.get("id", ""))[:80],
                    "label": str(item.get("label", ""))[:120],
                    "download_cost": str(item.get("download_cost", ""))[:300],
                    "rights": str(item.get("rights", ""))[:300],
                }
            )
        capability_areas = [
            str(x)[:100]
            for x in open_model_lab.get("capability_taxonomy", [])
            if isinstance(x, str)
        ][:100]
        external_catalog = {
            "status": "CATALOGUED",
            "catalog_reviewed_on": open_model_lab.get("catalog_reviewed_on"),
            "stale_after_days": open_model_lab.get("stale_after_days"),
            "model_family_count": len(safe_families),
            "hosted_provider_model_count": len(safe_frontier),
            "artifact_source_count": len(safe_artifact_sources),
            "inference_provider_count": len(safe_inference_providers),
            "model_families": safe_families,
            "hosted_provider_models": safe_frontier,
            "artifact_sources": safe_artifact_sources,
            "inference_providers": safe_inference_providers,
            "weight_access_classes": safe_weight_classes,
            "capability_areas": capability_areas,
        }
    leaderboard = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated,
        "repository": "DreamCo-Technologies/Dreamcobots",
        "commit_sha": sha,
        "source_status": "CANONICAL_REGISTRY",
        "model_count": len(models),
        "trained_model_count": sum(m["trained"] for m in models),
        "models": leaderboard_models,
        "routing_policy": routing_policy,
        "routing_metrics_status": "NOT_REPORTED",
        "router_confusion_matrix": None,
        "external_model_catalog": external_catalog,
        "truth_boundary": "Registry targets and plans are not trained weights. Metrics are published only from aggregate-only, commit-pinned benchmark records. Missing metrics remain null.",
    }

    bot_profiles = []
    bot_registry_status = "NOT_REPORTED"
    if bot_accounting is not None:
        profiles = bot_accounting.get("canonical_profiles")
        if not isinstance(profiles, list):
            raise ValueError(
                "Bot accounting source must contain canonical_profiles array"
            )
        seen_bot_ids = set()
        for item in profiles:
            if not isinstance(item, dict):
                raise TypeError("Invalid canonical bot profile")
            bot_id, division, category, cohort = (
                item.get("slug"),
                item.get("division"),
                item.get("category"),
                item.get("cohort"),
            )
            if not all(
                isinstance(value, str) and value.strip()
                for value in (bot_id, division, category, cohort)
            ):
                raise ValueError(
                    "Canonical bot profile is missing a required public identity field"
                )
            if bot_id in seen_bot_ids:
                raise ValueError(f"Duplicate canonical bot ID: {bot_id}")
            seen_bot_ids.add(bot_id)
            bot_profiles.append(
                {
                    "bot_id": bot_id,
                    "division": division,
                    "category": category,
                    "cohort": cohort,
                    "lifecycle_state": "CATALOGUED",
                    "dependencies": None,
                }
            )
        if len(bot_profiles) != bot_accounting.get("canonical_bot_count"):
            raise ValueError(
                "Canonical bot profile count does not match canonical_bot_count"
            )
        bot_registry_status = "CANONICAL_PROFILE_REGISTRY"

    repositories = []
    for item in specialist.get("repositories", []):
        if not isinstance(item, dict):
            continue
        repositories.append(
            {
                "repository": item.get("repository_name"),
                "domain": str(item.get("domain", ""))[:160],
                "language": str(item.get("language", "unknown"))[:40],
                "readiness": str(item.get("readiness", "unknown"))[:80],
                "capability_ids": [
                    str(x)[:120]
                    for x in item.get("capability_ids", [])
                    if isinstance(x, str)
                ][:30],
            }
        )
    capability = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated,
        "repository": "DreamCo-Technologies/Dreamcobots",
        "commit_sha": sha,
        "specialist_repository_count": len(repositories),
        "specialist_repositories": repositories,
        "bot_registry_status": bot_registry_status,
        "bot_profile_count": len(bot_profiles),
        "bot_profiles": bot_profiles,
        "model_target_count": len(models),
        "model_targets": [
            {"model_id": m["model_id"], "tier": m["tier"], "status": m["status"]}
            for m in models
        ],
        "truth_boundary": "Catalog presence and lifecycle labels do not prove a live adapter or production execution.",
    }

    data_factory_path = (
        root / "artifacts/telemetry/public-radar/data-factory-aggregates.json"
    )
    data_factory_source = read_json(data_factory_path, required=False)
    if data_factory_source is None:
        factory = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": generated,
            "repository": "DreamCo-Technologies/Dreamcobots",
            "commit_sha": sha,
            "status": "NOT_REPORTED",
            "sample_count": None,
            "accepted_count": None,
            "rejected_count": None,
            "max_ngram_overlap_percent": None,
            "deduplication_rejection_rate_percent": None,
            "division_coverage_percent": None,
            "provenance_counts": [],
            "truth_boundary": "No approved public aggregate was present; null means unknown, not zero.",
        }
    else:
        check_no_forbidden_keys(data_factory_source)
        extra = set(data_factory_source) - DATA_FACTORY_FIELDS
        missing = {"sample_count", "accepted_count", "rejected_count"} - set(
            data_factory_source
        )
        if extra or missing:
            raise ValueError(
                f"Data-factory aggregate fields invalid: unknown={sorted(extra)}, missing={sorted(missing)}"
            )
        counts = {}
        for field in ("sample_count", "accepted_count", "rejected_count"):
            value = data_factory_source[field]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"Data-factory {field} must be a non-negative integer")
            counts[field] = value
        provenance = data_factory_source.get("provenance_counts", [])
        if not isinstance(provenance, list):
            raise ValueError("Data-factory provenance_counts must be an array")
        safe_provenance = []
        for item in provenance:
            if not isinstance(item, dict) or set(item) != {
                "license",
                "count",
                "permission_class",
            }:
                raise ValueError(
                    "Data-factory provenance entries must contain only license, count and permission_class"
                )
            if not isinstance(item["license"], str) or len(item["license"]) > 80:
                raise ValueError("Invalid public provenance license label")
            if (
                isinstance(item["count"], bool)
                or not isinstance(item["count"], int)
                or item["count"] < 0
            ):
                raise ValueError("Invalid public provenance count")
            if item["permission_class"] not in {
                "TRAINING_APPROVED",
                "RAG_ONLY",
                "FACT_EXTRACTION_ONLY",
                "BLOCKED",
                "UNKNOWN",
            }:
                raise ValueError("Invalid public provenance permission class")
            safe_provenance.append(
                {
                    "license": item["license"],
                    "count": item["count"],
                    "permission_class": item["permission_class"],
                }
            )
        factory = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": generated,
            "repository": "DreamCo-Technologies/Dreamcobots",
            "commit_sha": sha,
            "status": "REPORTED",
            **counts,
            "max_ngram_overlap_percent": number_or_none(
                data_factory_source.get("max_ngram_overlap_percent"), maximum=100
            ),
            "deduplication_rejection_rate_percent": number_or_none(
                data_factory_source.get("deduplication_rejection_rate_percent"),
                maximum=100,
            ),
            "division_coverage_percent": number_or_none(
                data_factory_source.get("division_coverage_percent"), maximum=100
            ),
            "provenance_counts": safe_provenance,
            "truth_boundary": "Only aggregate counters and rights-reviewed provenance classes are exposed; no source rows or corpus text.",
        }

    runtime_connections = {
        "status": "NOT_REPORTED",
        "declared": None,
        "verified": None,
        "unverified": None,
        "all_verified": None,
    }
    if connection_readiness is not None:
        declared = connection_readiness.get("connection_count")
        verified = connection_readiness.get("runtime_verified_count")
        all_verified = connection_readiness.get(
            "all_declared_runtime_connections_verified"
        )
        if (
            any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in (declared, verified)
            )
            or verified > declared
            or not isinstance(all_verified, bool)
        ):
            raise ValueError("Runtime connection readiness summary is invalid")
        runtime_connections = {
            "status": (
                "VERIFIED"
                if all_verified and declared == verified
                else "CONNECTIONS_PENDING"
            ),
            "declared": declared,
            "verified": verified,
            "unverified": declared - verified,
            "all_verified": all_verified,
        }
    production_ready_bots = None
    if bot_accounting is not None:
        value = bot_accounting.get("production_ready_profiles")
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            production_ready_bots = value
    fleet = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated,
        "repository": "DreamCo-Technologies/Dreamcobots",
        "commit_sha": sha,
        "workflow_health": runs,
        "issue_health": issues,
        "model_targets": {
            "total": len(models),
            "trained": sum(m["trained"] for m in models),
        },
        "specialist_repositories": {"catalogued": len(repositories)},
        "bot_profiles": {
            "catalogued": len(bot_profiles),
            "production_ready": production_ready_bots,
            "registry_status": bot_registry_status,
        },
        "runtime_connections": runtime_connections,
        "data_factory_status": factory["status"],
        "routing_metrics_status": "NOT_REPORTED",
        "truth_boundary": "Workflow metadata is not deployment evidence. Model and repository counts are catalog facts, not production-readiness claims.",
    }

    outputs = {
        "fleet_health.json": fleet,
        "model_leaderboard.json": leaderboard,
        "data_factory_stats.json": factory,
        "capability_catalog.json": capability,
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, payload in outputs.items():
        check_no_forbidden_keys(payload)
        check_no_sensitive_values(payload)
        target = output / name
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=output, delete=False
        ) as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            temp_name = handle.name
        Path(temp_name).replace(target)
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=Path("public_radar"))
    parser.add_argument("--workflow-runs-json", type=Path)
    parser.add_argument("--issue-counts-json", type=Path)
    parser.add_argument("--commit-sha")
    args = parser.parse_args()
    build(
        args.root.resolve(),
        args.output.resolve(),
        args.workflow_runs_json,
        args.commit_sha,
        args.issue_counts_json,
    )
    print(
        "Public Radar generated: fleet_health, model_leaderboard, data_factory_stats, capability_catalog"
    )
    print(
        "Privacy boundary: allowlisted aggregate fields only; no raw prompts, completions, credentials, SQLite or model weights."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
