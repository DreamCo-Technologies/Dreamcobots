"""Restore advisory receipts from a pinned, trusted main-workflow artifact."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener

from tools.buddy_failure_receipts import (
    MAX_BYTES,
    REPOSITORY,
    empty_ledger,
    save_ledger,
    validate_ledger,
)
from tools.build_buddy_failure_observations import (
    LogRedirectHandler,
    _job_request,
)

ARTIFACT = "buddy-failure-receipts-checkpoint-v1"
WORKFLOW = ".github/workflows/buddy-continuous-repair.yml"
FILENAME = "failure-receipts.json"
MAX_ARCHIVE = MAX_BYTES + 65536


def positive(value):
    if type(value) is not int or value < 1:
        raise ValueError("Invalid metadata identity")
    return value


def stamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Timestamp is not timezone-aware")
    return parsed.astimezone(UTC)


def discover(get, current_run, repository_id, now, *, bootstrap=False):
    """Require a complete bounded view; never fall back to an older artifact."""
    positive(current_run)
    positive(repository_id)
    data = get("/actions/artifacts?" + urlencode({"name": ARTIFACT, "per_page": 100}))
    rows = data["artifacts"]
    total = data["total_count"]
    if (
        type(total) is not int
        or not isinstance(rows, list)
        or total != len(rows)
        or total > 100
    ):
        raise ValueError("Checkpoint inventory incomplete or oversized")
    if not rows:
        if bootstrap:
            return None
        raise ValueError("No visible checkpoint; explicit new-epoch bootstrap required")
    if bootstrap:
        raise ValueError("Bootstrap cannot replace an existing checkpoint")
    timestamps = [stamp(row["created_at"]) for row in rows]
    if timestamps.count(max(timestamps)) != 1:
        raise ValueError("Ambiguous newest checkpoint")
    item = rows[timestamps.index(max(timestamps))]
    artifact_id = positive(item["id"])
    witness = item["workflow_run"]
    run_id = positive(witness["id"])
    sha = witness["head_sha"]
    digest = item["digest"]
    size = positive(item["size_in_bytes"])
    if (
        item["name"] != ARTIFACT
        or item["expired"] is not False
        or stamp(item["expires_at"]) <= now
        or max(timestamps) > now
        or size > MAX_ARCHIVE
        or run_id >= current_run
        or witness["repository_id"] != repository_id
        or witness["head_repository_id"] != repository_id
        or witness["head_branch"] != "main"
        or not re.fullmatch(r"[0-9a-f]{40}", sha)
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
    ):
        raise ValueError("Newest checkpoint metadata not trusted")
    run = get(f"/actions/runs/{run_id}")
    if (
        run["id"] != run_id
        or run["head_sha"] != sha
        or run["head_branch"] != "main"
        or run["path"]
        not in {WORKFLOW, WORKFLOW + "@main", WORKFLOW + "@refs/heads/main"}
        or run["event"] not in {"schedule", "workflow_dispatch"}
        or run["status"] != "completed"
        or any(
            run[key]["id"] != repository_id or run[key]["full_name"] != REPOSITORY
            for key in ("repository", "head_repository")
        )
    ):
        raise ValueError("Checkpoint source run not trusted")
    return artifact_id, size, digest


def decode_checkpoint(data, size, digest):
    if len(data) != size or len(data) > MAX_ARCHIVE:
        raise ValueError("Checkpoint archive size mismatch")
    if "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Checkpoint archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if len(members) != 1 or members[0].filename != FILENAME:
            raise ValueError("Unexpected checkpoint archive members")
        member = members[0]
        if member.is_dir() or member.file_size > MAX_BYTES:
            raise ValueError("Checkpoint member exceeds bound")
        with archive.open(member) as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) != member.file_size:
            raise ValueError("Checkpoint member size mismatch")
    return validate_ledger(json.loads(raw))


def restore(get, download, output, current_run, repository_id, now, *, bootstrap=False):
    if output.exists():
        raise ValueError("Refusing to overwrite a local checkpoint")
    match = discover(get, current_run, repository_id, now, bootstrap=bootstrap)
    if match is None:
        ledger = empty_ledger()
        status = "EXPLICIT_NEW_EPOCH_HISTORY_UNKNOWN"
    else:
        artifact_id, size, digest = match
        ledger = decode_checkpoint(download(artifact_id), size, digest)
        status = "RESTORED_ADVISORY_HISTORY_INCOMPLETE"
    save_ledger(output, ledger)
    return status


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bootstrap", action="store_true")
    args = parser.parse_args()
    if (
        os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
        or os.environ.get("GITHUB_EVENT_NAME") not in {"schedule", "workflow_dispatch"}
        or (
            args.bootstrap
            and (
                os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
                or os.environ.get("GITHUB_ACTOR") != "ireanjordan24"
                or os.environ.get("GITHUB_TRIGGERING_ACTOR") != "ireanjordan24"
            )
        )
    ):
        raise ValueError("Untrusted checkpoint restore context")
    token = os.environ["GH_TOKEN"]
    opener = build_opener(LogRedirectHandler())
    root = f"https://api.github.com/repos/{REPOSITORY}"

    def get(path):
        url = root + path
        with opener.open(_job_request(url, token), timeout=25) as response:
            if response.geturl() != url:
                raise ValueError("Unexpected metadata redirect")
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Metadata exceeds bound")
        return json.loads(raw)

    def download(artifact_id):
        url = root + f"/actions/artifacts/{artifact_id}/zip"
        with opener.open(_job_request(url, token), timeout=25) as response:
            return response.read(MAX_ARCHIVE + 1)

    try:
        status = restore(
            get,
            download,
            args.output,
            int(os.environ["GITHUB_RUN_ID"]),
            int(os.environ["GITHUB_REPOSITORY_ID"]),
            datetime.now(UTC),
            bootstrap=args.bootstrap,
        )
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, zipfile.BadZipFile):
        # Never expose signed URLs, tokens, archive content or exception details.
        print("CHECKPOINT_RESTORE_INCOMPLETE")
        return 2
    print(status)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
