#!/usr/bin/env python3
"""Export allow-listed, non-identifying DreamCo telemetry for the Public Radar.

This exporter is deliberately read-only. It never publishes prompts, completions,
raw logs, local paths, tokens, emails, dataset rows, or model artifacts.
Missing evidence is reported as UNKNOWN/zero, never as a healthy pass.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DB_CANDIDATES = (
    ROOT / "artifacts/telemetry/buddy_evidence.db",
    ROOT / "buddy_evidence.db",
)
WINNERS_JSONL_PATH = ROOT / "arena/results/winners.jsonl"
DISTILL_MANIFEST_CANDIDATES = (
    ROOT / "arena/distill/seen_hashes.json",
    ROOT / "arena/distill/seen_hashes.jsonl",
)
CATALOG_CANDIDATES = (
    ROOT / "config/specialist-repository-registry.json",
    ROOT / "specialist-repository-catalog.json",
)
OUTPUT_DIR = ROOT / "public_radar"
MAX_FILE_BYTES = 256 * 1024
LANGUAGES = {"python", "c", "rust", "swift"}
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._:/+-]{0,63}$")
SECRET_VALUE = re.compile(
    r"(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{12,}|"
    r"AKIA[0-9A-Z]{16}|Bearer\s+[A-Za-z0-9._-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)",
    re.IGNORECASE,
)
PRIVATE_PATH = re.compile(r"(?:^|\s)(?:/[^\s]+|[A-Za-z]:\\[^\s]+)")
PRIVATE_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)


def git_sha() -> str:
    value = os.getenv("GITHUB_SHA", "").strip()
    if not value:
        try:
            value = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                stderr=subprocess.DEVNULL, timeout=5,
            ).strip()
        except (OSError, subprocess.SubprocessError):
            value = ""
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise RuntimeError("A full 40-character commit SHA is required for public telemetry.")
    return value


def safe_gate_name(value: Any) -> str:
    candidate = str(value or "unnamed_gate").strip()
    if not SAFE_NAME.fullmatch(candidate) or SECRET_VALUE.search(candidate) or PRIVATE_EMAIL.search(candidate):
        return "redacted_gate"
    return candidate


def finite_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def first_existing(paths: tuple[Path, ...]) -> Path | None:
    return next((path for path in paths if path.is_file()), None)


def export_fleet_health(commit_sha: str, generated_at: str) -> dict[str, Any]:
    db_path = first_existing(EVIDENCE_DB_CANDIDATES)
    total = passed = 0
    gates: list[dict[str, Any]] = []
    source_status = "MISSING"
    if db_path:
        source_status = "READ"
        try:
            with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5) as conn:
                conn.row_factory = sqlite3.Row
                tables = {
                    row[0] for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                table = next((name for name in ("evidence_receipts", "audit_logs", "runs") if name in tables), None)
                if table:
                    rows = conn.execute(f'SELECT * FROM "{table}" ORDER BY rowid DESC LIMIT 100').fetchall()
                    for row in rows:
                        item = dict(row)
                        total += 1
                        status = str(item.get("status", item.get("passed", ""))).strip().lower()
                        ok = status in {"1", "true", "pass", "passed", "success", "ok"}
                        passed += int(ok)
                        if len(gates) < 15:
                            digest = str(item.get("sha256", item.get("digest", "")))
                            gates.append({
                                "gate": safe_gate_name(item.get("workflow", item.get("gate"))),
                                "passed": ok,
                                "receipt_fingerprint": hashlib.sha256(digest.encode("utf-8")).hexdigest()[:16] if digest else "unavailable",
                            })
        except sqlite3.Error as exc:
            raise RuntimeError(f"Evidence database read failed ({type(exc).__name__}); refusing to publish.") from exc

    rate = round(passed / total, 4) if total else None
    status = "UNKNOWN" if total == 0 else ("HEALTHY" if passed == total else ("DEGRADED" if passed else "CRITICAL"))
    return {
        "schema_version": "1.0.0",
        "generated_at": generated_at,
        "repository": os.getenv("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"),
        "commit_sha": commit_sha,
        "overall_status": status,
        "summary": {
            "status": status,
            "sampled_runs": total,
            "passed_runs": passed,
            "failed_runs": total - passed,
            "pass_rate": rate,
            "evidence_source": source_status,
        },
        "recent_gates": gates,
        "certification_boundary": "CI telemetry only; not production certification or live deployment proof",
    }


def export_model_leaderboard(commit_sha: str, generated_at: str) -> dict[str, Any]:
    stats: dict[str, dict[str, Any]] = {}
    tasks = 0
    malformed = 0
    if WINNERS_JSONL_PATH.is_file():
        with WINNERS_JSONL_PATH.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    malformed += 1
                    continue
                if not isinstance(rec, dict) or not isinstance(rec.get("leaderboard"), list):
                    malformed += 1
                    continue
                tasks += 1
                winner = str(rec.get("winner_lang", "")).lower()
                for entry in rec["leaderboard"]:
                    if not isinstance(entry, dict):
                        continue
                    lang = str(entry.get("lang", "")).lower()
                    if lang not in LANGUAGES:
                        continue
                    bucket = stats.setdefault(lang, {"attempts": 0, "passes": 0, "wins": 0, "scores": [], "latencies": [], "memory": []})
                    bucket["attempts"] += 1
                    is_pass = entry.get("passed") is True
                    if is_pass:
                        bucket["passes"] += 1
                        score = finite_number(entry.get("score"))
                        latency = finite_number(entry.get("avg_ms", entry.get("avg_latency_ms")))
                        memory = finite_number(entry.get("peak_mb", entry.get("avg_peak_mb")))
                        if score is not None and score <= 1:
                            bucket["scores"].append(score)
                        if latency is not None:
                            bucket["latencies"].append(latency)
                        if memory is not None:
                            bucket["memory"].append(memory)
                        if winner == lang:
                            bucket["wins"] += 1

    contenders = []
    for lang, bucket in sorted(stats.items()):
        n = bucket["passes"]
        contenders.append({
            "language": lang,
            "model_id": f"arena_{lang}_candidate",
            "wins": bucket["wins"],
            "attempts": bucket["attempts"],
            "passes": n,
            "pass_rate": round(n / bucket["attempts"], 4) if bucket["attempts"] else 0.0,
            "avg_composite_score": round(sum(bucket["scores"]) / len(bucket["scores"]), 4) if bucket["scores"] else None,
            "avg_latency_ms": round(sum(bucket["latencies"]) / len(bucket["latencies"]), 2) if bucket["latencies"] else None,
            "avg_peak_mb": round(sum(bucket["memory"]) / len(bucket["memory"]), 2) if bucket["memory"] else None,
            "training_status": "SPECIFIED_NOT_TRAINED",
        })
    return {
        "schema_version": "1.0.0",
        "generated_at": generated_at,
        "commit_sha": commit_sha,
        "total_tasks_evaluated": tasks,
        "malformed_records_skipped": malformed,
        "contenders": contenders,
        "interpretation": "Arena fixture aggregates only; not proof of trained weights or independent holdout performance",
    }


def export_data_factory_stats(commit_sha: str, generated_at: str) -> dict[str, Any]:
    manifest_path = first_existing(DISTILL_MANIFEST_CANDIDATES)
    manifest_entries = 0
    if manifest_path:
        try:
            raw = manifest_path.read_text(encoding="utf-8")
            if manifest_path.suffix == ".jsonl":
                manifest_entries = sum(1 for line in raw.splitlines() if line.strip())
            else:
                payload = json.loads(raw)
                if isinstance(payload, list):
                    manifest_entries = len(payload)
                elif isinstance(payload, dict) and isinstance(payload.get("hashes"), list):
                    manifest_entries = len(payload["hashes"])
                else:
                    raise ValueError("Unsupported deduplication manifest shape")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise RuntimeError("Deduplication manifest could not be safely interpreted; refusing to publish.") from exc

    catalog_path = first_existing(CATALOG_CANDIDATES)
    registered = runtime_verified = 0
    if catalog_path:
        try:
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            rows = catalog if isinstance(catalog, list) else catalog.get("specialist_repositories", catalog.get("repositories", catalog.get("specialists", []))) if isinstance(catalog, dict) else None
            if not isinstance(rows, list):
                raise ValueError("Unsupported specialist catalog shape")
            registered = len(rows)
            runtime_verified = sum(1 for row in rows if isinstance(row, dict) and row.get("runtime_verified") is True)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise RuntimeError("Specialist catalog could not be safely interpreted; refusing to publish.") from exc

    return {
        "schema_version": "1.0.0",
        "generated_at": generated_at,
        "commit_sha": commit_sha,
        "metrics": {
            "dedup_manifest_entries": manifest_entries,
            "registered_specialist_repositories": registered,
            "runtime_verified_specialist_repositories": runtime_verified,
            "verified_unique_cleanroom_artifacts": 0,
        },
        "interpretation": "Manifest counts are not independent rights, provenance, or clean-room certification.",
    }



def export_capability_catalog(commit_sha: str, generated_at: str) -> dict[str, Any]:
    """Publish only public-safe capability identifiers and coarse lifecycle states."""
    catalog_path = first_existing(CATALOG_CANDIDATES)
    rows: list[Any] = []
    if catalog_path:
        try:
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            rows = catalog if isinstance(catalog, list) else catalog.get("specialist_repositories", catalog.get("repositories", catalog.get("specialists", []))) if isinstance(catalog, dict) else None
            if not isinstance(rows, list):
                raise ValueError("Unsupported specialist catalog shape")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise RuntimeError("Capability catalog could not be safely interpreted; refusing to publish.") from exc
    allowed_states = {"discovered", "configured", "connected", "authorized", "healthy", "sandbox-verified", "production-verified"}
    capabilities = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        repo = str(row.get("repository", ""))
        capability = str(row.get("capability_id", ""))
        domain = str(row.get("domain", ""))
        state = str(row.get("current_state", "discovered")).lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,79}", repo):
            continue
        if not re.fullmatch(r"dreamco\.[a-z0-9_.-]{2,80}", capability):
            continue
        if not re.fullmatch(r"[a-z0-9_ -]{2,64}", domain):
            domain = "unclassified"
        capabilities.append({
            "repository": repo,
            "capability_id": capability,
            "domain": domain,
            "lifecycle_state": state if state in allowed_states else "unrecognized",
            "repository_exists": row.get("repository_exists") is True,
            "runtime_verified": row.get("runtime_verified") is True,
        })
    return {
        "schema_version": "1.0.0",
        "generated_at": generated_at,
        "commit_sha": commit_sha,
        "registered_count": len(capabilities),
        "runtime_verified_count": sum(1 for item in capabilities if item["runtime_verified"]),
        "capabilities": capabilities,
        "interpretation": "Catalog metadata only; runtime_verified is true only when explicitly recorded by the source registry.",
    }


def assert_public_safe(payload: dict[str, Any]) -> None:
    serialized = json.dumps(payload, sort_keys=True)
    if SECRET_VALUE.search(serialized) or PRIVATE_PATH.search(serialized) or PRIVATE_EMAIL.search(serialized):
        raise ValueError("Public telemetry failed sensitive-value scan.")
    if len(serialized.encode("utf-8")) > MAX_FILE_BYTES:
        raise ValueError("Public radar payload exceeded 256 KB safety limit.")


def main() -> None:
    commit_sha = git_sha()
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    outputs = {
        "fleet_health.json": export_fleet_health(commit_sha, generated_at),
        "model_leaderboard.json": export_model_leaderboard(commit_sha, generated_at),
        "data_factory_stats.json": export_data_factory_stats(commit_sha, generated_at),
        "capability_catalog.json": export_capability_catalog(commit_sha, generated_at),
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, payload in outputs.items():
        assert_public_safe(payload)
        target = OUTPUT_DIR / filename
        target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"[RADAR] exported {filename} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
