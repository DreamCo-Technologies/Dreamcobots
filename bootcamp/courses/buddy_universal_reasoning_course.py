#!/usr/bin/env python3
"""DREAMCO-RSN-201 governed 24-tactic reasoning curriculum.

This module builds curriculum and quarantined candidate datasets. It does not
train weights, expose private chain-of-thought, or certify model mastery.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

COURSE = {
    "course_id": "DREAMCO-RSN-201",
    "title": "The Universal Reasoning Mastery Curriculum",
    "owner": "DreamCo Technologies",
    "license": "Proprietary - DreamCo Technologies",
    "version": "2.1.0",
    "truth_boundary": "Curriculum validation is not model mastery or weight-training evidence.",
}


@dataclass(frozen=True)
class Tactic:
    module_id: str
    family: str
    name: str
    target_tier: str
    rationale_token_budget: int
    deterministic_zero_rationale: bool
    selection_rule: str
    procedure: tuple[str, ...]
    lab_prompt: str
    verification: str


# Budgets cap explicit, user-visible rationale/trace summaries, not hidden internal computation.
TACTICS: tuple[Tactic, ...] = (
    Tactic(
        "RSN-01",
        "Reflex & Compression",
        "Zero-Thought Direct Reflex",
        "45m",
        0,
        True,
        "Deterministic transform with a complete input/output contract.",
        (
            "Parse the contract",
            "Apply the deterministic transform",
            "Validate exact output",
        ),
        "Implement parse_env(raw: str) -> dict[str, str]; ignore blank and # comment lines; split each assignment at its first '='.",
        "Correct parsing of whitespace, comments, and values containing '='.",
    ),
    Tactic(
        "RSN-02",
        "Reflex & Compression",
        "Compressed Chain-of-Draft",
        "350m",
        64,
        False,
        "Small algorithmic task where compact invariant notes are sufficient.",
        (
            "Name invariant",
            "Choose algorithm",
            "State complexity",
            "Verify boundary cases",
        ),
        "Implement has_pair_sum for a sorted integer list in O(n) time and O(1) extra space.",
        "Sorted input, duplicates, empty input, and no-solution cases.",
    ),
    Tactic(
        "RSN-03",
        "Reflex & Compression",
        "Skeleton-of-Thought",
        "350m",
        96,
        False,
        "Multi-part implementation benefits from interfaces and contracts before bodies.",
        (
            "Define interfaces",
            "Assign contracts",
            "Fill independent components",
            "Integrate and test",
        ),
        "Design a slug normalizer with explicit helper contracts before implementing it.",
        "Punctuation, repeated separators, Unicode policy, and empty output.",
    ),
    Tactic(
        "RSN-04",
        "Formal & Deductive",
        "Deductive Syllogistic Logic",
        "350m",
        128,
        False,
        "Conclusion follows from explicit axioms and valid inference rules.",
        (
            "List premises",
            "Select inference rule",
            "Derive conclusion",
            "Check validity",
        ),
        "Implement propositional implication P -> Q and explain the false case.",
        "Truth table covers all four boolean combinations.",
    ),
    Tactic(
        "RSN-05",
        "Formal & Deductive",
        "Inductive Pattern Generalization",
        "350m",
        128,
        False,
        "Examples suggest a general rule that must be tested beyond observed samples.",
        ("Inspect examples", "Form conjecture", "Test unseen cases", "State limits"),
        "Infer and implement a closed form for the sum of the first n odd numbers.",
        "Zero, negative input policy, and larger n.",
    ),
    Tactic(
        "RSN-06",
        "Formal & Deductive",
        "Abductive Inference",
        "1b",
        192,
        False,
        "Incomplete observations require ranked explanations, not certainty.",
        (
            "Separate observations",
            "Generate hypotheses",
            "Rank explanatory coverage",
            "Identify discriminating evidence",
        ),
        "Given an incomplete service log, rank plausible causes and propose the cheapest discriminating check.",
        "No unsupported certainty; hypotheses explain all stated observations.",
    ),
    Tactic(
        "RSN-07",
        "Formal & Deductive",
        "Mathematical & Symbolic Induction",
        "1b",
        256,
        False,
        "A universal statement requires a base case and a valid inductive transition.",
        (
            "Define proposition",
            "Prove base case",
            "Assume P(k)",
            "Derive P(k+1)",
            "Check domain",
        ),
        "Prove by induction that the sum of the first n odd positive integers is n squared.",
        "Base case and algebraic transition are both explicit and valid.",
    ),
    Tactic(
        "RSN-08",
        "Formal & Deductive",
        "Constraint Satisfaction",
        "1b",
        256,
        False,
        "Hard constraints dominate preferences and can prune impossible states.",
        (
            "Model variables",
            "Encode constraints",
            "Propagate",
            "Branch on constrained variable",
            "Verify assignment",
        ),
        "Validate a schedule of half-open time intervals, allowing adjacent intervals but rejecting overlaps.",
        "Boundary adjacency, equal endpoints, and invalid intervals.",
    ),
    Tactic(
        "RSN-09",
        "Causal & Probabilistic",
        "Causal Graph & Root-Cause Bisection",
        "1b",
        256,
        False,
        "Failure evidence supports a causal dependency graph and isolation experiment.",
        (
            "Map dependencies",
            "Locate earliest failing node",
            "Design bisection",
            "Verify root cause",
        ),
        "Given a failing dependency chain, design a root-cause bisection plan and distinguish symptom from cause.",
        "Every causal claim has evidence or is marked as a hypothesis.",
    ),
    Tactic(
        "RSN-10",
        "Causal & Probabilistic",
        "Counterfactual Simulation",
        "1b",
        256,
        False,
        "A controlled intervention can test whether a variable changes the outcome.",
        (
            "Record baseline",
            "Intervene on one variable",
            "Compare outcomes",
            "Check confounders",
        ),
        "Evaluate whether removing a deployment change would plausibly prevent a regression using a controlled counterfactual.",
        "Intervention is distinguished from observational correlation.",
    ),
    Tactic(
        "RSN-11",
        "Causal & Probabilistic",
        "Bayesian Belief Updating",
        "1b",
        192,
        False,
        "Evidence has explicit likelihoods and priors suitable for posterior updating.",
        (
            "Set prior",
            "Specify likelihood",
            "Normalize posterior",
            "Report sensitivity",
        ),
        "Compute a posterior probability from prior, sensitivity, and false-positive rate.",
        "Probability bounds, zero denominator, and interpretation are checked.",
    ),
    Tactic(
        "RSN-12",
        "Causal & Probabilistic",
        "First-Principles Deconstruction",
        "1b",
        256,
        False,
        "Legacy assumptions can be replaced by constraints from fundamentals.",
        (
            "List assumptions",
            "Reduce to primitives",
            "Derive hard limits",
            "Rebuild minimal design",
        ),
        "Analyze a memory-bound data pipeline from bytes, throughput, and storage constraints before choosing abstractions.",
        "Units are consistent and assumptions are explicit.",
    ),
    Tactic(
        "RSN-13",
        "Search & Planning",
        "Working Backwards",
        "350m",
        128,
        False,
        "Target state and output schema are known; prerequisites can be derived in reverse.",
        (
            "Define goal state",
            "Derive preconditions",
            "Reverse transitions",
            "Verify forward execution",
        ),
        "Plan a workflow backwards from a required validated JSON artifact.",
        "Every prerequisite is necessary and the forward plan reaches the goal.",
    ),
    Tactic(
        "RSN-14",
        "Search & Planning",
        "Hierarchical Task Network",
        "1b",
        256,
        False,
        "A compound objective decomposes into typed atomic subtasks and dependencies.",
        (
            "Decompose goal",
            "Define task contracts",
            "Build DAG",
            "Schedule parallel work",
            "Join and verify",
        ),
        "Decompose an end-to-end feature into atomic engineering tasks with dependencies and acceptance tests.",
        "DAG is acyclic; all dependencies and final acceptance criteria are covered.",
    ),
    Tactic(
        "RSN-15",
        "Search & Planning",
        "Tree-of-Thought Branch & Prune",
        "1b",
        384,
        False,
        "A small number of materially different solution branches merit comparison.",
        (
            "Generate bounded branches",
            "Score correctness and cost",
            "Prune dominated branches",
            "Verify selected branch",
        ),
        "Compare greedy and dynamic-programming approaches for a stated optimization problem; select based on constraints.",
        "Branch scores use stated criteria and pruning is justified.",
    ),
    Tactic(
        "RSN-16",
        "Search & Planning",
        "Monte Carlo / Lookahead Rollout",
        "1b",
        384,
        False,
        "Sequential decisions have uncertain downstream consequences worth sampling.",
        (
            "Define state and actions",
            "Set rollout horizon",
            "Sample outcomes",
            "Estimate uncertainty",
            "Choose robust action",
        ),
        "Design a bounded lookahead evaluation for a multi-step resource allocation decision.",
        "Random seed, horizon, reward, and uncertainty are recorded.",
    ),
    Tactic(
        "RSN-17",
        "Adversarial & Verification",
        "Self-Verification & Backtracking",
        "1b",
        256,
        False,
        "A candidate can be checked against invariants and edge cases before acceptance.",
        (
            "Draft candidate",
            "Derive invariants",
            "Run edge checks",
            "Backtrack on failure",
            "Re-run verification",
        ),
        "Review a function for empty, singleton, duplicate, and boundary inputs; repair any failing invariant.",
        "Tests are independent of the implementation and include edge cases.",
    ),
    Tactic(
        "RSN-18",
        "Adversarial & Verification",
        "Red-Team / Adversarial Falsification",
        "1b",
        256,
        False,
        "Security or correctness invariants require deliberate attempts to falsify them.",
        (
            "State threat model",
            "Identify attack surfaces",
            "Construct safe test cases",
            "Attempt invariant violation",
            "Report remediation",
        ),
        "Threat-model a path-joining API and propose tests for traversal, symlinks, and platform edge cases.",
        "Testing remains sandboxed and does not target real systems.",
    ),
    Tactic(
        "RSN-19",
        "Adversarial & Verification",
        "Dialectical Thesis-Antithesis-Synthesis",
        "1b",
        320,
        False,
        "Two legitimate design objectives conflict and require explicit trade-off synthesis.",
        (
            "State thesis",
            "State strongest antithesis",
            "Compare evidence",
            "Synthesize conditional design",
        ),
        "Compare speed-first and memory-first cache designs, then recommend a workload-dependent hybrid.",
        "Both sides are represented fairly; trade-offs are measurable.",
    ),
    Tactic(
        "RSN-20",
        "Creative & Cross-Domain",
        "Analogical & Structural Mapping",
        "350m",
        128,
        False,
        "A known structure is isomorphic to an unfamiliar domain problem.",
        (
            "Identify source structure",
            "Map entities and relations",
            "Transfer invariants",
            "Check mismatch",
        ),
        "Map a rate-limiting problem to a token-bucket model and identify where the analogy breaks.",
        "Mappings are explicit and domain-specific differences are acknowledged.",
    ),
    Tactic(
        "RSN-21",
        "Creative & Cross-Domain",
        "Lateral Thinking & Assumption Reversal",
        "350m",
        128,
        False,
        "A default assumption may be the source of cost or complexity.",
        (
            "Name default assumption",
            "Invert one assumption",
            "Generate alternative",
            "Evaluate feasibility",
        ),
        "Reconsider a push-based synchronization system as offline-first pull and compare failure modes.",
        "Alternative preserves required guarantees or documents trade-offs.",
    ),
    Tactic(
        "RSN-22",
        "Creative & Cross-Domain",
        "Spatial, Temporal & Dimensional Check",
        "350m",
        128,
        False,
        "Correctness depends on units, coordinate frames, time ordering, or dimensions.",
        (
            "List dimensions and units",
            "Check conversions",
            "Validate bounds",
            "Check ordering",
        ),
        "Audit a time-series transform for timezone, unit, coordinate, and matrix-dimension errors.",
        "Dimensional consistency and boundary conditions are verified.",
    ),
    Tactic(
        "RSN-23",
        "Strategic & Meta-AI",
        "Game-Theoretic & Multi-Agent Nash",
        "1b",
        256,
        False,
        "Multiple agents have strategic incentives and coupled payoffs.",
        (
            "Define agents and actions",
            "Specify payoffs",
            "Find dominated strategies",
            "Analyze equilibrium",
            "Check welfare",
        ),
        "Allocate a limited compute budget among agents using max-min fairness and explain incentive effects.",
        "Allocation respects total budget, demand caps, and stated fairness objective.",
    ),
    Tactic(
        "RSN-24",
        "Strategic & Meta-AI",
        "Meta-Reasoning & Sandbox Self-Critique",
        "1b",
        320,
        False,
        "Task classification can select the cheapest sufficient tactic; external verification is available.",
        (
            "Classify task and risk",
            "Select minimal sufficient tactic",
            "Run independent verifier",
            "Repair from bounded diagnostics",
            "Record outcome",
        ),
        "Choose a reasoning tactic for a task using determinism, complexity, risk, and available verification; explain fallback conditions.",
        "Selection is calibrated against outcomes, not a hard-coded complexity guess.",
    ),
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def validate_taxonomy(tactics: tuple[Tactic, ...] = TACTICS) -> None:
    expected = {f"RSN-{i:02d}" for i in range(1, 25)}
    ids = [t.module_id for t in tactics]
    if set(ids) != expected or len(ids) != 24:
        raise ValueError(
            "taxonomy must contain each RSN-01 through RSN-24 exactly once"
        )
    if any(t.target_tier not in {"45m", "350m", "1b"} for t in tactics):
        raise ValueError("unsupported model tier")
    if any(t.rationale_token_budget < 0 for t in tactics):
        raise ValueError("token budgets cannot be negative")
    if len({t.name for t in tactics}) != 24:
        raise ValueError("tactic names must be unique")


def build_course(
    curriculum_path: Path, sft_path: Path, grpo_path: Path
) -> dict[str, Any]:
    validate_taxonomy()
    modules = [asdict(t) for t in TACTICS]
    for module in modules:
        module["procedure"] = list(module["procedure"])
        module["module_sha256"] = sha256_bytes(canonical_json(module).encode())
    manifest_payload = {**COURSE, "modules": modules}
    manifest_payload["manifest_sha256"] = sha256_bytes(
        canonical_json(manifest_payload).encode()
    )
    manifest_payload["generated_at_utc"] = datetime.now(timezone.utc).isoformat()

    # Two clean-room prompt/target pairs per tactic: tactic selection and tactic application.
    sft_rows: list[dict[str, Any]] = []
    grpo_rows: list[dict[str, Any]] = []
    for tactic in TACTICS:
        for variant, prompt, target in (
            (
                "selection",
                f"Select the least expensive sufficient tactic for this task: {tactic.lab_prompt}",
                f"{tactic.module_id}: {tactic.name}. Selection rule: {tactic.selection_rule}",
            ),
            (
                "application",
                tactic.lab_prompt,
                "Apply the tactic using this concise procedure: "
                + "; ".join(tactic.procedure)
                + ". Verify: "
                + tactic.verification,
            ),
        ):
            sft_rows.append(
                {
                    "course_id": COURSE["course_id"],
                    "module_id": tactic.module_id,
                    "family": tactic.family,
                    "target_tier": tactic.target_tier,
                    "rationale_token_budget": tactic.rationale_token_budget,
                    "example_type": variant,
                    "prompt": prompt,
                    "target": target,
                    "source": "dreamco_authored_curriculum",
                    "eligible_for_training": False,
                }
            )
        grpo_rows.append(
            {
                "task_id": f"dreamco-rsn-201-{tactic.module_id.lower()}",
                "course_id": COURSE["course_id"],
                "module_id": tactic.module_id,
                "family": tactic.family,
                "target_tier": tactic.target_tier,
                "rationale_token_budget": tactic.rationale_token_budget,
                "prompt": tactic.lab_prompt,
                "test_suite": "# Owner-authored independent verifier required before signed-manifest admission.\n",
                "verification_spec": tactic.verification,
                "eligible_for_training": False,
                "status": "candidate_requires_owner_authored_test_suite",
            }
        )

    for path in (curriculum_path, sft_path, grpo_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    curriculum_path.write_text(
        json.dumps(manifest_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    sft_path.write_text(
        "".join(canonical_json(row) + "\n" for row in sft_rows), encoding="utf-8"
    )
    grpo_path.write_text(
        "".join(canonical_json(row) + "\n" for row in grpo_rows), encoding="utf-8"
    )
    return {
        "course_id": COURSE["course_id"],
        "tactics": len(TACTICS),
        "families": len({t.family for t in TACTICS}),
        "sft_examples": len(sft_rows),
        "grpo_candidates": len(grpo_rows),
        "training_eligible": False,
        "manifest_sha256": manifest_payload["manifest_sha256"],
    }


def validate_generated_files(
    curriculum_path: Path, sft_path: Path, grpo_path: Path
) -> dict[str, Any]:
    curriculum = json.loads(curriculum_path.read_text(encoding="utf-8"))
    sft_rows = [
        json.loads(line)
        for line in sft_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    grpo_rows = [
        json.loads(line)
        for line in grpo_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ids = [m["module_id"] for m in curriculum["modules"]]
    if len(ids) != 24 or len(set(ids)) != 24:
        raise ValueError("generated curriculum has duplicate or missing tactic IDs")
    if len(sft_rows) != 48 or len(grpo_rows) != 24:
        raise ValueError("generated dataset cardinality mismatch")
    if any(
        row.get("eligible_for_training") is not False for row in sft_rows + grpo_rows
    ):
        raise ValueError("generated rows must remain quarantined until authorization")
    if any("holdout" in row.get("prompt", "").lower() for row in sft_rows):
        raise ValueError("holdout material must not enter SFT prompts")
    return {
        "curriculum_valid": True,
        "sft_rows": len(sft_rows),
        "grpo_candidates": len(grpo_rows),
        "all_quarantined": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build DREAMCO-RSN-201 curriculum and quarantined datasets"
    )
    parser.add_argument(
        "--curriculum-out",
        default="bootcamp/curricula/buddy_universal_reasoning_24.json",
    )
    parser.add_argument(
        "--sft-out", default="data/bootcamp/universal_reasoning_sft.jsonl"
    )
    parser.add_argument(
        "--grpo-out", default="arena/prompts/universal_reasoning_grpo.jsonl"
    )
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    paths = Path(args.curriculum_out), Path(args.sft_out), Path(args.grpo_out)
    result: dict[str, Any] = {"build": build_course(*paths)}
    if args.validate:
        result["validation"] = validate_generated_files(*paths)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
