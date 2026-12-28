"""Advance a bounded offline recovery queue from exact public inventory observations.

Run via python -m scripts.recovery_controller with explicit local inventory,
ledger, and state files. The state checksum detects accidental corruption, not
authenticity. Each observation validates scoped lease claims; no external
worker, checkout, dispatch or merge is authorized. Hosted inventory runs
start a fresh view; a local operator retains state across runs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts.coding_agent_coordination import (
    ACTIVE,
    SHA,
    load_json,
    unique_keys,
    valid_branch,
    validate_ledger,
)

SCHEMA = "dreamco.recovery_controller.v1"
MAX_ROWS = 1000
MAX_INVENTORY_BYTES = 8_000_000
MAX_AGE = timedelta(hours=2)
MAX_TASKS = 100
ADVISORY_SCHEMA = "dreamco.failure_recovery_receipts.v1"
ADVISORY_REPO = "DreamCo-Technologies/Dreamcobots"
ADVISORY_FIELDS = {
    "receipt_id",
    "repository",
    "run_id",
    "head_sha",
    "job_id",
    "conclusion",
    "root_candidate_id",
    "observation_state",
    "repair_verified",
    "training_eligible",
}
ADVISORY_CONCLUSIONS = {"failure", "timed_out", "action_required"}


def advisory_rows(document):
    """Validate the optional producer contract; metadata is not authenticated proof."""
    if document is None:
        return []
    require(isinstance(document, dict) and set(document) == {"schema", "receipts"})
    require(document["schema"] == ADVISORY_SCHEMA)
    rows = document["receipts"]
    require(isinstance(rows, list) and len(rows) <= MAX_ROWS)
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == ADVISORY_FIELDS)
        require(row["repository"] == ADVISORY_REPO)
        require(isinstance(row["head_sha"], str) and SHA.fullmatch(row["head_sha"]))
        for field in ("run_id", "job_id"):
            require(
                isinstance(row[field], str)
                and re.fullmatch(r"[1-9][0-9]{0,19}", row[field])
            )
        require(
            isinstance(row["conclusion"], str)
            and row["conclusion"] in ADVISORY_CONCLUSIONS
        )
        require(row["repair_verified"] is False and row["training_eligible"] is False)
        identity = hashlib.sha256(
            f"{ADVISORY_REPO}|{row['run_id']}|{row['head_sha']}|{row['job_id']}".encode()
        ).hexdigest()
        key = (row["run_id"], row["job_id"])
        require(row["receipt_id"] == identity and key not in seen)
        seen.add(key)
        group = row["root_candidate_id"]
        if row["observation_state"] == "UNCONFIRMED_SIGNATURE_CANDIDATE":
            require(isinstance(group, str) and re.fullmatch(r"rc-[0-9a-f]{20}", group))
        else:
            require(row["observation_state"] == "NEEDS_TRUSTED_LOG" and group is None)
    return rows


def read_advisory(path):
    with path.open("rb") as source:
        raw = source.read(2 * 1024 * 1024 + 1)
    require(len(raw) <= 2 * 1024 * 1024)
    return json.loads(raw, object_pairs_hook=unique_keys)


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def stamp(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("timestamp requires timezone")
    return result.astimezone(UTC)


def require(value):
    if not value:
        raise ValueError("invalid or inconsistent recovery evidence")


def initial():
    return {
        "schema": SCHEMA,
        "last_observation": None,
        "last_digest": None,
        "tasks": {},
        "deferred_count": 0,
        "deferred_tasks": {},
    }


def envelope(state):
    return {"state": state, "digest": fingerprint(state)}


def unwrap(document):
    require(set(document) == {"digest", "state"})
    state = document["state"]
    require(document["digest"] == fingerprint(state))
    # Legacy v1 envelopes had no deferred rows. Preserve their active tasks;
    # only a later complete inventory can restore previously dropped rows.
    expected = set(initial())
    require(set(state) in (expected, expected - {"deferred_tasks"}))
    require(state["schema"] == SCHEMA)
    require(isinstance(state["tasks"], dict) and len(state["tasks"]) <= MAX_TASKS)
    deferred = state.get("deferred_tasks", {})
    require(isinstance(deferred, dict))
    require(not (set(state["tasks"]) & set(deferred)))
    require(len(state["tasks"]) + len(deferred) <= MAX_ROWS)
    if "deferred_tasks" in state:
        require(state["deferred_count"] == len(deferred))
    return state


def advance(snapshot, ledger, previous, now, limit=10, advisory=None):
    """Local validation and queue advancement; never performs external effects."""
    require(type(limit) is int and 1 <= limit <= MAX_TASKS)
    require(snapshot["schema"] == "dreamco.buddy.repository_recovery.v1")
    require(snapshot["mode"] == "read_only_inventory")
    observed = stamp(snapshot["generated_at"])
    require(now - MAX_AGE <= observed <= now)
    validated_advisory = advisory_rows(advisory)
    receipt_index = {
        (
            row["repository"].casefold(),
            row["run_id"],
            row["head_sha"],
            row["job_id"],
            row["conclusion"],
        ): row
        for row in validated_advisory
    }
    # Bind every input to the observation: replay cannot substitute a changed
    # local lease or advisory ledger under the same timestamp.
    digest = fingerprint([snapshot, ledger, advisory])
    if previous["last_observation"]:
        earlier = stamp(previous["last_observation"])
        require(observed >= earlier)
        if observed == earlier:
            require(digest == previous["last_digest"])
            return previous
    assignments = validate_ledger(ledger)["assignments"]
    active = {
        (a["repository"].casefold(), a["pr"]): a
        for a in assignments
        if a["status"] in ACTIVE and a["pr"] is not None
    }
    inventory = snapshot["failure_inventory"]
    require(inventory["schema"] == "dreamco.buddy.actions_failure_inventory.v1")
    registered = {
        (
            r["repository"].casefold(),
            r["run_id"],
            r["observed_head_sha"],
            r["root_cause_id"],
        )
        for r in inventory["registered_root_causes"]
    }
    require(len(snapshot["repositories"]) <= 100)
    rows = {}
    for repo in snapshot["repositories"]:
        name = repo["name"].casefold()
        prs = repo["pull_requests"]
        require(isinstance(prs, list) and len(prs) <= MAX_ROWS)
        if repo.get("error") or repo.get("open_pr_count") != len(prs):
            continue
        for pr in prs:
            key = (name, pr["number"])
            require(key not in rows)
            rows[key] = (repo, pr)
    require(len(rows) <= MAX_ROWS)
    failures = {}
    advisory_matches = {}
    seen_runs = set()
    for repo in inventory["repositories"]:
        name = repo["repository"].casefold()
        if repo["visibility"] != "public":
            continue
        require(len(repo["runs"]) <= MAX_ROWS)
        for run in repo["runs"]:
            run_key = (name, run["run_id"], run["run_attempt"])
            require(run_key not in seen_runs)
            seen_runs.add(run_key)
            if run["classification"] != "failed":
                continue
            for number in run["matching_open_prs"]:
                key = (name, number)
                if key not in rows or rows[key][1]["head_sha"] != run["head_sha"]:
                    continue
                matching = {
                    cause["root_cause_id"]
                    for cause in run["root_cause_evidence"]
                    if (name, run["run_id"], run["head_sha"], cause["root_cause_id"])
                    in registered
                    and cause["remediation_owner_pr"] == number
                }
                # Never infer a common cause from failure names or historical SHAs.
                groups = matching or {f"run:{run['run_id']}:{run['run_attempt']}"}
                failures.setdefault(key, set()).update(groups)
                # Only exact independently observed failed job identities count.
                # Unconfirmed signatures never become registered root groups,
                # verified repair evidence, or a readiness transition.
                for job in run.get("jobs", []):
                    if job.get("status") != "completed":
                        continue
                    receipt = receipt_index.get(
                        (
                            name,
                            str(run["run_id"]),
                            run["head_sha"],
                            str(job.get("job_id")),
                            job.get("conclusion"),
                        )
                    )
                    if receipt:
                        advisory_matches.setdefault(key, set()).add(
                            receipt["receipt_id"]
                        )
    tasks = {}
    # Retain deferred rows as well as selected rows so a bounded queue does not
    # forget work when an inventory is partial or repeatedly restart.
    previous_rows = {**previous.get("deferred_tasks", {}), **previous["tasks"]}
    for key, (repo, pr) in sorted(rows.items()):
        identity = fingerprint([*key])
        old = previous_rows.get(identity)
        lease = active.get(key)
        head = pr["head_sha"]
        base = pr.get("base_sha")
        current_base = repo.get("default_branch_sha")
        exact = bool(
            isinstance(head, str)
            and SHA.fullmatch(head)
            and isinstance(base, str)
            and SHA.fullmatch(base)
            and base == current_base
            and pr.get("base_branch") == repo.get("default_branch")
            and valid_branch(pr.get("head_branch"))
        )
        lease_exact = bool(
            lease
            and exact
            and lease["head_sha"] == head
            and lease["base_sha"] == base
            and lease["branch"] == pr["head_branch"]
        )
        readiness = pr["readiness"]
        groups = sorted(failures.get(key, set()))
        if readiness == "checks_action_required":
            stage = "owner_workflow_approval"
        elif not exact:
            stage = "refresh_exact_base"
        elif readiness == "checks_completed_successfully_review_required":
            stage = (
                "owner_review"
                if lease_exact
                and lease["status"] == "ready_for_review"
                and not pr["draft"]
                else "verify_review_scope"
            )
        elif readiness == "checks_failing":
            stage = "validate_repair_receipt" if lease_exact else "owner_assign_scope"
            if not groups:
                stage = "collect_failure_evidence"
        elif readiness == "checks_pending":
            stage = "wait_checks"
        else:
            stage = "collect_checks"
        attempts = 0
        due = observed + timedelta(minutes=1)
        if (
            old
            and old["head_sha"] == head
            and old["base_sha"] == base
            and old["stage"] == stage
        ):
            attempts = old["attempts"]
            due = stamp(old["next_check_at"])
            if identity in previous["tasks"] and observed >= due:
                attempts = min(attempts + 1, 10)
                due = observed + timedelta(minutes=min(60, 2**attempts))
        tasks[identity] = {
            "repository": key[0],
            "pr": key[1],
            "head_sha": head,
            "base_sha": base,
            "stage": stage,
            "root_groups": groups,
            "advisory_job_receipts": len(advisory_matches.get(key, set())),
            "attempts": attempts,
            "next_check_at": due.isoformat(),
            "lease_record_validated": lease_exact,
            "provider": lease["provider"] if lease_exact else None,
        }
    # Missing inventory never implies a completed task.
    for identity, old in previous_rows.items():
        if identity not in tasks:
            tasks[identity] = {
                **old,
                "stage": "refresh_inventory",
                "lease_record_validated": False,
                "advisory_job_receipts": 0,
                "provider": None,
            }
            if (
                old["stage"] == "refresh_inventory"
                and identity in previous["tasks"]
                and observed >= stamp(old["next_check_at"])
            ):
                attempts = min(old["attempts"] + 1, 10)
                tasks[identity]["attempts"] = attempts
                tasks[identity]["next_check_at"] = (
                    observed + timedelta(minutes=min(60, 2**attempts))
                ).isoformat()
    # Keep a deterministic bounded queue; report truncation rather than guessing.
    require(len(tasks) <= MAX_ROWS)
    ordered = sorted(tasks, key=lambda k: (tasks[k]["next_check_at"], k))
    return {
        "schema": SCHEMA,
        "last_observation": observed.isoformat(),
        "last_digest": digest,
        "tasks": {k: tasks[k] for k in ordered[:limit]},
        "deferred_count": max(0, len(tasks) - limit),
        "deferred_tasks": {k: tasks[k] for k in ordered[limit:]},
    }


def summary(state):
    return {
        "schema": SCHEMA,
        "mode": "local_queue_validation",
        "observed_at": state["last_observation"],
        "queued_tasks": len(state["tasks"]),
        "deferred_tasks": state["deferred_count"],
        "stage_counts": dict(Counter(t["stage"] for t in state["tasks"].values())),
        "matched_advisory_job_receipts": sum(
            t.get("advisory_job_receipts", 0) for t in state["tasks"].values()
        ),
        "advisory_authority": "metadata_only_not_repair_proof",
        "execution_authorized": False,
        "merge_authorized": False,
        "takeover_ready": False,
        "source_authority": "local_inventory_not_independently_authenticated",
    }


def atomic_write(destination, value):
    serialized = json.dumps(value, indent=2, sort_keys=True)
    require(len(serialized.encode("utf-8")) <= MAX_INVENTORY_BYTES)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=destination.parent, delete=False
    ) as handle:
        temp = Path(handle.name)
        try:
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temp, destination)
        finally:
            temp.unlink(missing_ok=True)


def read_inventory(path):
    with path.open("rb") as source:
        raw = source.read(MAX_INVENTORY_BYTES + 1)
    require(len(raw) <= MAX_INVENTORY_BYTES)
    return json.loads(raw, object_pairs_hook=unique_keys)


def main():
    import fcntl

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument(
        "--advisory-receipts",
        type=Path,
        help="Optional locally restored metadata-only receipt ledger",
    )
    parser.add_argument("--lab-receipt", type=Path, help="Local-only lab search")
    parser.add_argument("--lab-revision")
    parser.add_argument(
        "--lab-digest", help="Canonical JSON SHA-256, pinned independently"
    )
    parser.add_argument("--lab-authorized", action="store_true")
    parser.add_argument("--lab-kind")
    parser.add_argument("--lab-status")
    args = parser.parse_args()
    if args.lab_receipt:
        from scripts.local_lab_receipts import inspect, read_receipt

        if args.inventory or args.ledger or args.state or args.advisory_receipts:
            parser.error("lab mode is local search only; do not mix with queue state")
        try:
            result = inspect(
                read_receipt(args.lab_receipt),
                args.lab_revision,
                args.lab_digest,
                args.lab_authorized,
                args.lab_kind,
                args.lab_status,
            )
        except (OSError, ValueError, KeyError, TypeError, UnicodeError):
            parser.error("local lab receipt unavailable or invalid")
        print(json.dumps(result, sort_keys=True))
        return
    if not all((args.inventory, args.ledger, args.state)):
        parser.error("--inventory, --ledger and --state are required for queue mode")
    if any(
        (
            args.lab_revision,
            args.lab_digest,
            args.lab_authorized,
            args.lab_kind,
            args.lab_status,
        )
    ):
        parser.error("lab options require --lab-receipt")
    args.state.parent.mkdir(parents=True, exist_ok=True)
    with args.state.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = (
            unwrap(read_inventory(args.state)) if args.state.exists() else initial()
        )
        state = advance(
            read_inventory(args.inventory),
            load_json(args.ledger),
            previous,
            datetime.now(UTC),
            MAX_TASKS,
            advisory=(
                read_advisory(args.advisory_receipts)
                if args.advisory_receipts
                else None
            ),
        )
        atomic_write(args.state, envelope(state))
    print(json.dumps(summary(state), sort_keys=True))


if __name__ == "__main__":
    main()
