from __future__ import annotations

import pytest

from buddy.reasoning import BuddyReasoningEngine, ReasoningContext, get_strategy
from buddy.reasoning.local_executor import SOLVERS, create_local_executor

# strategy: (input that must pass, expected output, input that must fail its check)
CASES = {
    "RS-005": (
        {"premises": [["implies", "rain", "wet"], "rain"], "conclusion": "wet"},
        {"propositions": ["rain", "wet"]},
        {"premises": [["implies", "rain", "wet"], "wet"], "conclusion": "rain"},
    ),
    "RS-014": (
        {
            "events": [
                {"id": "b", "at": "2026-01-01T06:00:00+00:00"},
                {"id": "a", "at": "2026-01-01T00:30:00-05:00"},
            ],
            "before": [["a", "b"]],
        },
        {"order": ["a", "b"]},
        {
            "events": [
                {"id": "a", "at": "2026-01-02T00:00:00+00:00"},
                {"id": "b", "at": "2026-01-01T00:00:00+00:00"},
            ],
            "before": [["a", "b"]],
        },
    ),
    "RS-015": (
        {"depends_on": {"app": ["db", "auth"], "auth": ["db"]}},
        {"order": ["db", "auth", "app"]},
        {"depends_on": {"a": ["b"], "b": ["a"]}},
    ),
    "RS-021": (
        {"prior": 0.01, "evidence": [{"if_true": 0.9, "if_false": 0.09}]},
        {"posterior": pytest.approx(0.0917431)},
        {"prior": 0.5, "evidence": [{"if_true": 0, "if_false": 0}]},
    ),
    "RS-022": (
        {"risks": [{"name": "x", "probability": 0.1, "impact": 50}], "limit": 5},
        {"expected_loss": 5.0},
        {"risks": [{"name": "x", "probability": 0.5, "impact": 50}], "limit": 5},
    ),
    "RS-023": (
        {"variables": {"a": [1, 2], "b": [1]}, "constraints": [["a", "!=", "b"]]},
        {"assignment": {"a": 2, "b": 1}},
        {"variables": {"a": [1], "b": [1]}, "constraints": [["a", "!=", "b"]]},
    ),
    "RS-024": (
        {
            "bounds": {"x": [0, 5], "y": [0, 5]},
            "maximize": {"x": 3, "y": 2},
            "limits": [{"use": {"x": 2, "y": 1}, "at_most": 7}],
        },
        {"value": 13.0, "solution": {"x": 1, "y": 5}},
        {
            "bounds": {"x": [3, 5]},
            "maximize": {"x": 1},
            "limits": [{"use": {"x": 1}, "at_most": 2}],
        },
    ),
    "RS-027": (
        {"left": [{"m": 1}], "right": [{"m": 1, "s": -1}, {"s": 1}]},
        {"left": {"m": 1}},
        {"left": [{"m": 1}], "right": [{"s": 1}]},
    ),
    "RS-029": (
        {
            "edges": [["a", "b", 5], ["a", "c", 1], ["c", "b", 1]],
            "start": "a",
            "goal": "b",
        },
        {"path": ["a", "c", "b"], "cost": 2},
        {"edges": [["a", "b", 1]], "start": "b", "goal": "a"},
    ),
    "RS-043": (
        {
            "tasks": {
                "design": {"duration": 2},
                "docs": {"duration": 1, "after": ["design"]},
                "build": {"duration": 5, "after": ["design"]},
                "ship": {"duration": 1, "after": ["build", "docs"]},
            }
        },
        {"critical_path": ["design", "build", "ship"], "duration": 8},
        {"tasks": {"a": {"duration": 1, "after": ["missing"]}}},
    ),
    "RS-046": (
        {
            "items": [
                {"id": "slow", "impact": 5, "urgency": 5, "effort": 25},
                {"id": "quick", "impact": 4, "urgency": 5, "effort": 2},
            ]
        },
        {"ranked": ["quick", "slow"]},
        None,
    ),
    "RS-047": (
        {"quotas": {"minutes": 10}, "planned": {"minutes": 10}},
        {"over_by": {}},
        {"quotas": {"minutes": 10}, "planned": {"minutes": 12, "unlisted": 1}},
    ),
    "RS-049": (
        {"values": {"a": 70, "b": 15, "c": 15}},
        {"selected": ["a", "b"], "covered": 0.85},
        {"values": {"a": 0}},
    ),
    "RS-061": (
        {"required": ["test"], "provided": ["test", "docs"]},
        {"missing": []},
        {"required": ["test", "scan"], "provided": ["test"]},
    ),
    "RS-064": (
        {
            "claims": [
                {"subject": "s", "property": "p", "value": 1},
                {"subject": "s", "property": "p", "value": 1},
            ]
        },
        {"contradictions": []},
        {
            "claims": [
                {"subject": "s", "property": "p", "value": 45},
                {"subject": "s", "property": "p", "value": 54},
            ]
        },
    ),
    "RS-066": (
        {"steps": ["a", "b", "a", "c"]},
        {"period": None},
        {"steps": ["x", "a", "b", "a", "b", "a", "b"]},
    ),
    "RS-080": (
        {"limits": {"speed": [0, 5]}, "readings": {"speed": 5}},
        {"violations": []},
        {"limits": {"speed": [0, 5]}, "readings": {}},
    ),
    "RS-086": (
        {"train": ["one"], "test": ["two"]},
        {"overlap": 0},
        {"train": ["The  Cat"], "test": ["the cat"]},
    ),
    "RS-087": (
        {"outputs": [{"a": 1, "b": 2}, {"b": 2, "a": 1}]},
        {},
        {"outputs": [1, 2]},
    ),
    "RS-088": ({"values": [10, 11, 10, 9, 100]}, {"indexes": [4]}, None),
    "RS-092": (
        {"granted": ["read"], "needed": ["read"]},
        {"remove": []},
        {"granted": ["read", "admin"], "needed": ["read"]},
    ),
}


def run(strategy: str, data):
    context = ReasoningContext(
        "t", "o", evidence={"reasoning_inputs": {strategy: data}}
    )
    return create_local_executor()(get_strategy(strategy), context, [])


def test_every_solver_has_a_case():
    assert set(CASES) == set(SOLVERS)


@pytest.mark.parametrize("strategy", sorted(CASES))
def test_solver_gives_the_known_answer(strategy):
    good, expected, _ = CASES[strategy]
    result = run(strategy, good)
    assert result["passed"] is True, result
    for key, value in expected.items():
        assert result["output"][key] == value
    assert result["output"]["evidence_refs"][0].startswith("sha256:")


@pytest.mark.parametrize(
    "strategy", sorted(k for k, v in CASES.items() if v[2] is not None)
)
def test_solver_rejects_a_failing_case(strategy):
    result = run(strategy, CASES[strategy][2])
    assert (result["passed"], result["status"]) == (False, "CHECK_FAILED")


@pytest.mark.parametrize("strategy", sorted(CASES))
def test_missing_or_malformed_input_never_passes(strategy):
    assert run(strategy, None)["status"] == "INPUT_REQUIRED"
    assert run(strategy, {})["status"] == "INVALID_INPUT"


def test_contradictory_premises_do_not_prove_anything():
    result = run("RS-005", {"premises": ["a", ["not", "a"]], "conclusion": "b"})
    assert result["passed"] is False


def test_oversized_searches_stop():
    big = {"bounds": {n: [0, 999] for n in "abc"}, "maximize": {"a": 1}}
    assert run("RS-024", big)["status"] == "INVALID_INPUT"


def test_engine_runs_a_real_pipeline_offline(tmp_path):
    engine = BuddyReasoningEngine(tmp_path / "r.db", executor=create_local_executor())
    chosen = ["RS-015", "RS-043", "RS-061"]
    inputs = {key: CASES[key][0] for key in chosen}
    context = ReasoningContext(
        "plan", "Plan a release", evidence={"reasoning_inputs": inputs}
    )
    receipt = engine.execute(context, chosen)
    assert receipt.status == "PASSED"
    assert engine.verify_receipt_integrity(receipt)


def test_other_strategies_need_a_fallback(tmp_path):
    spec, context = get_strategy("RS-031"), ReasoningContext("t", "o")
    assert (
        create_local_executor()(spec, context, [])["status"]
        == "NOT_IMPLEMENTED_LOCALLY"
    )
    marker = {"passed": False, "status": "FROM_FALLBACK"}
    assert create_local_executor(lambda *a: marker)(spec, context, []) is marker
