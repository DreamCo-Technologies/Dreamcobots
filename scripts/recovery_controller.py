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
MAX_AGE = timedelta(hours=2)
MAX_TASKS = 100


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
    }


def envelope(state):
    return {"state": state, "digest": fingerprint(state)}


def unwrap(document):
    require(set(document) == {"digest", "state"})
    state = document["state"]
    require(document["digest"] == fingerprint(state))
    require(set(state) == set(initial()) and state["schema"] == SCHEMA)
    require(isinstance(state["tasks"], dict) and len(state["tasks"]) <= MAX_TASKS)
    return state


def advance(snapshot, ledger, previous, now, limit=10):
    """Local validation and queue advancement; never performs external effects."""
    require(type(limit) is int and 1 <= limit <= MAX_TASKS)
    require(snapshot["schema"] == "dreamco.buddy.repository_recovery.v1")
    require(snapshot["mode"] == "read_only_inventory")
    observed = stamp(snapshot["generated_at"])
    require(now - MAX_AGE <= observed <= now)
    digest = fingerprint(snapshot)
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
    tasks = {}
    for key, (repo, pr) in sorted(rows.items()):
        identity = fingerprint([*key])
        old = previous["tasks"].get(identity)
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
        if old and old["head_sha"] == head and old["stage"] == stage:
            attempts = old["attempts"]
            due = stamp(old["next_check_at"])
            if observed >= due:
                attempts = min(attempts + 1, 10)
                due = observed + timedelta(minutes=min(60, 2**attempts))
        tasks[identity] = {
            "repository": key[0],
            "pr": key[1],
            "head_sha": head,
            "base_sha": base,
            "stage": stage,
            "root_groups": groups,
            "attempts": attempts,
            "next_check_at": due.isoformat(),
            "lease_record_validated": lease_exact,
            "provider": lease["provider"] if lease_exact else None,
        }
    # Missing inventory never implies a completed task.
    for identity, old in previous["tasks"].items():
        if identity not in tasks:
            tasks[identity] = {
                **old,
                "stage": "refresh_inventory",
                "lease_record_validated": False,
            }
    # Keep a deterministic bounded queue; report truncation rather than guessing.
    require(len(tasks) <= MAX_ROWS)
    ordered = sorted(tasks, key=lambda k: (tasks[k]["next_check_at"], k))
    return {
        "schema": SCHEMA,
        "last_observation": observed.isoformat(),
        "last_digest": digest,
        "tasks": {k: tasks[k] for k in ordered[:limit]},
        "deferred_count": max(0, len(tasks) - limit),
    }


def summary(state):
    return {
        "schema": SCHEMA,
        "mode": "local_queue_validation",
        "observed_at": state["last_observation"],
        "queued_tasks": len(state["tasks"]),
        "deferred_tasks": state["deferred_count"],
        "stage_counts": dict(Counter(t["stage"] for t in state["tasks"].values())),
        "execution_authorized": False,
        "merge_authorized": False,
        "takeover_ready": False,
        "source_authority": "local_inventory_not_independently_authenticated",
    }


def atomic_write(destination, value):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=destination.parent, delete=False
    ) as handle:
        temp = Path(handle.name)
        try:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temp, destination)
        finally:
            temp.unlink(missing_ok=True)


def read_inventory(path):
    with path.open("rb") as source:
        raw = source.read(8_000_001)
    require(len(raw) <= 8_000_000)
    return json.loads(raw, object_pairs_hook=unique_keys)


def main():
    import fcntl

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    args.state.parent.mkdir(parents=True, exist_ok=True)
    with args.state.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = unwrap(load_json(args.state)) if args.state.exists() else initial()
        state = advance(
            read_inventory(args.inventory),
            load_json(args.ledger),
            previous,
            datetime.now(UTC),
            MAX_TASKS,
        )
        atomic_write(args.state, envelope(state))
    print(json.dumps(summary(state), sort_keys=True))


if __name__ == "__main__":
    main()
