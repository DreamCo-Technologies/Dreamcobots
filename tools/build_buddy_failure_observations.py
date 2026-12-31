#!/usr/bin/env python3
"""Turn a failed GitHub Actions run into safe Buddy diagnosis recommendations."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from tools.buddy_failure_learning import (
    group_failure_observations,
    recommend,
)
from tools.buddy_failure_receipts import load_ledger, reconcile, save_ledger

_SECRET_PATTERNS = (
    re.compile(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{12,}"),
    re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|secret|password|authorization)\s*[:=]\s*[^\s,;]+"
    ),
    re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
)


def sanitized_job_log_signature(log_text: Any) -> str:
    """Hash bounded failure context after redaction and volatile-field normalization."""
    if not isinstance(log_text, str) or not log_text.strip():
        return ""
    bounded = (
        log_text if len(log_text) <= 262144 else log_text[:131072] + log_text[-131072:]
    )
    lines = bounded.splitlines()
    failure_line = re.compile(
        r"(?i)(traceback|assertionerror|syntaxerror|typeerror|modulenotfounderror|"
        r"error:|failed|failure|##\[error\]|not ok|^E\s)"
    )
    selected = []
    for index, line in enumerate(lines):
        if failure_line.search(line):
            selected.extend(lines[max(0, index - 1) : min(len(lines), index + 2)])
    if not selected:
        return ""
    sanitized = "\n".join(dict.fromkeys(selected))[:262144]
    sanitized = re.sub(r"\x1b\[[0-9;]*m", "", sanitized)
    for pattern in _SECRET_PATTERNS:
        sanitized = pattern.sub("[REDACTED]", sanitized)
    sanitized = re.sub(r"(?i)(https?://[^\s?]+)\?[^\s]+", r"\1?[REDACTED]", sanitized)
    sanitized = re.sub(
        r"\b20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z\b", "TIMESTAMP", sanitized
    )
    sanitized = re.sub(r"\b[0-9a-f]{40}\b", "SHA", sanitized)
    sanitized = re.sub(r"0x[0-9a-fA-F]+", "0xADDR", sanitized)
    sanitized = re.sub(r"(?i)\bline\s+\d+\b", "line LINE", sanitized)
    sanitized = re.sub(r":\d+\b", ":LINE", sanitized)
    sanitized = re.sub(r"\b\d{5,}\b", "N", sanitized)
    sanitized = re.sub(r"\s+", " ", sanitized).strip().lower()
    if not sanitized:
        return ""
    return hashlib.sha256(sanitized.encode("utf-8")).hexdigest()


class LogRedirectHandler(HTTPRedirectHandler):
    """Never forward the GitHub bearer token to a signed log storage URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        host = parsed.hostname or ""
        if (
            not req.full_url.startswith("https://api.github.com/")
            or parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
            or parsed.fragment
            or not host.endswith(
                (".blob.core.windows.net", ".actions.githubusercontent.com")
            )
        ):
            raise HTTPError(
                req.full_url, code, "Unsafe log redirect rejected", headers, fp
            )
        return Request(newurl, headers={"User-Agent": "DreamCo-Buddy-Failure-Learning"})


def _job_request(url, token):
    return Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DreamCo-Buddy-Failure-Learning",
        },
    )


def _decode_log(data):
    """GitHub job logs are normally plain text; bound optional archive decoding."""
    if not data.startswith(b"PK"):
        return data[:262144].decode("utf-8", "replace")
    chunks = []
    remaining = 262144
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist()[:128]:
            if remaining <= 0:
                break
            if item.is_dir() or item.file_size > 2 * 1024 * 1024:
                continue
            with archive.open(item) as stream:
                chunk = stream.read(remaining)
            chunks.append(chunk.decode("utf-8", "replace"))
            remaining -= len(chunk)
    return "\n".join(chunks)


def fetch_failed_job_logs(
    run: dict[str, Any], repository: str, token: str, max_jobs: int = 20
) -> dict[str, int]:
    """Fetch exact-run failed logs with bounded requests; retain only digests."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("repository must be an owner/name slug")
    if not token:
        raise ValueError("GH_TOKEN is required for failed-job log intake")
    if type(max_jobs) is not int or not 1 <= max_jobs <= 50:
        raise ValueError("max_jobs must be between 1 and 50")
    run_id = str(run.get("id") or run.get("databaseId") or "")
    head_sha = str(run.get("headSha") or "")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", run_id) or not re.fullmatch(
        r"[0-9a-f]{40}", head_sha
    ):
        raise ValueError("Exact numeric run ID and immutable head SHA are required")
    if run.get("repository") != repository:
        raise ValueError("Repository identity mismatch")
    fetched = failed = skipped = 0
    opener = build_opener(LogRedirectHandler())
    accepted = {"failure", "timed_out", "action_required"}
    for job in run.get("jobs", []):
        job.pop("log_text", None)
        job.pop("sanitized_error_signature", None)
        job.pop("log_fetch_status", None)
        if job.get("conclusion") not in accepted:
            continue
        if fetched + failed >= max_jobs:
            job["log_fetch_status"] = "LIMIT_REACHED"
            skipped += 1
            continue
        job_id = str(job.get("databaseId") or job.get("id") or "")
        if not re.fullmatch(r"[1-9][0-9]{0,19}", job_id):
            job["log_fetch_status"] = "MISSING_JOB_ID"
            failed += 1
            continue
        url = f"https://api.github.com/repos/{repository}/actions/jobs/{job_id}"
        try:
            with opener.open(_job_request(url, token), timeout=25) as response:
                if response.geturl() != url:
                    raise ValueError("Unexpected job metadata redirect")
                metadata_bytes = response.read(262145)
                if len(metadata_bytes) > 262144:
                    raise ValueError("Job metadata exceeds bound")
                meta = json.loads(metadata_bytes)
                if not isinstance(meta, dict):
                    raise TypeError("Invalid job metadata")
            if (
                str(meta.get("id")) != job_id
                or str(meta.get("run_id")) != run_id
                or meta.get("head_sha") != head_sha
                or meta.get("status") != "completed"
                or meta.get("conclusion") != job.get("conclusion")
                or meta.get("url") != url
            ):
                job["log_fetch_status"] = "JOB_IDENTITY_MISMATCH"
                failed += 1
                continue
            with opener.open(
                _job_request(url + "/logs", token), timeout=25
            ) as response:
                data = response.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                job["log_fetch_status"] = "ARCHIVE_TOO_LARGE"
                failed += 1
                continue
            digest = sanitized_job_log_signature(_decode_log(data))
            if not digest:
                job["log_fetch_status"] = "EMPTY_LOG"
                failed += 1
                continue
            job["sanitized_error_signature"] = digest
            job["log_fetch_status"] = "EXACT_JOB_LOG_DIGEST"
            fetched += 1
        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            TypeError,
            RuntimeError,
            zipfile.BadZipFile,
        ):
            job["log_fetch_status"] = "FETCH_FAILED"
            failed += 1
    return {"fetched_jobs": fetched, "failed_jobs": failed, "skipped_jobs": skipped}


def build_observations(run: dict[str, Any]) -> list[dict[str, Any]]:
    """Create one bounded observation per failed job; omit successful/skipped jobs."""
    observations = []
    for job in run.get("jobs", []):
        if job.get("conclusion") not in {"failure", "timed_out", "action_required"}:
            continue
        failed_steps = [
            step
            for step in job.get("steps", [])
            if step.get("conclusion") in {"failure", "timed_out", "action_required"}
        ]
        step = failed_steps[-1] if failed_steps else {}
        log_signature = (
            job.get("sanitized_error_signature", "")
            if job.get("log_fetch_status") == "EXACT_JOB_LOG_DIGEST"
            else ""
        )
        if not isinstance(log_signature, str) or not re.fullmatch(
            r"[0-9a-f]{64}", log_signature
        ):
            log_signature = ""
        observations.append(
            {
                "repository": run.get("repository", ""),
                "workflow": run.get("name", ""),
                "job": job.get("name", ""),
                "failed_step": step.get("name", "failed job; step detail unavailable"),
                "error_signature": " | ".join(
                    filter(
                        None,
                        [
                            str(job.get("conclusion", "")),
                            str(step.get("conclusion", "")),
                            str(step.get("name", "")),
                        ],
                    )
                ),
                "sanitized_error_signature": log_signature,
                "signature_source": "sanitized_job_log_sha256" if log_signature else "",
                "run_id": str(run.get("id") or run.get("databaseId") or ""),
                "run_url": run.get("url", ""),
                "head_sha": run.get("headSha", ""),
            }
        )
    return observations


def build_report(
    run: dict[str, Any], history: dict[str, Any], memory: dict[str, Any]
) -> dict[str, Any]:
    observations = build_observations(run)
    return {
        "schema": "dreamco.buddy.historical_failure_diagnosis.v1",
        "source_run": {
            "id": run.get("id") or run.get("databaseId"),
            "name": run.get("name"),
            "conclusion": run.get("conclusion"),
            "url": run.get("url"),
            "headSha": run.get("headSha"),
        },
        "observation_count": len(observations),
        "job_log_intake": run.get(
            "_job_log_intake", {"fetched_jobs": 0, "failed_jobs": 0, "skipped_jobs": 0}
        ),
        "root_cause_candidates": group_failure_observations(observations),
        "recommendations": [
            {"observation": obs, "recommendation": recommend(obs, memory, history)}
            for obs in observations
        ],
        "policy": {
            "historical_matches_are_investigation_only": True,
            "historical_commits_auto_applied": False,
            "unverified_records_training_eligible": False,
            "incident_memory_written": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--historical-index", required=True, type=Path)
    parser.add_argument("--memory", type=Path)
    parser.add_argument("--repository", default="")
    parser.add_argument("--fetch-job-logs", action="store_true")
    parser.add_argument("--max-log-jobs", type=int, default=20)
    parser.add_argument("--receipt-state", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run = json.loads(args.run.read_text(encoding="utf-8"))
    if args.repository:
        run["repository"] = args.repository
    if not args.fetch_job_logs:
        for job in run.get("jobs", []):
            job.pop("sanitized_error_signature", None)
            job.pop("log_fetch_status", None)
            job.pop("log_text", None)
    if args.fetch_job_logs:
        import os

        repository = args.repository or str(run.get("repository") or "")
        run["_job_log_intake"] = fetch_failed_job_logs(
            run, repository, os.environ.get("GH_TOKEN", ""), args.max_log_jobs
        )
    history = json.loads(args.historical_index.read_text(encoding="utf-8"))
    memory = (
        json.loads(args.memory.read_text(encoding="utf-8"))
        if args.memory and args.memory.exists()
        else {"incidents": []}
    )
    if args.receipt_state:
        receipts = reconcile(
            load_ledger(args.receipt_state),
            run,
            exact_fetch_performed=args.fetch_job_logs,
        )
        save_ledger(args.receipt_state, receipts)
    report = build_report(run, history, memory)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "observations": report["observation_count"],
                "output": str(args.output),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
