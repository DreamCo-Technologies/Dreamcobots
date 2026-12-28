"""Runnable, bounded inference-time reasoning adapters for Buddy.

These adapters orchestrate an injected model backend. They do not claim to
implement hidden model cognition, train weights, or provide independent truth.
A verifier must be independent of the model response and appropriate to the task.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Callable, Protocol, Sequence


class TokenCounter(Protocol):
    def count(self, text: str) -> int: ...


class GenerationBackend(Protocol):
    def generate(
        self,
        prompt: str,
        *,
        instruction: str,
        max_output_tokens: int,
        temperature: float,
        seed: int | None = None,
    ) -> "ModelResponse": ...


@dataclass(frozen=True)
class ModelResponse:
    answer: str
    rationale_summary: str = ""


@dataclass(frozen=True)
class ReasoningBudget:
    max_output_tokens: int
    rationale_token_budget: int
    max_model_calls: int = 1

    def __post_init__(self) -> None:
        if self.max_output_tokens < 1:
            raise ValueError("max_output_tokens must be positive")
        if self.rationale_token_budget < 0:
            raise ValueError("rationale_token_budget cannot be negative")
        if self.max_model_calls < 1:
            raise ValueError("max_model_calls must be positive")


@dataclass(frozen=True)
class MethodResult:
    method: str
    answer: str | None
    rationale_summary: str
    model_calls: int
    rationale_tokens: int
    verified: bool | None
    status: str
    candidates: tuple[str, ...] = ()


Verifier = Callable[[str], bool]


def _checked_response(
    response: ModelResponse,
    *,
    method: str,
    budget: ReasoningBudget,
    tokenizer: TokenCounter,
    calls: int,
) -> MethodResult:
    if not isinstance(response, ModelResponse):
        raise TypeError("backend must return ModelResponse")
    if not response.answer.strip():
        raise ValueError("backend returned an empty answer")
    rationale_tokens = tokenizer.count(response.rationale_summary)
    if rationale_tokens > budget.rationale_token_budget:
        raise ValueError(
            f"rationale budget exceeded: {rationale_tokens} > "
            f"{budget.rationale_token_budget}"
        )
    answer_tokens = tokenizer.count(response.answer)
    if answer_tokens > budget.max_output_tokens:
        raise ValueError(
            f"output budget exceeded: {answer_tokens} > {budget.max_output_tokens}"
        )
    return MethodResult(
        method=method,
        answer=response.answer,
        rationale_summary=response.rationale_summary,
        model_calls=calls,
        rationale_tokens=rationale_tokens,
        verified=None,
        status="generated_unverified",
        candidates=(response.answer,),
    )


class DirectAdapter:
    """Single-pass answer with no rationale-summary allowance."""

    name = "direct"

    def run(
        self, prompt: str, *, backend: GenerationBackend,
        tokenizer: TokenCounter, budget: ReasoningBudget,
        verifier: Verifier | None = None,
    ) -> MethodResult:
        if budget.max_model_calls < 1:
            raise ValueError("direct adapter requires one model call")
        response = backend.generate(
            prompt, instruction="Answer directly. Do not provide hidden reasoning. "
            "Return only the requested answer.",
            max_output_tokens=budget.max_output_tokens, temperature=0.0,
        )
        result = _checked_response(
            response, method=self.name, budget=budget,
            tokenizer=tokenizer, calls=1,
        )
        return _verify(result, verifier)


class PlanAndSolveAdapter:
    """Two-pass decomposition: compact plan, then answer against the plan."""

    name = "plan_and_solve"

    def run(
        self, prompt: str, *, backend: GenerationBackend,
        tokenizer: TokenCounter, budget: ReasoningBudget,
        verifier: Verifier | None = None,
    ) -> MethodResult:
        if budget.max_model_calls < 2:
            raise ValueError("plan_and_solve requires max_model_calls >= 2")
        plan = backend.generate(
            prompt, instruction="Return a concise task plan only. Do not expose "
            "private chain-of-thought; list actionable steps and constraints.",
            max_output_tokens=min(96, budget.max_output_tokens),
            temperature=0.0,
        )
        _checked_response(
            plan, method=self.name, budget=ReasoningBudget(
                min(96, budget.max_output_tokens), budget.rationale_token_budget, 1
            ), tokenizer=tokenizer, calls=1,
        )
        if not plan.answer.strip():
            raise ValueError("planner returned an empty plan")
        response = backend.generate(
            prompt + "\n\nValidated task outline:\n" + plan.answer,
            instruction="Solve the original task using the outline. Return the "
            "answer and at most a concise verification summary.",
            max_output_tokens=budget.max_output_tokens,
            temperature=0.0,
        )
        result = _checked_response(
            response, method=self.name, budget=budget,
            tokenizer=tokenizer, calls=2,
        )
        return _verify(result, verifier)


class SelfConsistencyAdapter:
    """Independent samples with deterministic majority aggregation."""

    name = "self_consistency"

    def __init__(self, samples: int = 5) -> None:
        if samples < 2:
            raise ValueError("self-consistency requires at least two samples")
        self.samples = samples

    def run(
        self, prompt: str, *, backend: GenerationBackend,
        tokenizer: TokenCounter, budget: ReasoningBudget,
        verifier: Verifier | None = None,
    ) -> MethodResult:
        if budget.max_model_calls < self.samples:
            raise ValueError("max_model_calls is smaller than sample count")
        answers: list[str] = []
        for seed in range(self.samples):
            response = backend.generate(
                prompt, instruction="Solve independently. Return only the final "
                "answer and no hidden reasoning.",
                max_output_tokens=budget.max_output_tokens,
                temperature=0.7, seed=seed,
            )
            checked = _checked_response(
                response, method=self.name, budget=budget,
                tokenizer=tokenizer, calls=seed + 1,
            )
            answers.append(checked.answer.strip())
        counts = Counter(answers)
        ranked = counts.most_common()
        if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
            return MethodResult(
                self.name, None, "", self.samples, 0, None,
                "unresolved_tie", tuple(answers),
            )
        winner = ranked[0][0]
        result = MethodResult(
            self.name, winner, "", self.samples, 0, None,
            "aggregated_unverified", tuple(answers),
        )
        return _verify(result, verifier)


class SelfRefineAdapter:
    """Draft, critique, and bounded revision; critique is not ground truth."""

    name = "self_refine"

    def run(
        self, prompt: str, *, backend: GenerationBackend,
        tokenizer: TokenCounter, budget: ReasoningBudget,
        verifier: Verifier | None = None,
    ) -> MethodResult:
        if budget.max_model_calls < 3:
            raise ValueError("self_refine requires max_model_calls >= 3")
        draft = backend.generate(
            prompt, instruction="Produce a candidate answer. Keep it concise.",
            max_output_tokens=budget.max_output_tokens, temperature=0.0,
        )
        _checked_response(
            draft, method=self.name, budget=budget,
            tokenizer=tokenizer, calls=1,
        )
        critique = backend.generate(
            prompt + "\n\nCandidate answer:\n" + draft.answer,
            instruction="Critique the candidate for factual, logical, and "
            "instruction-following errors. Return actionable defects only.",
            max_output_tokens=min(96, budget.max_output_tokens),
            temperature=0.0,
        )
        _checked_response(
            critique, method=self.name, budget=ReasoningBudget(
                min(96, budget.max_output_tokens), budget.rationale_token_budget, 1
            ), tokenizer=tokenizer, calls=2,
        )
        revised = backend.generate(
            prompt + "\n\nCandidate:\n" + draft.answer
            + "\n\nCritique:\n" + critique.answer,
            instruction="Revise only where the critique identifies a real defect. "
            "Return the final answer and a short verification summary.",
            max_output_tokens=budget.max_output_tokens, temperature=0.0,
        )
        result = _checked_response(
            revised, method=self.name, budget=budget,
            tokenizer=tokenizer, calls=3,
        )
        return _verify(result, verifier)


class BoundedSearchAdapter:
    """Generate bounded alternatives, then select only via an external verifier."""

    name = "bounded_search"

    def __init__(self, branches: int = 4) -> None:
        if branches < 2:
            raise ValueError("bounded search requires at least two branches")
        self.branches = branches

    def run(
        self, prompt: str, *, backend: GenerationBackend,
        tokenizer: TokenCounter, budget: ReasoningBudget,
        verifier: Verifier | None = None,
    ) -> MethodResult:
        if budget.max_model_calls < self.branches:
            raise ValueError("max_model_calls is smaller than branch count")
        if verifier is None:
            raise ValueError("bounded search requires an independent verifier")
        candidates: list[str] = []
        for seed in range(self.branches):
            response = backend.generate(
                prompt, instruction="Explore one materially different solution "
                "candidate. Return only the candidate answer.",
                max_output_tokens=budget.max_output_tokens,
                temperature=0.7, seed=seed,
            )
            checked = _checked_response(
                response, method=self.name, budget=budget,
                tokenizer=tokenizer, calls=seed + 1,
            )
            if checked.answer not in candidates:
                candidates.append(checked.answer)
        accepted = [candidate for candidate in candidates if verifier(candidate)]
        if not accepted:
            return MethodResult(
                self.name, None, "", self.branches, 0, False,
                "no_candidate_verified", tuple(candidates),
            )
        selected = min(accepted, key=lambda value: (tokenizer.count(value), value))
        return MethodResult(
            self.name, selected, "", self.branches, 0, True,
            "verified_by_external_oracle", tuple(candidates),
        )


class VerificationFirstAdapter:
    """Generate one answer and require an independent verifier before acceptance."""

    name = "verification_first"

    def run(
        self, prompt: str, *, backend: GenerationBackend,
        tokenizer: TokenCounter, budget: ReasoningBudget,
        verifier: Verifier | None = None,
    ) -> MethodResult:
        if verifier is None:
            raise ValueError("verification_first requires an independent verifier")
        response = backend.generate(
            prompt, instruction="Return a concise candidate answer. Do not claim "
            "verification or certainty.",
            max_output_tokens=budget.max_output_tokens,
            temperature=0.0,
        )
        result = _checked_response(
            response, method=self.name, budget=budget,
            tokenizer=tokenizer, calls=1,
        )
        return _verify(result, verifier)


def _verify(result: MethodResult, verifier: Verifier | None) -> MethodResult:
    if verifier is None or result.answer is None:
        return result
    passed = bool(verifier(result.answer))
    return MethodResult(
        result.method, result.answer, result.rationale_summary,
        result.model_calls, result.rationale_tokens, passed,
        "verified" if passed else "verification_failed", result.candidates,
    )


ADAPTERS = {
    adapter.name: adapter
    for adapter in (
        DirectAdapter(),
        PlanAndSolveAdapter(),
        SelfConsistencyAdapter(),
        SelfRefineAdapter(),
        BoundedSearchAdapter(),
        VerificationFirstAdapter(),
    )
}


def adapter_status() -> dict[str, str]:
    """Return implementation status; these are orchestration adapters, not LLM proofs."""
    return {
        "direct": "reference_adapter",
        "plan_and_solve": "reference_adapter",
        "self_consistency": "reference_adapter",
        "self_refine": "reference_adapter",
        "bounded_search": "reference_adapter",
        "verification_first": "reference_adapter",
        "react": "not_implemented_requires_governed_tool_executor",
        "tree_of_thought": "not_implemented_requires_stateful_search_and_evaluator",
        "graph_of_thought": "not_implemented_requires_graph_state_and_merger",
        "mcts": "not_implemented_requires_transition_model_and_reward_oracle",
        "formal_solver": "not_implemented_requires_domain_solver_integration",
        "multi_agent_debate": "not_implemented_requires_independent_agent_provenance",
    }


# Explicit RSN-201 integration map. Unmapped modules remain catalogued but do
# not silently fall back to an unrelated strategy.
TACTIC_ADAPTERS = {
    "RSN-01": "direct",
    "RSN-02": "direct",
    "RSN-03": "plan_and_solve",
    "RSN-13": "plan_and_solve",
    "RSN-15": "bounded_search",
    "RSN-16": "self_consistency",
    "RSN-17": "self_refine",
    "RSN-18": "verification_first",
    "RSN-24": "verification_first",
}


def tactic_adapter_status() -> dict[str, str]:
    """Expose the strongest implemented status for all 24 curriculum tactics."""
    from bootcamp.courses.buddy_universal_reasoning_course import TACTICS

    status: dict[str, str] = {}
    for tactic in TACTICS:
        adapter_name = TACTIC_ADAPTERS.get(tactic.module_id)
        if adapter_name is None:
            status[tactic.module_id] = "catalogued_no_runtime_adapter"
        else:
            status[tactic.module_id] = f"reference_adapter:{adapter_name}"
    return status


class UnsupportedReasoningTactic(ValueError):
    """Raised when a catalogued tactic has no runtime adapter yet."""


def execute_tactic(
    tactic_id: str,
    prompt: str,
    *,
    backend: GenerationBackend,
    tokenizer: TokenCounter,
    budget: ReasoningBudget,
    verifier: Verifier | None = None,
) -> MethodResult:
    """Execute only an explicitly mapped RSN-201 tactic; never guess a fallback."""
    adapter_name = TACTIC_ADAPTERS.get(tactic_id)
    if adapter_name is None:
        raise UnsupportedReasoningTactic(
            f"{tactic_id} is catalogued but has no runtime adapter"
        )
    adapter = ADAPTERS[adapter_name]
    return adapter.run(
        prompt, backend=backend, tokenizer=tokenizer,
        budget=budget, verifier=verifier,
    )
