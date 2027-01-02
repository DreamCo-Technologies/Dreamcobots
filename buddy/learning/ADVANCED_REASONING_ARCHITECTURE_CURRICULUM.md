# Buddy College of Reasoning & Advanced Architecture Curriculum

## Purpose

This curriculum extends the existing reasoning catalog and routing fabric without duplicating either. It separates five things that must not be conflated:

1. **Reasoning methods** — how Buddy approaches a task.
2. **Attention mechanisms** — how a sequence model allocates context.
3. **Neural architecture families** — how computation and state are organized.
4. **Memory systems** — how information is stored, retrieved, and checked for freshness.
5. **Generative methods** — how candidate outputs or modalities are synthesized.

The machine-readable source of truth is `advanced_reasoning_architecture_curriculum.json`.

## Seven faculties

| Faculty | Methods | Typical use |
|---|---|---|
| Formal & analytical | Deduction, induction, abduction, first principles, root cause, constraints, proof checks | Code, mathematics, diagnosis, policy |
| Creative & divergent | Lateral thinking, SCAMPER, morphology, analogy, design-space exploration | Product design, ideation, alternatives |
| Strategic & game-theoretic | Working backwards, minimax, Nash equilibrium, pre-mortem, second-order effects, OODA | Planning, negotiation, risk |
| Scientific & empirical | Hypothesis tests, counterfactuals, causal inference, falsification, ablation | Research, troubleshooting, experiments |
| Systems & recursive | Tree/Graph of Thoughts, recursive decomposition, dependency analysis, adaptive abstraction | Multi-file engineering and complex workflows |
| Adversarial & verification | Red-team, devil's advocate, completeness, contradiction and independent checks | Reviews, safety, compliance |
| Multi-agent & swarm | Debate, council, mixture-of-agents, specialist handoff | Difficult cross-domain tasks |

## Architecture research matrix

The JSON registry captures every requested research direction:

- GPT-2-style autoregressive baseline
- MiniMax M3 / GQA reference (exact M3 identity still needs confirmation)
- GLM 5.3 and MAP reasoning (research separately until exact references are confirmed)
- Gemma-style sliding-window attention
- Sparse attention and attention sinks
- Gated DeltaNet with a proposed 3:1 experiment
- Mamba-2 with a proposed 4:1 experiment
- NoPE with a proposed one-in-four layer allocation
- MoE with a proposed 869-expert inventory
- Zero-expert / no-expert fallback path
- mHC with four proposed lanes
- Engram memory
- MAP-3 (exact definition/source pending)
- Diffusion-based generation and refinement

**Important:** 3:1, 4:1, one-in-four, 869 experts, and four lanes are experiment requests, not verified canonical specifications. Their meanings must be formally defined before code or training runs. The names “MiniMax M3,” “GLM 5.3,” “MAP reasoning,” and “MAP-3” also require exact paper/model references to avoid inventing architecture details.

## Geometric and map reasoning

Buddy already has a dependency-light geometric kernel at `buddy_os/intelligence/geometric_reasoning.py`, and the reasoning fabric already includes a spatial method. Extend those existing components rather than creating a second geometry engine.

The map-reasoning path should combine:
- coordinate frames, transforms, vectors, distances, angles and spatial relations;
- geometric constraints and topology;
- graph navigation and route-cost reasoning;
- visual/map evidence with source, timestamp, coordinate reference system and confidence;
- uncertainty-aware spatial conclusions and explicit unknowns.

MAP-3 and GLM-related map capabilities remain research candidates until their intended references are confirmed. The existing geometric primitives are not proof of a trained spatial foundation model.

## Meta-router policy

Use a staged, budget-aware router:

1. Build a compact task signature (domain, modality, context length, uncertainty, risk, latency budget).
2. Select a small candidate set from the faculty and architecture registry.
3. Filter candidates by supported capability, memory/compute budget, license and data permissions.
4. Execute one low-cost candidate first where safe; escalate only when uncertainty or verification failure justifies it.
5. Verify with tests, constraints, retrieval evidence or an independent method appropriate to the task.
6. Record outcome, cost, latency, confidence calibration and failure type.
7. Update routing preferences only after sufficient repeated evidence.

Do not run every tactic for every prompt. Direct answers remain the default for easy tasks. Expensive branching, multi-agent debate and diffusion are opt-in escalations based on task need and measured benefit.

## Training and evaluation

Every curriculum example should carry structured metadata:

- faculty and method IDs;
- task domain and difficulty;
- expected output contract and grading rubric;
- authorized source/data provenance;
- selected model tier and architecture profile;
- verifier type and result;
- cost/latency budget;
- failure label and corrected target, when available.

For competitive tactic evaluation, retain chosen/rejected pairs only when an external verifier or rubric supports the preference. Unit tests, sandbox checks and deterministic graders should outrank an ungrounded language-model judge. Keep DPO pairs traceable to source examples and exact model/checkpoint revisions.

Architecture comparisons must use controlled datasets, matched budgets where feasible, baselines, ablations, multiple seeds for noisy results, and explicit hardware measurements. A model card or configuration is not evidence that weights were trained.

## Existing repository integration points

- `buddy/learning/reasoning_techniques_catalog.json` — existing reasoning-method catalog.
- `buddy/learning/reasoning_and_learning_registry.py` — existing catalog discovery and heuristic selection.
- `buddy_os/intelligence/reasoning_fabric.py` — existing method routing.
- `buddy_os/intelligence/reasoning_pipeline.py` — existing orchestration and verification boundary.
- `buddy_os/intelligence/geometric_reasoning.py` — existing geometry primitives.
- `buddy_os/intelligence/reasoning_evaluation.py` and `reasoning_router_feedback.py` — evaluation and evidence-bounded routing feedback.

Next implementation work should integrate the new registry with these existing components, add schema/selector tests, and expose catalogued-versus-implemented-versus-trained-versus-verified states in the Command Center. Do not create a parallel reasoning engine.

## Evidence status

This change adds a governed curriculum and research backlog only. It does **not** implement the listed neural architectures, train weights, benchmark model quality, enable runtime routing, or certify production readiness. Each item starts as `research_candidate` or `specification_pending` and must advance through the evidence states in the JSON contract.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy_os/intelligence/geometric_reasoning.py](../../buddy_os/intelligence/geometric_reasoning.py); focused test: [tests/test_geometric_reasoning.py](../../tests/test_geometric_reasoning.py).
- Component: [buddy_os/intelligence/reasoning_evaluation.py](../../buddy_os/intelligence/reasoning_evaluation.py); focused test: [tests/test_reasoning_evaluation.py](../../tests/test_reasoning_evaluation.py).
- Component: [buddy_os/intelligence/reasoning_fabric.py](../../buddy_os/intelligence/reasoning_fabric.py); focused test: [tests/test_reasoning_fabric.py](../../tests/test_reasoning_fabric.py).
- Component: [buddy_os/intelligence/reasoning_pipeline.py](../../buddy_os/intelligence/reasoning_pipeline.py); focused test: [tests/test_reasoning_pipeline.py](../../tests/test_reasoning_pipeline.py).
