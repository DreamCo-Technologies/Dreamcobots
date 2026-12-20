"""Contract tests for the injected-backend reasoning adapters.

Fake backends verify orchestration only. They do not claim model-quality results.
"""
from collections import deque

import pytest

from buddy_os.intelligence.reasoning_method_adapters import (
    ADAPTERS,
    BoundedSearchAdapter,
    ModelResponse,
    ReasoningBudget,
    SelfConsistencyAdapter,
    SelfRefineAdapter,
    VerificationFirstAdapter,
    adapter_status,
    tactic_adapter_status,
    execute_tactic,
    UnsupportedReasoningTactic,
)


class CharCounter:
    def count(self, text: str) -> int:
        return len(text)


class FakeBackend:
    def __init__(self, responses):
        self.responses = deque(responses)
        self.calls = []

    def generate(self, prompt, *, instruction, max_output_tokens, temperature, seed=None):
        self.calls.append({
            "prompt": prompt, "instruction": instruction,
            "max_output_tokens": max_output_tokens,
            "temperature": temperature, "seed": seed,
        })
        return self.responses.popleft()


def budget(calls=1, rationale=20):
    return ReasoningBudget(max_output_tokens=100, rationale_token_budget=rationale,
                           max_model_calls=calls)


def test_direct_adapter_uses_one_call_and_external_verifier():
    backend = FakeBackend([ModelResponse("42", "")])
    result = ADAPTERS["direct"].run(
        "six times seven", backend=backend, tokenizer=CharCounter(),
        budget=budget(), verifier=lambda answer: answer == "42",
    )
    assert result.answer == "42"
    assert result.model_calls == 1
    assert result.verified is True
    assert result.status == "verified"


def test_plan_and_solve_uses_two_distinct_passes():
    backend = FakeBackend([ModelResponse("identify inputs; compute", ""),
                           ModelResponse("42", "checked arithmetic")])
    result = ADAPTERS["plan_and_solve"].run(
        "six times seven", backend=backend, tokenizer=CharCounter(),
        budget=budget(calls=2),
    )
    assert result.answer == "42"
    assert result.model_calls == 2
    assert "outline" in backend.calls[1]["prompt"]


def test_self_consistency_majority_vote_and_tie_are_explicit():
    backend = FakeBackend([ModelResponse("A"), ModelResponse("B"),
                           ModelResponse("A")])
    result = SelfConsistencyAdapter(samples=3).run(
        "choose", backend=backend, tokenizer=CharCounter(), budget=budget(calls=3),
    )
    assert result.answer == "A"
    assert result.candidates == ("A", "B", "A")
    assert result.status == "aggregated_unverified"

    tied = FakeBackend([ModelResponse("A"), ModelResponse("B")])
    tie_result = SelfConsistencyAdapter(samples=2).run(
        "choose", backend=tied, tokenizer=CharCounter(), budget=budget(calls=2),
    )
    assert tie_result.answer is None
    assert tie_result.verified is None
    assert tie_result.status == "unresolved_tie"


def test_self_refine_is_bounded_to_three_calls():
    backend = FakeBackend([ModelResponse("draft"), ModelResponse("missing edge case"),
                           ModelResponse("revised", "edge case checked")])
    result = SelfRefineAdapter().run(
        "write function", backend=backend, tokenizer=CharCounter(),
        budget=budget(calls=3),
    )
    assert result.answer == "revised"
    assert result.model_calls == 3
    assert result.status == "generated_unverified"


def test_bounded_search_requires_verifier_and_selects_verified_candidate():
    backend = FakeBackend([ModelResponse("long answer"), ModelResponse("ok"),
                           ModelResponse("bad")])
    result = BoundedSearchAdapter(branches=3).run(
        "solve", backend=backend, tokenizer=CharCounter(), budget=budget(calls=3),
        verifier=lambda answer: answer in {"long answer", "ok"},
    )
    assert result.answer == "ok"
    assert result.verified is True
    assert result.status == "verified_by_external_oracle"


def test_bounded_search_fails_closed_without_verifier():
    backend = FakeBackend([ModelResponse("A"), ModelResponse("B")])
    with pytest.raises(ValueError, match="independent verifier"):
        BoundedSearchAdapter(branches=2).run(
            "solve", backend=backend, tokenizer=CharCounter(), budget=budget(calls=2),
        )


def test_verification_first_does_not_accept_unverified_output():
    backend = FakeBackend([ModelResponse("unsafe")])
    result = VerificationFirstAdapter().run(
        "solve", backend=backend, tokenizer=CharCounter(), budget=budget(),
        verifier=lambda answer: answer == "safe",
    )
    assert result.verified is False
    assert result.status == "verification_failed"


def test_token_and_call_budgets_are_enforced():
    backend = FakeBackend([ModelResponse("answer", "this rationale is too long")])
    with pytest.raises(ValueError, match="rationale budget exceeded"):
        ADAPTERS["direct"].run(
            "solve", backend=backend, tokenizer=CharCounter(),
            budget=budget(rationale=2),
        )
    with pytest.raises(ValueError, match="max_model_calls"):
        ADAPTERS["plan_and_solve"].run(
            "solve", backend=FakeBackend([]), tokenizer=CharCounter(), budget=budget(),
        )


def test_adapter_registry_reports_unimplemented_methods_honestly():
    statuses = adapter_status()
    assert set(ADAPTERS) <= set(statuses)
    assert statuses["react"].startswith("not_implemented")
    assert statuses["mcts"].startswith("not_implemented")


def test_rsn201_mapping_is_explicit_and_never_uses_implicit_fallback():
    statuses = tactic_adapter_status()
    assert len(statuses) == 24
    assert statuses["RSN-01"] == "reference_adapter:direct"
    assert statuses["RSN-16"] == "reference_adapter:self_consistency"
    assert statuses["RSN-24"] == "reference_adapter:verification_first"
    assert statuses["RSN-06"] == "catalogued_no_runtime_adapter"


def test_tactic_execution_router_runs_only_explicitly_mapped_methods():
    backend = FakeBackend([ModelResponse("42")])
    result = execute_tactic(
        "RSN-01", "six times seven", backend=backend,
        tokenizer=CharCounter(), budget=budget(),
        verifier=lambda answer: answer == "42",
    )
    assert result.answer == "42"
    assert result.verified is True

    with pytest.raises(UnsupportedReasoningTactic, match="no runtime adapter"):
        execute_tactic(
            "RSN-06", "diagnose", backend=FakeBackend([]),
            tokenizer=CharCounter(), budget=budget(),
        )
