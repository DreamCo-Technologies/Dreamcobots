# DreamCo production-readiness definition and contributor contract

**Effective date:** 2026-12-07  
**Canonical repository:** `DreamCo-Technologies/Dreamcobots`  
**Applies to:** human contributors, GitHub Copilot/Grok/ChatGPT and other coding assistants, repository agents, CI automation, and every specialist repository contributing to DreamCo.

## 1. The meaning of “production ready”

DreamCo uses evidence-backed lifecycle states. Contributors must identify the exact scope being certified and must not collapse documentation readiness into runtime readiness.

| State | Meaning | Minimum evidence |
|---|---|---|
| Planned | Requirement is approved/scoped but not implemented | Owner, scope and acceptance criteria |
| Documented | Behavior, contracts, goals or courses are described | Reviewed Markdown linked to canonical IDs |
| Implemented | Source code/UI exists | Code review and implementation-specific tests |
| Repository-tested | Code passes required checks on the exact commit | CI run, commands, logs and exact SHA |
| Sandbox-tested | Isolated integration works | Reproducible sandbox receipt |
| Integration-tested | Connected components work together | Contract and end-to-end evidence |
| Live-verified | Authorized real deployment/provider/device was exercised | Timestamped live evidence and scope |
| Production-ready | All applicable functional, security, operational, recovery, cost, rights and approval gates pass | Complete release evidence package and owner approval |

A green documentation or static-validation workflow can certify only its documented scope. It cannot certify a live service, trained model, dataset, external integration, or deployment.

## 2. Minimum HQ UI and Bootcamp documentation/curriculum milestone

The following is the approved minimum foundation milestone:

1. **HQ UI:** document user journeys, features, source-of-truth data, permissions, loading/empty/error/stale/unavailable states, and operational limits. The agreed UI scope must be implemented and checked by CI using applicable build, type, lint, accessibility and UI/API contract tests.
2. **65 canonical divisions:** each of the 65 approved registry records must have a Markdown document describing its mission, measurable goals, courses, prerequisites, projects, assessment criteria and evidence expectations.
3. **Four bots per division:** each division must map to four canonical bot identities, with a Markdown goals-and-courses document for each bot. The target is 260 division-to-bot assignments. Shared bot identities must follow the canonical ownership/crosswalk rules; never duplicate identities merely to reach a count.
4. **Single G0–G6 ladder:** map existing Markdown goals into one consistent progression:
   - **G0 — Orientation & prerequisites:** purpose, safety, vocabulary, setup and entry requirements.
   - **G1 — Foundations:** core concepts, principles and basic knowledge checks.
   - **G2 — Guided practice:** worked examples, scaffolded exercises and feedback.
   - **G3 — Independent execution:** complete defined tasks without step-by-step scaffolding.
   - **G4 — Integrated projects:** combine skills in realistic end-to-end projects.
   - **G5 — Specialization & optimization:** advanced domain practice, quality, efficiency and trade-off analysis.
   - **G6 — Mastery, teach-back & independent assessment:** explain/teach the work, defend decisions, pass an independent practical assessment and demonstrate transfer to a new problem.
5. **CI enforcement:** verify exact registry coverage, four bot assignments per division, goals/courses documents, required metadata, valid G0–G6 mapping, unique IDs, no orphans, source/generated consistency, and HQ UI checks. Missing records, unresolved ownership, or skipped checks must fail or report blocked—not pass.
6. **Evidence:** store validation output with exact commit SHA, workflow run, validator version, counts, failures and artifact hashes. Generated reports must be reproducible from canonical sources.

### Important taxonomy reconciliation

Existing DreamCo material distinguishes 55 canonical business/domain division routes from 65 MasterBot learning lanes. The requested 65-division milestone must be implemented against the approved canonical registry after this discrepancy is resolved by the registry owner. Until then, report both counts accurately and mark any unresolved mapping as blocked. Do not silently convert lanes into divisions, rewrite IDs, or invent missing records.

## 3. Explicit non-claims

The documentation/curriculum milestone does **not** assert any of the following:

- real, rights-cleared training datasets exist;
- a tokenizer has been built or fitted;
- model weights, adapters or checkpoints have been trained;
- continuous or scheduled training has actually run;
- a bot/model has mastered a G-level;
- an integration is connected or healthy;
- a UI is backed by live production services;
- a deployment is live or production-certified.

These claims require their own actual artifacts and independently verifiable evidence. In particular, training requires approved data manifests and rights, run authorization, actual runtime logs/steps/loss, tokenizer and weight/checkpoint artifacts with hashes, reproducibility details, holdout isolation, independent evaluation and release approval. A plan, recipe, empty directory, synthetic fixture, mock, generated JSON, or green docs-only check is not evidence of training.

## 4. Mandatory instructions for every coding assistant and contributor

Before changing code:

1. Read this contract, the root `AGENTS.md`, `CONTRIBUTING.md`, and the relevant subsystem owner docs.
2. Search for existing canonical registries, schemas, generators, validators, tests and workflows. Extend the owner implementation; do not create competing systems.
3. Resolve division, lane, bot and course identity from canonical registry data. Never guess names or manufacture missing records.
4. Convert each requested change into acceptance criteria and map it to files, tests, CI jobs and evidence.
5. Inspect failing CI logs and reproduce the first root cause before editing.
6. Keep the change scoped, fail closed on missing rights/ownership/approval, and preserve security assertions.
7. Do not claim completion until exact-head tests and evidence exist.

For every PR, state: scope and non-goals; canonical owners and IDs; changed paths; dependent PRs; tests and exact commands; CI run links and exact SHA; results including skipped/cancelled checks; security/data-rights impact; rollback; remaining blockers; and which lifecycle state is actually proven.

## 5. Required CI behavior

The relevant CI suite must validate:

- 65 division records against the owner-approved registry and current taxonomy crosswalk;
- exactly four bot mappings per division and valid bot identities;
- Markdown goals and course definitions for every required division and bot;
- complete G0–G6 mappings with no unknown levels;
- required course metadata, prerequisites, projects and assessment criteria;
- no duplicate/orphan IDs, broken links or stale generated output;
- HQ UI build/type/lint/accessibility and UI/API contract checks appropriate to the implementation;
- truthful status labels and explicit non-claims for datasets, weights and training runs.

A validator must return non-zero for structural errors. Warnings that affect ownership, rights, safety, missing required docs, or evidence integrity are blockers. CI must never convert a skipped, cancelled, unavailable or unexecuted check into a pass.

## 6. Definition of done

This documentation/curriculum milestone is complete only when:
- the canonical taxonomy is reconciled and owner-approved;
- all 65 approved records have their division goals/course docs;
- all four bot assignments per division resolve to canonical bots and each has goals/course docs;
- all goals map to the G0–G6 ladder without losing original domain outcomes;
- HQ UI scope is documented and applicable UI checks pass;
- CI validates all the above on the exact PR head;
- the generated evidence report records exact counts, SHA, run ID and unresolved blockers.

Passing this milestone should be reported as **“HQ and Bootcamp documentation/curriculum readiness verified”**, not as blanket platform, model-training, or deployment production certification.

## 7. Canonical MasterBot model architecture

The owner-approved canonical model architecture is **65 independent, fully trainable 45,000,000-parameter MasterBot models**, one for each ID in `config/masterbot-65-registry.json`. This is a binding implementation contract, not an optional benchmark alternative.

- Every MasterBot—including shared-platform MasterBots 46–65—must own a distinct full trainable tensor set, tokenizer artifact, rights-reviewed dataset/split lineage, training run, full-weight checkpoint digest, evaluation record, model card and release identity.
- Actual instantiated and serialized tensor count must equal exactly 45,000,000 with zero tolerance. A config formula or “45M” label is not enough.
- Shared code, schedulers, hardware pools, storage, evaluation, CI, orchestration and serving infrastructure may be reused. Trainable model weights, fitted tokenizer artifacts, model checkpoints and model-training lineage may not be shared across the 65 models.
- A shared 45M backbone plus adapters is superseded as the canonical plan. LoRA/QLoRA, prompts, retrieval, routing and hosted aliases are supplemental only and never count as a complete independent model.
- The 55 domain profiles are a separate crosswalk layer. Preserve the approved 45 primary mappings, 10 supplemental collaborator mappings and 20 shared-platform MasterBots; do not change stable MasterBot IDs to force counts.
- Existing 45,038,208-parameter blueprints/checkpoints require explicit versioned migration and re-verification. Never relabel historical artifacts as exact 45,000,000-parameter models.

This decision does not authorize data use, training, paid compute, deployment or release. Each model needs its own rights-cleared dataset, owner authorization, compute budget, training evidence, isolated holdout, independent evaluation and release approval. See `docs/architecture/CANONICAL_65_INDEPENDENT_45M_MASTERBOT_ARCHITECTURE.md`.

## 8. Canonical plan links

- `docs/DREAMCO_UNIFIED_PRODUCTION_READINESS_MASTER_PLAN.md` — dependency-ordered master plan and readiness gates.
- `docs/PRODUCTION_READINESS_MASTER_PLAN.md` — existing production-readiness checklist.
- `docs/engineering/DREAMCO_END_TO_END_PRODUCTION_READINESS_PLAN_2026-12-03.md` — end-to-end execution sequence.
- `docs/BUDDY_BOOTCAMP_65_DIVISION_CURRICULUM.md` — current Bootcamp taxonomy/curriculum scope.
- `docs/BOT_PRODUCTION_READINESS.md` — bot profile versus runtime readiness.
- `AGENTS.md` and `CONTRIBUTING.md` — mandatory contributor instructions.

## 9. Canonical 120-model training contract (APR-020)

DreamCo must train **65 independent MasterBot models plus 55 independent domain-specialist models**. All 120 target exactly **45,038,208 trainable parameters** each. Every domain profile in `shared/division-production-contract.ts` is a training target, even when it has a primary or collaborator relationship with a MasterBot. Mapping is not model identity; weights, tokenizers, datasets, optimizer state, checkpoints, run IDs and evaluation evidence remain separate.

The 384-hidden / 19-layer / 8-head / 1,536-intermediate / 512-vocabulary blueprint is the proposed exact-count architecture. Runtime implementation and tokenizer round-trip coverage must be migrated and verified before training. The old 45,000,000-parameter runtime is non-compliant with APR-020. See `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`.

## 9. Canonical 120-model training contract (APR-020)

DreamCo must train **65 independent MasterBot models plus 55 independent domain-specialist models**. All 120 target exactly **45,038,208 trainable parameters** each. Every domain profile in `shared/division-production-contract.ts` is a training target, even when it has a primary or collaborator relationship with a MasterBot. Mapping is not model identity; weights, tokenizers, datasets, optimizer state, checkpoints, run IDs and evaluation evidence remain separate.

The proposed 384-hidden / 19-layer / 8-head / 1,536-intermediate / 512-vocabulary decoder blueprint has the exact target count. Runtime implementation and tokenizer round-trip coverage must be migrated and verified before training. The old 45,000,000-parameter runtime is non-compliant with APR-020. See `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`.

## Canonical 120-model architecture (APR-020)

The binding target is 65 independent MasterBot models plus 55 independent domain-specialist models, 120 total. Every model targets exactly 45,038,208 trainable parameters. Domain profiles are first-class training targets even when crosswalk-linked to a MasterBot. Shared trainable weights and adapter-only substitutes do not qualify. The 384-hidden / 19-layer / 8-head / 1,536-intermediate / 512-vocabulary blueprint must pass actual tensor-count and tokenizer round-trip tests before training. See `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`.
