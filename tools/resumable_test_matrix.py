#!/usr/bin/env python3
"""Run a deterministic 256-shard test matrix with resumable, evidence-backed retries."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys, time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SLOT_COUNT = 256
PHASES = ("initial", "regression_retest")
TEST_SUFFIXES = (".test.js", ".test.mjs", ".test.cjs", ".test.ts", ".test.tsx",
                 ".spec.js", ".spec.mjs", ".spec.cjs", ".spec.ts", ".spec.tsx")

def discover_tests(root: Path = ROOT) -> list[dict[str, str]]:
    test_root = root / "tests"
    rows = []
    if not test_root.is_dir():
        return rows
    for path in sorted(test_root.rglob("*")):
        if not path.is_file() or any(part in {"__pycache__", "fixtures", "snapshots"} for part in path.parts):
            continue
        name = path.name
        is_python = name.startswith("test_") and path.suffix == ".py"
        is_node = any(name.endswith(suffix) for suffix in TEST_SUFFIXES)
        if not (is_python or is_node):
            continue
        rows.append({"path": path.relative_to(root).as_posix(),
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "kind": "python" if is_python else "node"})
    return rows

def assign_shards(tests: list[dict[str, str]], slot_count: int = SLOT_COUNT) -> dict[int, list[dict[str, str]]]:
    if slot_count < 1:
        raise ValueError("slot_count must be positive")
    shards = {slot: [] for slot in range(slot_count)}
    for item in tests:
        slot = int(hashlib.sha256(item["path"].encode()).hexdigest()[:8], 16) % slot_count
        shards[slot].append(item)
    # Ensure every slot receives work when the inventory is large enough.
    for empty in [slot for slot, items in shards.items() if not items]:
        donor = max(shards, key=lambda slot: (len(shards[slot]), -slot))
        if len(shards[donor]) <= 1:
            break
        moved = max(shards[donor], key=lambda item: item["path"])
        shards[donor].remove(moved)
        shards[empty].append(moved)
    for items in shards.values():
        items.sort(key=lambda item: item["path"])
    return shards

def build_test_command(item: dict[str, str]) -> list[str]:
    if item["kind"] == "python":
        return [sys.executable, "-m", "pytest", "-q", item["path"]]
    if item["kind"] == "node":
        return ["node", "--import", "tsx", "--test", item["path"]]
    raise ValueError(f"unsupported test kind for {item['path']}")

def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)

def _load_state(path: Path | None, slot: int) -> dict[str, Any]:
    if path is None or not path.is_file():
        state = {"schema": "dreamco.resumable_test_state.v1", "slot": slot,
                 "completed": {}, "blocked": {}, "attempts": {}, "history": []}
    else:
        state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("schema") != "dreamco.resumable_test_state.v1" or state.get("slot") != slot:
        raise ValueError("checkpoint schema or shard identity does not match this runner")
    if not isinstance(state.get("completed"), dict) or not isinstance(state.get("attempts"), dict):
        raise ValueError("checkpoint completed/attempts fields must be objects")
    state.setdefault("blocked", {})
    state.setdefault("history", [])
    current_commit = os.environ.get("GITHUB_SHA", "")
    if current_commit and state.get("commit_sha") not in (None, current_commit):
        # A new repository commit invalidates prior pass/fail decisions so changed
        # implementation code receives a fresh full regression pass.
        state["completed"] = {}
        state["blocked"] = {}
        state["attempts"] = {}
    if current_commit:
        state["commit_sha"] = current_commit
    return state

def _key(item: dict[str, str], phase: str) -> str:
    return f"{phase}:{item['path']}:{item['sha256']}"

def run_shard(slot: int, state_in: Path | None, state_out: Path, report_path: Path,
              budget_seconds: int = 20700, attempts_per_phase: int = 2,
              root: Path = ROOT) -> dict[str, Any]:
    if not 0 <= slot < SLOT_COUNT:
        raise ValueError(f"slot must be between 0 and {SLOT_COUNT - 1}")
    if budget_seconds < 1 or attempts_per_phase < 1:
        raise ValueError("budget and attempts must be positive")
    tests = discover_tests(root)
    assigned = assign_shards(tests)[slot]
    state = _load_state(state_in, slot)
    state.setdefault("blocked", {})
    state["plan_sha256"] = hashlib.sha256(
        json.dumps(assigned, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    started = time.monotonic()
    deadline = started + budget_seconds
    executed = newly_passed = 0
    timed_out = False
    failures = []
    logs_dir = report_path.parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    for phase in PHASES:
        for item in assigned:
            key = _key(item, phase)
            if state["completed"].get(key) is True or key in state["blocked"]:
                continue
            if phase == "regression_retest" and state["completed"].get(_key(item, "initial")) is not True:
                state["blocked"][key] = "initial phase has not passed; resolve its failure first"
                continue
            phase_passed = False
            for attempt in range(1, attempts_per_phase + 1):
                remaining = deadline - time.monotonic()
                if remaining <= 1:
                    timed_out = True
                    break
                try:
                    result = subprocess.run(
                        build_test_command(item), cwd=root, capture_output=True, text=True,
                        timeout=max(1, int(remaining)),
                        env={**os.environ, "CI": "true", "DREAMCO_TEST_MODE": "1",
                             "DREAMCO_NETWORK": "off", "DREAMCO_EXTERNAL_WRITES": "forbidden"},
                    )
                    return_code, stdout, stderr, error = result.returncode, result.stdout[-20000:], result.stderr[-20000:], None
                except subprocess.TimeoutExpired as exc:
                    return_code = 124
                    stdout = (exc.stdout or b"").decode(errors="replace")[-20000:] if isinstance(exc.stdout, bytes) else str(exc.stdout or "")[-20000:]
                    stderr = (exc.stderr or b"").decode(errors="replace")[-20000:] if isinstance(exc.stderr, bytes) else str(exc.stderr or "")[-20000:]
                    error, timed_out = "test exceeded remaining runner time budget", True
                executed += 1
                state["attempts"][key] = int(state["attempts"].get(key, 0)) + 1
                record = {"phase": phase, "path": item["path"], "sha256": item["sha256"],
                          "attempt": attempt, "return_code": return_code, "stdout": stdout,
                          "stderr": stderr, "error": error, "recorded_at": int(time.time())}
                state["history"] = (state.get("history", []) + [record])[-100:]
                _atomic_json(logs_dir / f"{hashlib.sha256(key.encode()).hexdigest()[:16]}-{attempt}.json", record)
                if return_code == 0:
                    state["completed"][key] = True
                    newly_passed += 1
                    phase_passed = True
                    break
                state["completed"].pop(key, None)
                failures.append({"phase": phase, "path": item["path"],
                                 "attempt": attempt, "return_code": return_code, "error": error})
                _atomic_json(state_out, state)
                if timed_out:
                    break
            # A persistent failure is held for diagnosis, not blindly retried in
            # every automatic continuation. A new commit clears this block.
            if not phase_passed and not timed_out:
                state["blocked"][key] = "failed after the configured attempts; requires diagnosis or a code change"
                _atomic_json(state_out, state)
            if timed_out:
                break
        _atomic_json(state_out, state)
        if timed_out:
            break

    pending = [{"phase": phase, "path": item["path"], "sha256": item["sha256"]}
               for phase in PHASES for item in assigned
               if state["completed"].get(_key(item, phase)) is not True]
    try:
        continuation_depth = int(os.environ.get("BUDDY_CONTINUATION_DEPTH", "0"))
    except ValueError:
        continuation_depth = 0
    report = {
        "schema": "dreamco.resumable_test_report.v1", "slot": slot, "slot_count": SLOT_COUNT,
        "continuation_depth": continuation_depth, "tests_discovered": len(tests),
        "tests_assigned": len(assigned), "executions_this_run": executed,
        "newly_passed_this_run": newly_passed, "pending_work": bool(pending),
        "timed_out_or_budget_exhausted": timed_out, "pending": pending,
        "failures_this_run": failures, "all_phases": list(PHASES),
        "state_file": state_out.name,
        "truth_boundary": "A test is complete only after a zero exit code. Failed tests remain pending for a later workflow continuation.",
    }
    state["last_report"] = {key: report[key] for key in
        ("tests_discovered", "tests_assigned", "executions_this_run", "newly_passed_this_run",
         "pending_work", "timed_out_or_budget_exhausted")}
    _atomic_json(state_out, state)
    _atomic_json(report_path, report)
    return report

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slot", type=int, required=True)
    parser.add_argument("--state-in", type=Path)
    parser.add_argument("--state-out", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--budget-seconds", type=int, default=20700)
    parser.add_argument("--attempts-per-phase", type=int, default=2)
    args = parser.parse_args()
    report = run_shard(args.slot, args.state_in, args.state_out, args.report,
                       args.budget_seconds, args.attempts_per_phase)
    print(json.dumps({key: report[key] for key in
        ("slot", "tests_discovered", "tests_assigned", "executions_this_run",
         "newly_passed_this_run", "pending_work", "timed_out_or_budget_exhausted")}, sort_keys=True))
    return 2 if report["timed_out_or_budget_exhausted"] else (1 if report["pending_work"] else 0)

if __name__ == "__main__":
    raise SystemExit(main())
