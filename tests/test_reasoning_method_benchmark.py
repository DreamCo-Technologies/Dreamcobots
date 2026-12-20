"""Matched deterministic fixtures for comparing reasoning orchestrators.

These fixtures test adapter control flow, not the quality of a production model.
"""
from collections import deque

from buddy_os.intelligence.reasoning_benchmark import BenchmarkCase, ReasoningBenchmark
from buddy_os.intelligence.reasoning_method_adapters import (
    DirectAdapter, ModelResponse, PlanAndSolveAdapter, ReasoningBudget,
)


class CharacterCounter:
    def count(self, text):
        return len(text)


class FixtureBackend:
    def __init__(self, responses):
        self.responses = deque(responses)

    def generate(self, prompt, *, instruction, max_output_tokens, temperature, seed=None):
        return self.responses.popleft()


CASES = (
    BenchmarkCase("arith-add", "arithmetic", "2 + 2", "4"),
    BenchmarkCase("arith-multiply", "arithmetic", "3 * 3", "9"),
)


def test_direct_and_plan_solve_are_compared_on_identical_holdout_fixtures():
    direct_outputs = {
        "2 + 2": [ModelResponse("4")],
        "3 * 3": [ModelResponse("9")],
    }
    plan_outputs = {
        "2 + 2": [ModelResponse("add operands"), ModelResponse("4")],
        "3 * 3": [ModelResponse("multiply operands"), ModelResponse("9")],
    }
    budget = ReasoningBudget(32, 0, 2)

    direct = ReasoningBenchmark(CASES).run(
        "direct",
        lambda prompt: DirectAdapter().run(
            prompt, backend=FixtureBackend(direct_outputs[prompt]),
            tokenizer=CharacterCounter(), budget=budget,
        ).answer,
    )
    plan_solve = ReasoningBenchmark(CASES).run(
        "plan_and_solve",
        lambda prompt: PlanAndSolveAdapter().run(
            prompt, backend=FixtureBackend(plan_outputs[prompt]),
            tokenizer=CharacterCounter(), budget=budget,
        ).answer,
    )

    assert [row.case_id for row in direct] == [row.case_id for row in plan_solve]
    assert ReasoningBenchmark.accuracy(direct) == 1.0
    assert ReasoningBenchmark.accuracy(plan_solve) == 1.0
    assert all(row.error is None for row in direct + plan_solve)
