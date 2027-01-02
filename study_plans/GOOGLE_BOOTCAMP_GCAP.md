# DreamCo Google Systems Engineering Track

This is original DreamCo-authored curriculum. It preserves the existing Bootcamp and uses DreamCo's own taxonomy. External course-category systems are not dependencies. The 300-capability baseline and canonical division crosswalk remain explicit blockers; no missing capability IDs or mappings are fabricated.

## GCAP-001 — Structured JSON Schema & Function Calling Router

- **Requested division key:** `01_dream_ai_core`
- **DreamCo taxonomy pillar:** `software_engineering`
- **Objective:** Design strict tool contracts and route validated calls through permission-aware dispatch.
- **Scope:** JSON Schema, typed tool registry, versioning, validation, idempotency, timeout, error taxonomy and audit receipts.
- **Lab:** Build a local router with valid/invalid schemas; reject unknown tools; test duplicate IDs and denied permissions.
- **Acceptance:** Schema, allowlist, idempotency, bounded-execution and audit tests pass.
- **Safety:** No real external action without exact user approval.

## GCAP-002 — Context Caching & Long-Context Window Indexing

- **Requested division key:** `06_dream_reasoning`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Improve long-context retrieval and reuse while preserving freshness and tenant boundaries.
- **Scope:** Token budgets, context segmentation, prefix caching, cache keys, invalidation, window indexing and retrieval coverage.
- **Lab:** Compare cached/uncached context packs; test revision invalidation and tenant separation.
- **Acceptance:** Measure retrieval recall, stale-cache rate, token cost and latency.
- **Safety:** Never mix tenant-private context; invalidate when source permissions or revisions change.

## GCAP-003 — Grounded Search & Citation Provenance Verifier

- **Requested division key:** `07_dream_knowledge_graph`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Verify generated claims against traceable, current source evidence.
- **Scope:** Query planning, source ranking, citation spans, quote verification, freshness, conflicts and abstention.
- **Lab:** Reject missing, stale, mismatched and unsupported citations using synthetic fixtures.
- **Acceptance:** Every accepted claim resolves to source, version, location and evidence span.
- **Safety:** Never fabricate citations or treat search-result presence as proof.

## GCAP-004 — Multimodal Video, Audio & PDF Native Ingestion

- **Requested division key:** `04_dream_vision`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Create provenance-preserving ingestion for authorized video, audio and PDF materials.
- **Scope:** Media metadata, timestamps, segmentation, OCR, page anchors, transcription alignment, chunk lineage and retention.
- **Lab:** Process synthetic media fixtures; preserve timestamps/page refs; test corrupt files and missing metadata.
- **Acceptance:** Outputs retain source hashes, offsets, modality labels, transform versions and rights state.
- **Safety:** No scraping or training ingestion without item-level rights.

## GCAP-005 — Gemma Local Weights QLoRA & GGUF Export

- **Requested division key:** `08_dream_inference_ops`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Specify a local, resource-bounded Gemma adaptation/export workflow with verifiable checkpoint lineage.
- **Scope:** Pinned base revision, license review, tokenizer compatibility, dataset manifest, QLoRA, quantization, GGUF conversion and parity evaluation.
- **Lab:** Run CPU preflight/dry-run; validate hardware and export metadata before any approved GPU run.
- **Acceptance:** A real training claim requires approved run ID, checkpoint/tokenizer/export hashes, parity benchmark and rollback record.
- **Safety:** No weight changes or paid compute without approval and rights-cleared data.

## GCAP-006 — Vertex AI Batch Prediction & Async Pipeline

- **Requested division key:** `13_dream_cloud_infra`
- **DreamCo taxonomy pillar:** `software_engineering`
- **Objective:** Design reliable asynchronous batch prediction with explicit job state and cost controls.
- **Scope:** Batch contracts, queue states, retries, idempotency, cancellation, dead-letter handling, quotas, audit and cost.
- **Lab:** Use a local provider simulator; test retries, duplicate jobs, cancellation and partial failures.
- **Acceptance:** Deterministic states, idempotent submissions and per-job cost/failure records.
- **Safety:** Cloud deployment and paid inference require project authorization and budget approval.

## GCAP-007 — Vertex AI Vector Search & Hybrid Embeddings

- **Requested division key:** `14_dream_data_eng`
- **DreamCo taxonomy pillar:** `software_engineering`
- **Objective:** Build governed hybrid retrieval with vector and lexical search, index lineage and access filtering.
- **Scope:** Embedding contracts, chunk lineage, vector index lifecycle, BM25, hybrid ranking, ACL filters and freshness.
- **Lab:** Compare lexical/vector/hybrid retrieval on fixed synthetic benchmark; test ACL leakage and rebuilds.
- **Acceptance:** Report recall@k, precision@k, groundedness, latency, freshness and ACL results.
- **Safety:** No private data in shared indexes; inherit source permissions.

## GCAP-008 — JAX / Flax Pure-Functional Tensor Kernels

- **Requested division key:** `01_dream_ai_core`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Teach reproducible functional tensor programming and numerical correctness.
- **Scope:** Pure functions, array shapes, jit, vmap, random keys, gradients, numerical stability and module composition.
- **Lab:** Implement small CPU kernels and deterministic gradient checks; compare eager/compiled results where supported.
- **Acceptance:** Shape, determinism, gradient and numerical-tolerance tests pass on CPU fixtures.
- **Safety:** No GPU/TPU requirement for foundational labs; hardware claims require measured runs.

## GCAP-009 — TPU / GPU Sharded SPMD Training Loop

- **Requested division key:** `12_dream_distributed`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Specify distributed training with sharding, synchronization, checkpoint and recovery contracts.
- **Scope:** Sharding layouts, collectives, gradient accumulation, checkpointing, resume, throughput and fault recovery.
- **Lab:** Simulate shard assignment and checkpoint recovery on CPU; no accelerator provisioning.
- **Acceptance:** Deterministic partitioning/recovery; real scale claims require signed hardware evidence.
- **Safety:** No TPU/GPU provisioning or paid training without budget/access approval.

## GCAP-010 — BigQuery ML & SQL Vector Analytics

- **Requested division key:** `14_dream_data_eng`
- **DreamCo taxonomy pillar:** `software_engineering`
- **Objective:** Develop reproducible SQL analytics and model workflows with governed feature/vector lineage.
- **Scope:** SQL transforms, feature definitions, BigQuery ML lifecycle, vector functions, data quality, partitioning, cost and lineage.
- **Lab:** Use local SQL fixtures to test transforms and leakage; cloud execution remains an adapter.
- **Acceptance:** Golden query outputs, feature lineage, data-quality and estimated-cost records.
- **Safety:** Cloud queries require approved datasets, least privilege and budget caps.

## GCAP-011 — Cloud Run Serverless Agent Microservice

- **Requested division key:** `13_dream_cloud_infra`
- **DreamCo taxonomy pillar:** `software_engineering`
- **Objective:** Build a secure, observable serverless agent service with bounded execution and safe release controls.
- **Scope:** Container contract, health/readiness, auth, request limits, retries, idempotency, logs, tracing and rollback.
- **Lab:** Run locally with synthetic requests; test auth rejection, rate limits, timeout and shutdown.
- **Acceptance:** Health, auth, validation, audit logging and rollback tests pass before deployment eligibility.
- **Safety:** No public deployment or secret provisioning without owner approval and threat model.

## GCAP-012 — Google Workspace Automation (Docs/Sheets/Drive)

- **Requested division key:** `20_dream_exec_ops`
- **DreamCo taxonomy pillar:** `software_engineering`
- **Objective:** Design permission-scoped document, spreadsheet and drive workflows with reviewable actions.
- **Scope:** OAuth scopes, file permissions, templates, spreadsheet validation, previews, version history and approval receipts.
- **Lab:** Use local mock APIs and synthetic files; test read-only, draft, update and denied-action paths.
- **Acceptance:** Every write has preview, actor, scope, target, before/after receipt and approval reference.
- **Safety:** No real send/share/publish/delete/update without per-action approval.

## GCAP-013 — Security Command Center & IAM Least-Privilege Audit

- **Requested division key:** `15_dream_cybersec`
- **DreamCo taxonomy pillar:** `occupational_domains`
- **Objective:** Review cloud security posture and identify excessive permissions with evidence-backed remediation plans.
- **Scope:** Asset inventory, IAM graph, role analysis, policy simulation, finding triage and audit evidence.
- **Lab:** Use synthetic IAM policies/findings; detect wildcard access without touching live projects.
- **Acceptance:** Findings include resource, principal, permission path, severity, evidence and remediation test.
- **Safety:** Live scans and policy changes require authorized scope; remediation remains human-approved.

## GCAP-014 — Teacher-Student Synthetic Trajectory Generator

- **Requested division key:** `03_dream_alignment`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Generate and curate synthetic task trajectories with lineage, quality filtering and teacher/student separation.
- **Scope:** Trajectory schema, rights review, privacy filters, deduplication, reward labels, grading and holdout isolation.
- **Lab:** Generate local synthetic examples; reject malformed, unsafe, duplicate and unsupported trajectories.
- **Acceptance:** Each accepted trajectory has provenance, policy result, quality score, source hash and split assignment.
- **Safety:** Teacher outputs are not automatically training-cleared; review provider terms and output rights.

## GCAP-015 — Logit & Sequence-Level Distillation Compiler

- **Requested division key:** `01_dream_ai_core`
- **DreamCo taxonomy pillar:** `ai_modalities`
- **Objective:** Specify reproducible token-level and sequence-level teacher/student distillation objectives.
- **Scope:** Tokenizer alignment, logits, temperature, KL divergence, sequence sampling, reward signals, loss mixing and evaluation.
- **Lab:** Use deterministic toy logits/synthetic sequences to test loss, masking and tokenizer mismatch rejection.
- **Acceptance:** Numerical reference tests, lineage, held-out benchmark and regression evidence are required.
- **Safety:** No third-party output distillation or weight training without explicit rights and approval.

## Promotion and training evidence

Curriculum presence is not mastery, integration or training. Weight-training claims require rights-cleared data, explicit approval, a real run ID, checkpoint/tokenizer hashes, held-out evaluation and regression evidence. Unresolved requested division keys remain in owner review until an explicit crosswalk to the current canonical registries is approved.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_dreamco_bootcamp_120_candidates.py](tools/build_dreamco_bootcamp_120_candidates.py)
- [tools/build_dreamco_bootcamp_seed_data.py](tools/build_dreamco_bootcamp_seed_data.py)
- [tools/build_dreamco_bootcamp_tokenizer_manifest.py](tools/build_dreamco_bootcamp_tokenizer_manifest.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
