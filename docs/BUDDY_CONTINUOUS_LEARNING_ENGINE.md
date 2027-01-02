# Buddy Continuous Learning Engine

Status: implementation foundation added; end-to-end autonomous ingestion, distillation, persistent retrieval, and training are not yet production-verified.

## Purpose

Buddy continuously discovers useful information, turns approved material into original learning assets, makes verified knowledge retrievable, and proposes measurable learning tasks. Discovery, retrieval, curriculum promotion, and model-weight training are separate operations with separate evidence.

## Existing components to reuse

Do not create parallel learning controllers or duplicate stores.

- `buddy/learning/continuous_ingestion.py`: bounded RSS/Atom discovery; emits provenance-bearing candidates only.
- `buddy/learning/continuous_learning_controller.py`: conservative evidence-based learning/promotion decisions.
- `buddy/bootcamp/live_learning_bridge.py`: creates auditable sandbox execution requests and validates completion events.
- `buddy/bootcamp/daily_package_builder.py`: builds 65 MasterBot and 55 domain-model packages.
- `buddy/bootcamp/daily_learning_cycle.py`: prepares per-target and per-repository study, coding, image, benchmark, and remediation tasks.
- `foundry/local_rag.py`: existing dependency-free local TF-IDF retrieval for approved study content; it is not a persistent embedding database.
- `buddy/training/training_gate.py`: existing five-prerequisite gate before any model-weight training.
- `artifacts/telemetry/buddy_evidence.db` and `dream_brain.db`: existing evidence and memory stores; schema changes must use their established migrations and ownership boundaries.

## Pipeline

1. **Discover:** fetch only explicitly configured HTTPS feeds on allowlisted hosts. Apply timeouts, response caps, duplicate IDs, and provenance hashes. The initial feed registry is disabled by default.
2. **Quarantine:** store candidate metadata and bounded summaries with `REVIEW_REQUIRED`, `training_eligible=false`, and privacy review pending. Do not execute code, follow arbitrary links, or treat public availability as training permission.
3. **Review rights and privacy:** verify item-level license/version, training and commercial permissions, attribution, privacy/PII, tenant scope, and source integrity. A source catalog or low similarity score is not legal clearance.
4. **Distill original assets:** only approved content may be passed to an allowlisted teacher adapter. Generate structured knowledge cards, original lessons, exercises, and candidate Q&A with model/version, prompt/template, source references, and content hashes. Label synthetic outputs and filter them independently. Provider calls require existing provider allowlists, secrets, budgets, and approval references.
5. **Retrieve immediately:** index only approved knowledge in the existing local RAG path initially. Keep retrieval metadata, tenant/division scope, source version, expiry/freshness, and citations. A persistent vector backend is a later adapter decision; do not silently introduce a hosted store or cross-tenant index.
6. **Build training candidates:** generate deterministic JSONL only from approved source material and reviewed original/synthetic examples. Keep train, validation, and private holdout objects separate. Never put private holdout rows into a training JSONL file.
7. **Evaluate:** run independent quality, source-faithfulness, contamination, privacy, safety, regression, and unseen-transfer checks. Archive or supersede stale knowledge with a reason; preserve audit history.
8. **Train only when authorized:** every target must pass the five-prerequisite gate and its own dataset, ticket, compute, and worker authorization. A retrieval update, generated package, adapter plan, or teacher response is not a full-weight training receipt.
9. **Record evidence:** store immutable run, source, content, dataset, model, evaluation, and checkpoint references. The continuous-learning controller can promote only verified events with complete provenance.

## Curriculum domains

The initial curriculum config defines AI & Model Training, Code & Software, Business & Finance, Content & Growth, and E-Commerce & Operations. These are capability domains, not replacements for the canonical 120 model targets or the seven-college/G0-G6 Bootcamp structure. Map each approved item to canonical division identities through the existing taxonomy and crosswalk.

## Operational cadence

The scheduler should perform cheap source freshness and queue checks frequently, ingest only changed approved sources, and prioritize expected learning value against cost and compute limits. It must not force daily weight updates. Idle cycles must exit without burning GPU resources. A workflow schedule alone is not evidence that an ingestion, learning task, or training run succeeded.

## Current implementation boundary

Implemented in this change:
- Curriculum configuration for five capability domains.
- Disabled-by-default feed registry.
- Bounded RSS/Atom discovery parser and fetcher.
- Discovery-only candidate records with provenance, hashes, and fail-closed rights/privacy defaults.
- Focused unit tests and a dedicated GitHub Actions contract workflow.

Not implemented or verified by this change:
- Live feed retrieval or source credentials.
- Item-level rights review service.
- LLM distillation or provider connectivity.
- Persistent knowledge graph or embedding/vector database.
- Training-vault promotion and JSONL dataset generation.
- Scheduler activation, production worker execution, model training, or weight updates.

## Acceptance gates

- Source registry validation and focused tests pass on the exact PR head.
- Redirect, DNS, response-size, malformed-feed, duplicate, and disallowed-host tests pass.
- No source candidate is training-eligible by default.
- Rights review and privacy review are independently recorded before distillation.
- Tenant and division boundaries are enforced on retrieval.
- Training data and private holdouts are physically/logically separated.
- All 120 targets retain independent identity, artifact lineage, and training authorization.
- CI, runtime, evaluation, and human-review receipts exist before any production-readiness claim.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/bootcamp/daily_learning_cycle.py](../buddy/bootcamp/daily_learning_cycle.py); focused test: [tests/test_buddy_daily_learning_cycle.py](../tests/test_buddy_daily_learning_cycle.py).
- Component: [buddy/bootcamp/daily_package_builder.py](../buddy/bootcamp/daily_package_builder.py); focused test: [tests/test_buddy_daily_package_builder.py](../tests/test_buddy_daily_package_builder.py).
- Component: [buddy/learning/continuous_ingestion.py](../buddy/learning/continuous_ingestion.py); focused test: [tests/test_buddy_continuous_ingestion.py](../tests/test_buddy_continuous_ingestion.py).
