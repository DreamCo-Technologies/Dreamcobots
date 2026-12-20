# DREAMCO-RSN-201 — Universal Reasoning Mastery Curriculum

## Purpose

DREAMCO-RSN-201 defines 24 task-scoped reasoning tactics across seven families. It supersedes the six-module DREAMCO-RSN-101 course as the expanded curriculum taxonomy while preserving the earlier course identifier and records for historical traceability.

## Routing and token budgets

Each tactic declares a target model tier (\`45m\`, \`350m\`, or \`1b\`) and a budget for explicit, user-visible rationale or verification summaries. These are routing targets, not guarantees about hidden model computation or universal tokenizer-equivalent limits. RSN-01 requests no rationale for deterministic transforms. The router should select the least expensive capable model and escalate only when measured confidence, task risk, or verifier failure justifies it.

The course does not require models to reveal private chain-of-thought. Training targets should contain concise conclusions, decision summaries, formal proofs where appropriate, executable artifacts, and independently checkable evidence.

## Taxonomy

The curriculum contains RSN-01 through RSN-24, grouped into Reflex & Compression; Formal & Deductive; Causal & Probabilistic; Search & Planning; Adversarial & Verification; Creative & Cross-Domain; and Strategic & Meta-AI.

## Dataset boundaries

The builder emits 48 curriculum SFT examples and 24 GRPO candidate records. These are author-created curriculum seeds, not verified model trajectories. All rows are marked \`eligible_for_training: false\`. GRPO candidates use the Foundry-compatible \`test_suite\` field but deliberately contain no fabricated owner-authored tests. They must receive independent tests, rights/provenance review, deterministic train/validation/holdout assignment, and owner authorization before inclusion in the signed Foundry manifest.

Holdout exams must live in a separate, access-controlled evaluation source. They must never be copied into SFT prompts, GRPO prompts, training splits, or candidate artifacts. A passing reference-code test validates only the reference implementation; it does not demonstrate that Buddy learned a tactic.

## Certification semantics

\`validate_generated_files\` validates taxonomy identity, row counts, JSONL structure, and quarantine flags. It does not issue a mastery certificate. Model mastery requires an actual model/checkpoint identity, held-out tasks, independent graders, repeated evaluation, calibration measurements, and signed evidence bound to exact source and checkpoint hashes.

## Nightly workflow integration

The existing \`.github/workflows/foundry_fast_train.yml\` nightly job generates quarantined self-play candidates and does not update weights. This course does not modify that workflow or claim that a GRPO optimizer exists. Once the missing owner-authored \`test_suite\` records and signed dataset authorization are available, candidates can be admitted through the existing Foundry process. Actual weight updates remain a separate, explicitly authorized GPU workflow.

## Safety and governance

- No external tools or network access are granted by a tactic definition.
- Model tier labels are target routing tiers, not proof that the corresponding model artifacts exist or are trained.
- Reasoning token budgets apply to explicit rationale/trace output and should be measured using the deployed tokenizer.
- No nightly process may promote a checkpoint, merge a PR, or deploy a service.
- Preserve source history and prior course evidence; do not relabel DREAMCO-RSN-101 receipts as RSN-201 mastery.


## External reasoning-method research coverage

RSN-201 is the 24-module teaching taxonomy, not an exhaustive list of every published method. The following research families are mapped into its modules and should be evaluated as distinct variants when the task and implementation permit:

- **Prompting and decomposition:** direct/zero-shot, few-shot, Chain-of-Thought, zero-shot CoT, Self-Ask, Least-to-Most, Plan-and-Solve, Skeleton-of-Thought, Chain-of-Draft, Program-Aided Language Models, Program-of-Thoughts, MathPrompter, Generated Knowledge, Self-Discover, Algorithm-of-Thoughts, Buffer-of-Thoughts, and recursive decomposition.
- **Parallel sampling and search:** Self-Consistency, Best-of-N, majority voting, beam search, guided beam search, Tree-of-Thought, Graph-of-Thought, Monte Carlo Tree Search/UCT, Reasoning via Planning, lookahead rollouts, verifier-guided search, reward-guided decoding, and stepwise aggregation.
- **Reflection and verification:** Self-Verification, Self-Refine, Reflexion, CRITIC/tool-feedback correction, bounded backtracking, execution-guided verification, proof checking, outcome reward models, and process reward models.
- **Tool, retrieval, and agent workflows:** ReAct, Toolformer-style tool selection, API-grounded generation, Plan-and-Execute, ReWOO, Language Agent Tree Search, Voyager-style skill acquisition, retrieval-augmented generation, graph retrieval, and evidence-linked memory reflection.
- **Multi-agent methods:** competitive debate, independent specialist opinions, council/ensemble aggregation, mixture-of-agents, role-specialized review, and verifier/critic separation.
- **Formal and neuro-symbolic methods:** propositional and first-order logic, SAT/SMT, constraint programming, theorem proving, PDDL/classical planning, symbolic algebra, logic programming, program synthesis, and proof-carrying outputs.
- **Domain-specific reasoning:** Bayesian inference, causal graphs/interventions, counterfactuals, abductive diagnosis, temporal and spatial reasoning, geometric constraints, multimodal grounding, analogical transfer, lateral/SCAMPER ideation, minimax, Nash equilibrium, pre-mortem, and second-order effects.

### Keep unlike things in separate test tracks

The following are important to DreamCo, but are not interchangeable prompt-level reasoning tactics:

- **Training and optimization:** SFT, RLHF/PPO, DPO, GRPO, RL with verifiable rewards, process-reward training, and distillation. These change model behavior through training or preference optimization and require separate authorized training evidence.
- **Attention and model architectures:** GQA/MQA/MLA, sliding-window and sparse attention, attention sinks, Mamba/state-space models, DeltaNet, MoE, NoPE, mHC, and other sequence-model designs. These require architecture-level controlled experiments.
- **Memory and retrieval systems:** RAG, vector/lexical retrieval, knowledge graphs, external memory, and Engram-like memory. Evaluate retrieval quality, provenance, freshness, deletion, and downstream answer quality separately.
- **Generative families:** diffusion and autoregressive generation. Evaluate the modality and output constraints they actually support; do not treat them as general-purpose reasoning algorithms.

### Required evaluation status per method

Use independent status fields rather than one green check:

1. `catalogued` — named, sourced, and classified.
2. `specified` — task fit, prerequisites, limits, and evaluation contract are defined.
3. `reference_fixture_tested` — a deterministic reference implementation or fixture tests the method's formal contract.
4. `runtime_adapter_tested` — the real Buddy runtime/model adapter executes the method.
5. `benchmark_tested` — repeated, comparable trials have been run against a baseline.
6. `holdout_verified` — independent unseen tasks confirm the result.
7. `production_verified` — exact runtime, model, tokenizer, policy, and deployment evidence meet the production gate.

A unit test of a taxonomy record is not a method test. A reference algorithm test is not an LLM behavior test. A prompt that requests a method is not proof that the model used it. Never advance a method beyond the strongest evidence actually recorded.

### Fair test protocol

For each eligible method, use the same task fixtures, model/checkpoint, tokenizer, prompt context, tool permissions, and resource ceiling as its baseline. Change one method variable at a time. Run deterministic tasks with exact or tolerance-based oracles; run stochastic methods across recorded seeds and repetitions. Report correctness, pass@k where relevant, calibration/Brier score, confidence intervals, token count, latency, cost, memory, safety violations, tool success, and categorized failures. Preserve failed trials. Keep private holdouts isolated from prompt construction, retrieval, SFT, reward generation, and tuning.

Do not promote a tactic based only on a language-model judge or on its own self-reported confidence. Prefer executable tests, symbolic solvers, independently authored rubrics, and external evidence appropriate to the task.

### Research references

- [A Survey of Frontiers in LLM Reasoning: Inference Scaling, Learning to Reason, and Agentic Systems](https://arxiv.org/abs/2504.09037)
- [Reasoning on a Budget: A Survey of Adaptive and Controllable Test-Time Compute in LLMs](https://arxiv.org/abs/2507.02076)
- [Review of Inference-Time Scaling Strategies: Reasoning, Search and RAG](https://arxiv.org/abs/2510.10787)
- [Multi-Step Reasoning with Large Language Models: A Survey](https://liacs.leidenuniv.nl/~plaata1/papers/3774896.pdf)
- [Neuro-Symbolic Artificial Intelligence: Towards Improving the Reasoning Abilities of Large Language Models](https://www.ijcai.org/proceedings/2025/1195.pdf)
- [Survey on Evaluation of LLM-based Agents](https://arxiv.org/abs/2503.16416)
- [Multimodal Spatial Reasoning in the Large Model Era: A Survey and Benchmarks](https://arxiv.org/abs/2510.25760)
- [A Comprehensive Survey on Learning from Rewards for Large Language Models](https://aclanthology.org/2025.findings-emnlp.970/)


## Reference adapter implementation status

The companion module `buddy_os/intelligence/reasoning_method_adapters.py` provides bounded orchestration adapters over an injected `GenerationBackend` and `TokenCounter`. It never calls a provider directly, grants tools, or claims to control hidden model computation.

| Adapter | Execution contract | Verification |
|---|---|---|
| Direct | One deterministic generation call | Optional independent verifier |
| Plan-and-solve | Separate plan and solve calls | Optional independent verifier |
| Self-consistency | Multiple seeded samples and majority aggregation | Ties remain unresolved; optional independent verifier |
| Self-refine | Draft, critique, and one bounded revision | Optional independent verifier |
| Bounded search | Generate a fixed number of alternatives | Requires an independent verifier; no accepted candidate means unresolved |
| Verification-first | Generate one candidate | Requires an independent verifier before acceptance |

The `TACTIC_ADAPTERS` map connects only the RSN-201 modules that currently have an adapter. All other modules return `catalogued_no_runtime_adapter`; they do not silently route to a different tactic. `adapter_status()` separately names larger research methods that still need tool execution, stateful search, transition/reward oracles, solver integrations, or independent-agent provenance.

### Fixture coverage versus production coverage

`tests/test_reasoning_method_adapters.py` uses fake backends to test call counts, deterministic seeds, tie handling, output and rationale token budgets, verifier requirements, and fail-closed behavior. `tests/test_reasoning_method_benchmark.py` compares direct and plan-and-solve on identical deterministic arithmetic fixtures through the existing benchmark harness.

These are orchestration/reference-fixture tests only. They do not establish live LLM accuracy, real tokenizer performance, model-tier capability, latency/cost, or production readiness. Those require a connected model adapter and separately recorded benchmark runs on the actual 45M, 350M, and 1B checkpoints.
