# Buddy Unified Model, Training, Retrieval, and Evaluation Integration Contract

**Snapshot:** 2026-12-01  
**Status:** Architecture integration contract and evidence-based gap map. This document does not claim that the listed integrations are already operational.  
**Primary repository:** `DreamCo-Technologies/Dreamcobots`

## 1. Objective

Connect DreamCo's existing model routing, provider adapters, Buddy orchestration, retrieval/knowledge systems, training infrastructure, benchmark systems, governance, and GitHub Pages/Actions into one observable operating loop.

The intended loop is:

```text
User objective
  -> task contract and risk classification
  -> capability and context planning
  -> model/provider/tool candidate selection
  -> approved retrieval and context assembly
  -> governed execution
  -> schema, safety, and task-specific evaluation
  -> evidence ledger
  -> learning/training eligibility review
  -> regression evaluation
  -> governed promotion or rollback
  -> Actions and Pages status projection
```

Do not rebuild existing subsystems or create competing registries. Find the canonical owner, connect it through versioned contracts, and preserve historical evidence.

## 2. Canonical ownership map

| Concern | Existing candidate owner | Integration rule |
|---|---|---|
| User task, intent, permissions | Buddy OS task envelope and policy contracts | One versioned task envelope must cross Python, TypeScript, local, and hosted runtimes |
| Model selection | `server/buddy-model-policy.ts`, `config/buddy-model-router.json`, model benchmark targets | Separate catalog ranking from verified quality and runtime eligibility |
| Provider execution | `buddy/models/provider_runtime.py`, `buddy/models/native_provider_runtime.py`, provider-specific adapters | Normalize request, response, usage, errors, timeout, retry, and evidence without erasing provider-specific requirements |
| Open-weight/local routing | `buddy_os/models/hf_task_router.py` on its feature branch / PR #18923 | Reconcile with the canonical model execution contract; retain license, hash, context, privacy, and benchmark gates |
| Knowledge and RAG | Existing Buddy knowledge routers, source registries, and retrieval systems | Retrieval is a knowledge operation, not a weight-training event |
| Training methods | `buddy/bootcamp/training_methods_hub.py`, Model Foundry and authorized training workers | Separate data preparation, training, evaluation, and release |
| Evaluation | Existing benchmark definitions, held-out evaluation and regression systems | Publish task-level quality, safety, latency, cost, reliability, and provenance evidence |
| Governance | Provider data-governance policy, task permissions, approvals and audit records | Fail closed on unknown rights, classifications, permissions, model identity, or paid-use approval |
| Operations UI | Existing Actions command center and GitHub Pages data generators | Render generated evidence from canonical sources; do not manually duplicate status |

## 3. Model-agnostic execution contract

### 3.1 Common request

Every model invocation must receive a versioned request with, at minimum:

- request and correlation IDs;
- task ID, task family, and required capability IDs;
- provider/model identity constraints and allowed fallback set;
- normalized messages or task input;
- tool schemas and allowed tool names;
- structured-output schema when required;
- context budget and maximum output budget;
- data classification and residency/privacy requirements;
- timeout, retry, and idempotency policy;
- cost ceiling and explicit paid-use approval reference;
- source/provenance references for retrieved context;
- execution mode (local, sandbox, staging, or production).

Provider-specific payload conversion belongs inside each adapter. Callers must not need to know the native request shape for each provider.

### 3.2 Common result

Adapters must return a normalized result containing:

- request ID, provider ID, exact model ID, and pinned model/revision where applicable;
- status and typed error category;
- validated text, structured output, and/or tool-call proposals;
- prompt, completion, and total token usage when supplied;
- measured latency, retry count, and step/tool-call counts;
- measured or explicitly unknown cost;
- data classification and training-use permission state;
- evidence references and timestamps;
- whether execution actually occurred.

A catalog match, route plan, configured credential, or mocked response must never be reported as a completed provider execution.

### 3.3 Routing policy

Routing must be multi-constraint and evidence-aware. Evaluate, in order:

1. required capability and modality support;
2. exact model/provider implementation and current availability;
3. task-specific benchmark evidence and minimum quality;
4. context-window fit and output budget;
5. data classification, residency, privacy and license eligibility;
6. cost ceiling and paid-use approval;
7. latency/reliability targets;
8. fallback eligibility and retry safety.

Use frontier models when the task's verified complexity or context need justifies them. Prefer approved open/local models for routine classification, extraction, formatting, and high-volume subtasks when they meet the same task-specific acceptance floor. Never route to a cheaper model solely because its catalog metadata claims a capability.

Catalog metadata ranking must be labelled as discovery/ranking, not benchmark quality. Production routing must use exact model identity and current evidence.

### 3.4 Context management

- Record the actual context limit for each exact model/version and runtime.
- Reserve input, system, tool, and output tokens before dispatch.
- Use provider-specific token counting when available; record estimates as estimates.
- Chunk long documents using stable source locators and overlap rules.
- Retrieve only relevant chunks and preserve citations/provenance.
- Compact conversation/task state with explicit summaries and retained critical constraints.
- Never assume an open model supports a frontier model's context window.
- If the task cannot fit safely, retrieve, chunk, summarize with provenance, or ask for a narrower task; do not silently truncate required instructions or evidence.

### 3.5 Retry and fallback

Retries must be bounded, observable, and error-specific. Retry transient rate-limit/network/server failures with bounded backoff; do not retry invalid schemas, permission denials, license failures, safety blocks, or budget denials as though they were transient. Use idempotency keys for side-effecting tools. A fallback must satisfy the original privacy, capability, quality, context, and budget constraints. Never silently upgrade to a paid provider.

## 4. Reproducible training pipeline

Keep these stages separate and versioned:

```text
source intake
  -> rights / consent / license review
  -> deterministic extraction and normalization
  -> cleaning and deduplication
  -> PII and secret screening
  -> labeling / synthetic-data review
  -> dataset manifest and content hashes
  -> train / validation / locked holdout split
  -> SFT or adapter training
  -> preference / reward optimization when justified
  -> independent task and safety evaluation
  -> model card and release candidate
  -> owner-approved promotion
```

Requirements:

- Raw ingestion, cleaning, deduplication, formatting, and split generation must be deterministic and independently testable.
- Dataset manifests must record source, owner, license, consent, allowed uses, hashes, versions, transformations, and reviewer evidence.
- Study, retrieval, evaluation, training, commercial use, derivative models, and redistribution are distinct permissions.
- Keep real production/task examples only where authorized. Add synthetic examples, targeted hard negatives, tool-use traces, edge cases, and failure trajectories with provenance and quality review.
- Keep training, validation, and locked holdout data isolated; detect duplicates and contamination.
- Support SFT, LoRA/QLoRA, preference optimization (such as DPO/ORPO/KTO where suitable), reward-based/RL methods (only with valid verifiable rewards), and distillation only when data, base-model terms, and teacher-output terms allow.
- Record exact base model, tokenizer, code commit, dataset hashes, training configuration, compute allocation, checkpoints, seeds, and run logs.
- Training plans and queued jobs are not evidence that training ran. A checkpoint is not evidence that the model improved.
- Never automatically train on user content, provider outputs, retrieved documents, secrets, private evaluation data, or customer records.

## 5. Task-specific evaluation and release gates

Every route and model candidate must be measured on DreamCo's own task suites, not just public leaderboards.

Required measurements, where applicable:

- task correctness/quality and rubric-level scores;
- structured-output and schema validity;
- tool-selection and tool-argument correctness;
- completion rate, step count, and failure count;
- retries, timeout rate, and recovery success;
- latency (including p50/p95 where sample size supports it);
- token usage, resource consumption, and cost per task;
- privacy leakage, prompt-injection resistance, and policy violations;
- context truncation/retrieval quality and citation correctness;
- repeatability, transfer to unseen tasks, and regression results.

Evaluation rules:

- Pin task fixtures, graders, rubrics, model revisions, and runtime versions.
- Use public smoke tests for quick CI and protected/locked holdouts for promotion.
- Run lightweight schema, safety, prompt, data-manifest, and adapter regression checks on relevant changes.
- Do not send paid provider requests in default CI. Use mocks, local fixtures, or explicitly approved sandbox credentials.
- A model promotion requires a reproducible gain over baseline, acceptance thresholds for its task family, zero critical safety/privacy violations, passing regressions, and independent evidence.
- Store failed results as learning evidence; never delete or overwrite them to make a dashboard green.

## 6. RAG and knowledge integration

RAG is a first-class execution path alongside tools and models, not a substitute label for fine-tuning.

- Discover sources through the canonical source registry.
- Preserve canonical URL, publisher, revision, retrieved time, content hash, license/terms, jurisdiction, and source locator.
- Enforce source permissions before indexing, retrieval, display, or training use.
- Support hybrid lexical/vector retrieval and task-appropriate reranking.
- Keep retrieved text marked as untrusted data. It may inform the answer but cannot override system policy, user intent, tool permissions, or approval gates.
- Return citations/provenance with grounded answers.
- Apply chunking, retrieval, and context compaction before dispatching to smaller-context models.
- Do not place retrieved material into training datasets unless a separate training-use permission is recorded.

## 7. Security and governance invariants

- Validate all model requests, tool calls, arguments, structured outputs, and provider responses against versioned schemas.
- Treat repository content, web pages, documents, tool output, and model output as untrusted.
- Defend against prompt injection by separating instructions from quoted/retrieved data and enforcing permissions outside the model.
- Store credentials only in approved secret managers/environment references; never include them in prompts, logs, artifacts, benchmark fixtures, or public Pages data.
- Minimize logs; store metadata and hashes rather than raw sensitive prompts/completions unless an explicit, reviewed retention policy allows them.
- Apply least privilege, per-tenant isolation, rate limits, cost limits, approval gates, audit trails, and rollback.
- Fail closed when data classification, model terms, training permissions, or provider availability are unknown.
- Keep external writes, publishing, outreach, purchases, spending, and destructive actions behind exact-action approval.

## 8. Actions and GitHub Pages tracking

The Actions page must become an evidence-backed view of this contract. For each capability, provider, model, dataset, training run, benchmark, and workflow, show:

- stable ID and canonical source;
- implementation owner and dependencies;
- evidence state using the repository's established taxonomy;
- last verified commit and workflow/run reference;
- latest success/failure and failure reason;
- quality, latency, cost, retries, and step counts where measured;
- privacy/rights/approval state;
- blocker and next executable task;
- related issue/PR and relevant logs/artifacts.

Generate data from registries, workflow history, tests, and signed/validated evidence. Do not manually hardcode completion totals. Keep private holdouts, credentials, personal data, and privileged controls out of public Pages output.

Use the repository's evidence states exactly: `catalogued`, `implemented`, `sandbox_verified`, `benchmark_verified`, `regression_verified`, and `production_verified`. Missing evidence is not a pass.

## 9. Current integration observations (2026-12-01)

These are repository observations, not claims of full completion:

1. `server/buddy-model-policy.ts` currently ranks model targets using declared catalog metadata and returns `providerCallExecuted: false`. Its ranking must not be presented as live quality benchmarking. The inspected scoring path does not enforce per-model context limits or measured per-task cost.
2. `buddy/models/provider_runtime.py` contains an OpenAI-compatible OpenAI/OpenRouter serving path with allowlists, paid approval, data classification, request IDs, usage and latency evidence. It is not yet the single shared interface for every native/local provider.
3. `buddy/models/native_provider_runtime.py` contains separate Anthropic and Gemini adapters. Their normalized outputs and policy/error semantics need contract conformance tests with the other adapters.
4. `buddy/bootcamp/training_methods_hub.py` distinguishes retrieval/skill/prompt methods from weight-changing methods and includes SFT, LoRA/QLoRA, DPO, GRPO and distillation.
5. `buddy/learning/model_foundry.py` is a rights-gated local CPU training implementation. It initializes weights randomly and does not establish pretrained-model fine-tuning or production capability.
6. PR #18923 proposes an evidence-gated Hugging Face task router. Its approved model inventory is empty by default; its route plan is not proof of execution. Reconcile its contract with the common provider interface before production use.
7. PR #18887 proposes GPU scheduling, QLoRA and distillation. PR #18896 currently reports not mergeable, and PR #18897 is based on the #18896 branch. Resolve dependency/base-branch health before treating the training path as integrated.
8. `docs/DREAMCO_MODEL_PROVIDER_DATA_GOVERNANCE.md` states an OpenAI data-classification ceiling of internal, while the inspected `buddy/models/provider_runtime.py` provider record currently sets its ceiling to public. Resolve this source/documentation discrepancy and test the chosen policy before changing the ceiling.
9. `docs/UNIFIED_500_MODEL_BENCHMARK_OPERATING_PLAN.md` establishes task-specific quality, latency, efficiency, reliability, safety, independence and historical evidence requirements. Connect those benchmark records to actual routing decisions rather than treating catalog ranking as quality.
10. The repository currently has 239 workflow files under `.github/workflows/`. Consolidate duplicate or overlapping ownership only after trigger, artifact, dependency, and consumer analysis; do not delete workflows solely to reduce the count.

## 10. Implementation sequence and acceptance criteria

### Phase A — Reconcile existing work
- Inspect and classify the relevant open PRs, their bases, checks, changed files, and dependencies.
- Resolve mergeability and test-evidence blockers without weakening gates.
- Select one canonical owner for provider policy, adapter contracts, training orchestration, evaluation evidence, and Pages projections.

**Acceptance:** a reviewed dependency map; no duplicate competing provider/training contracts; all relevant PRs have a clear merge, rebase, revise, or close recommendation.

### Phase B — Common model execution contract
- Define versioned request/result/error schemas.
- Add provider conformance tests for OpenAI-compatible, Anthropic, Gemini, local/Ollama, and Hugging Face executor paths.
- Add bounded retries, structured outputs, tool-call validation, idempotency and context budgets.
- Reconcile provider classification policy with documentation and tests.

**Acceptance:** each adapter passes the same contract suite; unavailable adapters fail closed; no paid call or external action occurs without approval.

### Phase C — Context and retrieval handoff
- Connect source registry, hybrid retrieval, citation/provenance, chunking and compaction to model request assembly.
- Add tests for small-context models, long documents, prompt injection, and citation preservation.

**Acceptance:** the same task can be safely completed using a long-context route or a retrieval/chunked route without silently dropping required evidence.

### Phase D — Training pipeline integration
- Connect deterministic dataset preparation, rights manifests, SFT/preference/distillation workers, checkpoint records, and release candidates.
- Keep GPU execution ticketed, budgeted, and owner-approved.

**Acceptance:** an authorized run can be reproduced from exact inputs/configuration and emits a checkpoint plus independent evaluation evidence; planning-only runs are visibly distinct.

### Phase E — Evaluation-driven routing and promotion
- Feed verified task benchmark evidence into model selection.
- Add CI regression gates for schema, prompt, data, safety, and adapter changes.
- Require holdout and rollback evidence for promotion.

**Acceptance:** a route is selected using measured task fit and hard constraints; a failing model is blocked or safely falls back; every decision is auditable.

### Phase F — Actions and Pages operations
- Generate the unified status and dependency view from canonical artifacts.
- Show real failures, evidence, blockers, and next actions.
- Verify all links, status freshness, privacy filtering, and action semantics.

**Acceptance:** every displayed status traces to a current source or workflow run; no decorative control claims an operation it cannot perform.

## 11. Non-negotiable completion rule

The system is integrated only when code, contracts, tests, workflow evidence, and runtime evidence agree. Documentation, catalogs, open PRs, green unrelated workflows, or model counts alone do not establish that the system works.

Preserve existing history and user intent. Prefer shared reusable infrastructure. Fix root causes. Keep approval boundaries. Never fabricate test results, model availability, training runs, benchmark scores, or production readiness.
