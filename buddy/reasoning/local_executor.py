"""Offline executor for the strategies a program can solve and check exactly.

Each solver reads ``context.evidence["reasoning_inputs"][strategy_id]``. Missing
input fails with ``INPUT_REQUIRED``; other strategies fail with
``NOT_IMPLEMENTED_LOCALLY`` unless a fallback executor is supplied. A pass means
the computation finished and its check held, not that the inputs were true.
"""

from __future__ import annotations

import hashlib
import heapq
import json
import math
import statistics
from collections.abc import Callable
from datetime import datetime
from itertools import product
from typing import Any

from .engine import Executor, ReasoningContext, StepReceipt
from .registry import LOCALLY_IMPLEMENTED, StrategySpec

MAX_ITEMS = 5_000
MAX_SEARCH = 200_000
Solution = tuple[bool, str, dict[str, Any]]


def _number(value: Any, *, low: float = -math.inf, high: float = math.inf) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("a number is required")
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError("a number is out of range")
    return value


def _items(value: Any, kind: type = list, *, empty: bool = False) -> Any:
    if (
        not isinstance(value, kind)
        or len(value) > MAX_ITEMS
        or (not value and not empty)
    ):
        raise ValueError("a bounded, non-empty collection is required")
    return value


def _logic(data: dict[str, Any]) -> Solution:
    """RS-005: check that premises entail a conclusion by truth table."""
    premises, conclusion = _items(data["premises"]), data["conclusion"]
    names: set[str] = set()

    def collect(node: Any, depth: int = 0) -> None:
        if depth > 50:
            raise ValueError("formula is too deep")
        if isinstance(node, str):
            names.add(node)
            return
        arity = {"not": 1, "and": 2, "or": 2, "implies": 2, "iff": 2}
        if (
            not isinstance(node, list)
            or not node
            or arity.get(node[0]) != len(node) - 1
        ):
            raise ValueError("formula is malformed")
        for child in node[1:]:
            collect(child, depth + 1)

    for formula in [*premises, conclusion]:
        collect(formula)
    if len(names) > 14:
        raise ValueError("at most 14 propositions are supported")

    def holds(node: Any, world: dict[str, bool]) -> bool:
        if isinstance(node, str):
            return world[node]
        values = [holds(child, world) for child in node[1:]]
        return {
            "not": lambda: not values[0],
            "and": lambda: values[0] and values[1],
            "or": lambda: values[0] or values[1],
            "implies": lambda: not values[0] or values[1],
            "iff": lambda: values[0] == values[1],
        }[node[0]]()

    ordered, consistent = sorted(names), False
    for values in product((True, False), repeat=len(ordered)):
        world = dict(zip(ordered, values, strict=True))
        if all(holds(p, world) for p in premises):
            consistent = True
            if not holds(conclusion, world):
                return (
                    False,
                    "The conclusion does not follow.",
                    {"counterexample": world},
                )
    if not consistent:
        return (
            False,
            "The premises contradict each other.",
            {"premises_consistent": False},
        )
    return True, "The conclusion follows from the premises.", {"propositions": ordered}


def _sequence(data: dict[str, Any]) -> Solution:
    """RS-014: order events and check required before/after pairs."""
    times = {
        str(e["id"]): datetime.fromisoformat(e["at"]) for e in _items(data["events"])
    }
    if len(times) != len(data["events"]) or any(
        t.tzinfo is None for t in times.values()
    ):
        raise ValueError("events need unique IDs and time zones")
    wrong = [p for p in data.get("before", []) if times[p[0]] >= times[p[1]]]
    order = sorted(times, key=lambda name: (times[name], name))
    return (
        not wrong,
        f"Ordered {len(order)} events; {len(wrong)} out of order.",
        {"order": order, "violations": wrong},
    )


def _topological(edges: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    waiting = {node: set(deps) for node, deps in edges.items()}
    for deps in edges.values():
        for dep in deps:
            waiting.setdefault(dep, set())
    users: dict[str, list[str]] = {node: [] for node in waiting}
    for node, deps in waiting.items():
        for dep in deps:
            users[dep].append(node)
    ready, order = [n for n, d in waiting.items() if not d], []
    heapq.heapify(ready)
    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for user in users[node]:
            waiting[user].discard(node)
            if not waiting[user]:
                heapq.heappush(ready, user)
    return order, sorted(set(waiting) - set(order))


def _dependencies(data: dict[str, Any]) -> Solution:
    """RS-015: find a safe order, or the items stuck behind a cycle."""
    order, stuck = _topological(_items(data["depends_on"], dict))
    text = (
        f"{len(stuck)} items are blocked by a cycle."
        if stuck
        else "A safe order exists."
    )
    return not stuck, text, {"order": order, "blocked": stuck}


def _bayes(data: dict[str, Any]) -> Solution:
    """RS-021: update a probability from likelihoods, assuming independent evidence."""
    prior = _number(data["prior"], low=0, high=1)
    yes, no = prior, 1 - prior
    for item in _items(data["evidence"]):
        yes *= _number(item["if_true"], low=0, high=1)
        no *= _number(item["if_false"], low=0, high=1)
        total = yes + no
        if total == 0:
            return False, "The evidence is impossible under both cases.", {}
        yes, no = yes / total, no / total
    return (
        True,
        f"Updated probability is {yes:.4f}.",
        {"prior": prior, "posterior": yes, "assumes_independent_evidence": True},
    )


def _risk(data: dict[str, Any]) -> Solution:
    """RS-022: expected loss, checked against a limit when one is given."""
    losses = {
        str(r["name"]): _number(r["probability"], low=0, high=1)
        * _number(r["impact"], low=0)
        for r in _items(data["risks"])
    }
    if len(losses) != len(data["risks"]):
        raise ValueError("risk names must be unique")
    total = math.fsum(losses.values())
    limit = data.get("limit")
    passed = limit is None or total <= _number(limit, low=0)
    return (
        passed,
        f"Expected loss is {total:g}.",
        {
            "expected_loss": total,
            "ranked": sorted(losses, key=lambda n: (-losses[n], n)),
            "limit": limit,
        },
    )


def _constraints(data: dict[str, Any]) -> Solution:
    """RS-023: backtracking search for values that satisfy every rule."""
    domains = _items(data["variables"], dict)
    rules = _items(data["constraints"], empty=True)
    tests: dict[str, Callable[[Any, Any], bool]] = {
        "==": lambda a, b: a == b,
        "!=": lambda a, b: a != b,
        "<": lambda a, b: a < b,
        "<=": lambda a, b: a <= b,
    }
    if len(domains) > 100 or any(
        r[1] not in tests or r[0] not in domains or r[2] not in domains for r in rules
    ):
        raise ValueError("rules must be [variable, operator, variable]")
    names = sorted(domains, key=lambda n: (len(domains[n]), n))
    chosen: dict[str, Any] = {}
    visited = 0

    def search(index: int) -> bool:
        nonlocal visited
        if index == len(names):
            return True
        for value in domains[names[index]]:
            visited += 1
            if visited > MAX_SEARCH:
                raise ValueError("the search limit was reached")
            chosen[names[index]] = value
            if all(
                tests[op](chosen[a], chosen[b])
                for a, op, b in rules
                if a in chosen and b in chosen
            ) and search(index + 1):
                return True
            del chosen[names[index]]
        return False

    found = search(0)
    return (
        found,
        "Every rule is satisfied." if found else "No solution exists.",
        {"assignment": dict(chosen)},
    )


def _optimize(data: dict[str, Any]) -> Solution:
    """RS-024: exact best integer answer inside small bounds."""
    bounds, goal = _items(data["bounds"], dict), _items(data["maximize"], dict)
    limits = _items(data.get("limits", []), empty=True)
    names = sorted(bounds)
    if set(goal) - set(names) or any(set(rule["use"]) - set(names) for rule in limits):
        raise ValueError("every variable needs bounds")
    ranges = []
    for name in names:
        low, high = bounds[name]
        if type(low) is not int or type(high) is not int or low > high:
            raise ValueError("bounds must be whole numbers")
        ranges.append(range(low, high + 1))
    if math.prod(high.stop - high.start for high in ranges) > MAX_SEARCH:
        raise ValueError("the search space is too large")
    best: tuple[float, dict[str, int]] | None = None
    for values in product(*ranges):
        point = dict(zip(names, values, strict=True))
        if all(
            math.fsum(_number(c) * point[n] for n, c in rule["use"].items())
            <= _number(rule["at_most"])
            for rule in limits
        ):
            score = math.fsum(_number(c) * point[n] for n, c in goal.items())
            if best is None or score > best[0]:
                best = (score, point)
    if best is None:
        return False, "No allowed answer exists.", {}
    return (
        True,
        f"The best value is {best[0]:g}.",
        {"value": best[0], "solution": best[1]},
    )


def _units(data: dict[str, Any]) -> Solution:
    """RS-027: both sides of an equation must have the same units."""

    def combine(terms: Any) -> dict[str, float]:
        total: dict[str, float] = {}
        for term in _items(terms):
            for unit, power in term.items():
                total[unit] = total.get(unit, 0) + _number(power)
        return {unit: power for unit, power in sorted(total.items()) if power}

    left, right = combine(data["left"]), combine(data["right"])
    return (
        left == right,
        "Units match." if left == right else "Units do not match.",
        {"left": left, "right": right},
    )


def _path(data: dict[str, Any]) -> Solution:
    """RS-029: shortest path over non-negative costs."""
    graph: dict[str, list[tuple[str, float]]] = {}
    for source, target, cost in _items(data["edges"]):
        graph.setdefault(source, []).append((target, _number(cost, low=0)))
    start, goal = data["start"], data["goal"]
    queue: list[tuple[float, str, list[str]]] = [(0, start, [start])]
    done: set[str] = set()
    while queue:
        cost, node, path = heapq.heappop(queue)
        if node == goal:
            return (
                True,
                f"The shortest path costs {cost:g}.",
                {"path": path, "cost": cost},
            )
        if node in done:
            continue
        done.add(node)
        for target, extra in graph.get(node, []):
            if target not in done:
                heapq.heappush(queue, (cost + extra, target, [*path, target]))
    return False, "No path exists.", {"reached": sorted(done)}


def _critical_path(data: dict[str, Any]) -> Solution:
    """RS-043: earliest finish and the tasks that cannot slip."""
    tasks = _items(data["tasks"], dict)
    order, stuck = _topological({n: t.get("after", []) for n, t in tasks.items()})
    if stuck or set(order) != set(tasks):
        return (
            False,
            "The plan has a cycle or a missing task.",
            {"blocked": stuck, "missing": sorted(set(order) - set(tasks))},
        )
    finish: dict[str, float] = {}
    via: dict[str, str | None] = {}
    for name in order:
        before = tasks[name].get("after", [])
        via[name] = max(before, key=lambda n: (finish[n], n)) if before else None
        begin = finish[via[name]] if before else 0
        finish[name] = begin + _number(tasks[name]["duration"], low=0)
    node: str | None = max(finish, key=lambda n: (finish[n], n))
    length, path = finish[node], []
    while node is not None:
        path.append(node)
        node = via[node]
    return (
        True,
        f"The plan takes {length:g}.",
        {"critical_path": path[::-1], "duration": length, "finish": finish},
    )


def _triage(data: dict[str, Any]) -> Solution:
    """RS-046: rank by impact times urgency, divided by effort."""
    scores = {
        str(i["id"]): _number(i["impact"], low=0)
        * _number(i["urgency"], low=0)
        / _number(i["effort"], low=1e-9)
        for i in _items(data["items"])
    }
    if len(scores) != len(data["items"]):
        raise ValueError("item IDs must be unique")
    ranked = sorted(scores, key=lambda n: (-scores[n], n))
    return True, f"First is {ranked[0]}.", {"ranked": ranked, "scores": scores}


def _budget(data: dict[str, Any]) -> Solution:
    """RS-047: planned use must fit every quota."""
    quotas, planned = _items(data["quotas"], dict), _items(data["planned"], dict)
    over = {
        name: amount - _number(quotas.get(name, 0), low=0)
        for name, amount in planned.items()
        if _number(amount, low=0) > quotas.get(name, 0)
    }
    return (
        not over,
        "The plan fits." if not over else "The plan is over budget.",
        {"over_by": over},
    )


def _pareto(data: dict[str, Any]) -> Solution:
    """RS-049: smallest group of causes that reaches the target share."""
    values = {n: _number(v, low=0) for n, v in _items(data["values"], dict).items()}
    share, total = (
        _number(data.get("share", 0.8), low=0, high=1),
        math.fsum(values.values()),
    )
    if total == 0:
        return False, "Every value is zero.", {}
    picked, running = [], 0.0
    for name in sorted(values, key=lambda n: (-values[n], n)):
        if running >= share * total:
            break
        picked.append(name)
        running += values[name]
    return (
        True,
        f"{len(picked)} of {len(values)} causes cover {running / total:.0%}.",
        {"selected": picked, "covered": running / total},
    )


def _complete(data: dict[str, Any]) -> Solution:
    """RS-061: every required item must be present."""
    missing = sorted(
        set(_items(data["required"])) - set(_items(data["provided"], empty=True))
    )
    return (
        not missing,
        f"{len(missing)} required items are missing.",
        {"missing": missing},
    )


def _contradictions(data: dict[str, Any]) -> Solution:
    """RS-064: one subject and property cannot have two values."""
    seen: dict[tuple[str, str], dict[str, list[str]]] = {}
    for claim in _items(data["claims"]):
        values = seen.setdefault((str(claim["subject"]), str(claim["property"])), {})
        values.setdefault(json.dumps(claim["value"], sort_keys=True), []).append(
            str(claim.get("source", "unspecified"))
        )
    clashes = [
        {"subject": s, "property": p, "values": v}
        for (s, p), v in seen.items()
        if len(v) > 1
    ]
    return (
        not clashes,
        f"Found {len(clashes)} contradictions.",
        {"contradictions": clashes},
    )


def _loop(data: dict[str, Any]) -> Solution:
    """RS-066: detect a repeating tail in a list of steps."""
    steps = [json.dumps(s, sort_keys=True) for s in _items(data["steps"])]
    repeats = data.get("repeats", 3)
    if type(repeats) is not int or repeats < 2:
        raise ValueError("repeats must be a whole number of at least 2")
    for size in range(1, len(steps) // repeats + 1):
        if steps[-size * repeats :] == steps[-size:] * repeats:
            return (
                False,
                f"The last {size} steps repeated {repeats} times.",
                {"period": size},
            )
    return True, "No repeating loop was found.", {"period": None}


def _envelope(data: dict[str, Any]) -> Solution:
    """RS-080: every limited reading must exist and stay inside its limits."""
    readings, bad = _items(data["readings"], dict, empty=True), []
    for name, (low, high) in _items(data["limits"], dict).items():
        if _number(low) > _number(high):
            raise ValueError("a limit is reversed")
        if name not in readings or not low <= _number(readings[name]) <= high:
            bad.append(name)
    return (
        not bad,
        f"{len(bad)} readings are missing or unsafe.",
        {"violations": sorted(bad)},
    )


def _contamination(data: dict[str, Any]) -> Solution:
    """RS-086: exact overlap, ignoring case and spacing, between train and test text."""

    def prints(rows: Any) -> set[str]:
        return {
            hashlib.sha256(" ".join(str(r).casefold().split()).encode()).hexdigest()
            for r in _items(rows)
        }

    shared = prints(data["train"]) & prints(data["test"])
    return (
        not shared,
        f"{len(shared)} test items also appear in training.",
        {"overlap": len(shared), "detects": "exact matches only"},
    )


def _deterministic(data: dict[str, Any]) -> Solution:
    """RS-087: repeated runs must give identical results."""
    runs = _items(data["outputs"])
    if len(runs) < 2:
        raise ValueError("at least two runs are required")
    digests = [
        hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest() for r in runs
    ]
    same = len(set(digests)) == 1
    return (
        same,
        "Every run matched." if same else "Runs differed.",
        {"digests": digests},
    )


def _outliers(data: dict[str, Any]) -> Solution:
    """RS-088: robust outliers by median absolute deviation. Finding some is not a failure."""
    values = [_number(v) for v in _items(data["values"])]
    if len(values) < 3:
        raise ValueError("at least three values are required")
    middle = statistics.median(values)
    spread = statistics.median(abs(v - middle) for v in values)
    found = [
        i
        for i, v in enumerate(values)
        if (abs(v - middle) * 0.6745 > 3.5 * spread if spread else v != middle)
    ]
    return True, f"Found {len(found)} outliers.", {"indexes": found, "median": middle}


def _least_privilege(data: dict[str, Any]) -> Solution:
    """RS-092: nothing may be granted beyond what the task needs."""
    granted, needed = (
        set(_items(data["granted"], empty=True)),
        set(_items(data["needed"])),
    )
    extra, missing = sorted(granted - needed), sorted(needed - granted)
    return (
        not extra,
        f"{len(extra)} permissions are not needed.",
        {"remove": extra, "missing": missing},
    )


SOLVERS: dict[str, Callable[[dict[str, Any]], Solution]] = {
    "RS-005": _logic,
    "RS-014": _sequence,
    "RS-015": _dependencies,
    "RS-021": _bayes,
    "RS-022": _risk,
    "RS-023": _constraints,
    "RS-024": _optimize,
    "RS-027": _units,
    "RS-029": _path,
    "RS-043": _critical_path,
    "RS-046": _triage,
    "RS-047": _budget,
    "RS-049": _pareto,
    "RS-061": _complete,
    "RS-064": _contradictions,
    "RS-066": _loop,
    "RS-080": _envelope,
    "RS-086": _contamination,
    "RS-087": _deterministic,
    "RS-088": _outliers,
    "RS-092": _least_privilege,
}
if set(SOLVERS) != LOCALLY_IMPLEMENTED:
    raise RuntimeError("The registry and the local solvers disagree")


def _failed(status: str, summary: str) -> dict[str, Any]:
    return {
        "passed": False,
        "status": status,
        "confidence": 0.0,
        "tokens_used": 0,
        "summary": summary,
        "output": {},
    }


def create_local_executor(fallback: Executor | None = None) -> Executor:
    """Solve what can be computed offline; send everything else to ``fallback``."""

    def execute(
        spec: StrategySpec, context: ReasoningContext, prior: list[StepReceipt]
    ) -> dict[str, Any]:
        solver = SOLVERS.get(spec.strategy_id)
        if solver is None:
            if fallback is not None:
                return fallback(spec, context, prior)
            return _failed(
                "NOT_IMPLEMENTED_LOCALLY", f"{spec.strategy_id} has no local solver."
            )
        inputs = context.evidence.get("reasoning_inputs")
        data = inputs.get(spec.strategy_id) if isinstance(inputs, dict) else None
        if not isinstance(data, dict):
            return _failed(
                "INPUT_REQUIRED", f"{spec.strategy_id} needs structured input."
            )
        try:
            raw = json.dumps(data, sort_keys=True, allow_nan=False).encode()
            passed, summary, output = solver(data)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
            return _failed(
                "INVALID_INPUT", f"{spec.strategy_id} input: {type(exc).__name__}."
            )
        return {
            "passed": passed,
            "status": "VERIFIED" if passed else "CHECK_FAILED",
            "confidence": 1.0,
            "tokens_used": 0,
            "summary": summary,
            "output": {
                **output,
                "evidence_refs": [f"sha256:{hashlib.sha256(raw).hexdigest()}"],
            },
        }

    return execute
