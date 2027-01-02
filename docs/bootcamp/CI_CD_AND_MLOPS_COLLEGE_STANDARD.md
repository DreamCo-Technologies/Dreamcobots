# Buddy College Standard: CI/CD, Platform Engineering, and MLOps

**Owner:** DreamCo Technologies  
**Applies to:** Buddy, all 65 MasterBot learning lanes, all 55 domain-specialist learning targets, and human learners  
**Status:** Canonical curriculum standard; implementation and mastery remain evidence-gated  
**Canonical foundations:** `docs/CI_CD_HANDBOOK_DREAMCO.md`, `docs/QUALITY/DREAMCO_LEARNING_PR_CICD_STANDARD.md`, `docs/governance/CI_CD_ENGINEERING_ROADMAP.md`, `buddy/bootcamp/universal_model_quality_curriculum.yaml`

## 1. College-wide principle

Buddy Bootcamp is a continuously maintained college, not a finite list of tutorials or a single software-engineering course. It must teach foundational knowledge, professional practice, research methods, practical execution, safety, and the ability to learn new fields. CI/CD, platform engineering, reliability engineering, data engineering, AI engineering, and MLOps are required core subjects—not optional electives.

No finite catalog can honestly claim to contain every fact, technology, method, or future invention. The college therefore maintains a versioned, evidence-backed knowledge map that continuously discovers new fields, standards, tools, methods, and changes. Every item has a coverage state and source lineage; unknown, stale, disputed, inaccessible, restricted, or unmapped material remains visible instead of being counted as covered.

This standard extends the existing college and global-knowledge architecture. It does not create another curriculum engine, registry, training system, or provider dependency.

## 2. One learning contract for every subject

Every subject, specialization, technology, framework, standard, and practice must use the same progression:

- **G0 — Orientation:** purpose, terminology, prerequisites, risk, setup, and responsible-use boundaries.
- **G1 — Foundations:** principles, architecture, mathematical or conceptual basis, vocabulary, and knowledge checks.
- **G2 — Guided practice:** worked examples, instructor feedback, annotated failures, and safe exercises.
- **G3 — Independent execution:** complete a realistic task without step-by-step instructions.
- **G4 — Integrated project:** deliver an end-to-end system with tests, documentation, security, observability, and recovery.
- **G5 — Advanced practice and optimization:** compare alternatives, measure trade-offs, tune performance/cost/reliability, and defend choices.
- **G6 — Mastery and teach-back:** pass an unseen assessment, transfer the skill to a new scenario, explain the reasoning, and teach another learner.

Each course package must specify canonical subject and skill IDs, audience, prerequisites, measurable outcomes, original DreamCo instruction, source/provenance and rights, labs, synthetic or authorized fixtures, assessment rubric, unseen holdout, accessibility, safety controls, version, owner, and review date. Course completion is not mastery. Reading is not practice. A passing quiz alone is not professional competence.

## 3. Required CI/CD and software delivery curriculum

All software, automation, data, model, and infrastructure lanes must learn the CI/CD concepts appropriate to their remit. The core curriculum must include:

### Source control and change management
- Git fundamentals, branching strategies, trunk-based development, pull requests, code review, merge queues, protected branches, semantic versioning, changelogs, release management, and rollback.
- Monorepo and polyrepo trade-offs, ownership boundaries, CODEOWNERS, path-based impact analysis, dependency graphs, and generated-file governance.
- Small, reviewable changes; reproducible bug reports; incident-linked fixes; and evidence-backed PR descriptions.

### Pipeline architecture and optimization
- Build, test, package, sign, publish, deploy, verify, and promote stages.
- Reusable workflows, composite actions, workflow templates, dynamic matrices, sharding, dependency-aware test selection, path filters, bounded concurrency, cancellation, timeouts, and queue prioritization.
- Deterministic dependency installation, lockfiles, pinned toolchains/actions, hermetic or isolated builds, reproducible artifacts, build provenance, and software bills of materials.
- Cache design: lockfile/toolchain keyed caches, trust boundaries, cache invalidation, avoiding cross-branch poisoning, measuring hit rates, and never allowing cached outputs to bypass validation.
- Test strategy: unit, component, contract, integration, end-to-end, smoke, performance, load, resilience, security, accessibility, mutation, property-based, and fuzz testing; flaky-test diagnosis; test data management; and holdout separation.
- Artifact reuse and build-once/promote-the-same-digest release flows; immutable tags/digests; artifact retention; and reproducible release evidence.
- CI cost and throughput optimization: critical-path analysis, parallelism, runner sizing, warm/cold cache comparison, test selection precision/recall, queue latency, failure rerun rate, and cost per verified change.
- Workflow observability: job summaries, structured logs, traceable run IDs, failure classification, actionable artifacts, and retention policies.

### Supply-chain, security, and governance
- Least-privilege CI identities and permissions, OIDC federation, short-lived credentials, secret isolation, fork-safe workflows, environment protection, approvals, and separation of duties.
- Action and dependency pinning/review, vulnerability and license scanning, SBOMs, artifact attestations/signatures, provenance verification, SLSA concepts, and policy-as-code.
- Threat modeling, untrusted pull-request isolation, sandboxed execution, network egress controls, protected environments, audit trails, and incident response.
- Required checks must not be bypassed by skip directives, cache hits, optional jobs, or misleading status aggregation.

### Delivery and operations
- Continuous Integration versus Continuous Delivery versus Continuous Deployment.
- Staging, production environments, progressive delivery, feature flags, canary, blue/green, rolling releases, health checks, synthetic monitoring, error budgets, SLOs/SLIs, and rollback/roll-forward.
- Infrastructure as Code, configuration management, GitOps, secrets/config separation, schema and database migrations, backward compatibility, disaster recovery, backup/restore, and business continuity.
- Observability fundamentals: metrics, logs, traces, profiling, alert quality, on-call practices, incident command, postmortems, and corrective-action verification.

## 4. Required MLOps and model-lifecycle curriculum

Every AI/ML lane must learn the complete model lifecycle; adjacent lanes must learn the parts they operate or govern.

### Data and experiment foundations
- Data contracts, schemas, quality profiling, lineage, versioning, deduplication, privacy classification, consent, license/rights review, retention, and reproducible snapshots.
- Train/validation/test/private-holdout separation, contamination prevention, leakage checks, sampling bias, representativeness, and dataset documentation.
- Experiment tracking: immutable run IDs, source commit, environment, hardware, seeds, hyperparameters, tokenizer, data hashes, code/config versions, metrics, and artifact digests.
- Statistical reasoning, confidence intervals, multiple comparisons, ablations, baselines, repeated runs, and reproducibility limits.

### Training systems and optimization
- CPU/GPU/accelerator selection, memory and throughput estimation, profiling, batching, gradient accumulation, mixed precision, checkpointing, distributed training, scheduling, quotas, and budget controls.
- Pretraining, continued pretraining, supervised fine-tuning, parameter-efficient tuning, preference optimization, reinforcement learning, distillation, retrieval augmentation, and when not to train.
- Optimizer/scheduler selection, learning-rate and batch-size experiments, gradient clipping, numerical stability, NaN/Inf circuit breakers, resume/restart, preemption recovery, and checkpoint integrity.
- Training-data and model rights, approved teacher/output use, privacy protection, secret exclusion, and human authorization for consequential or paid compute.

### Evaluation and release
- Offline and online evaluation; task-specific quality; factuality; calibration; robustness; safety; fairness; privacy leakage; prompt injection; tool correctness; multilingual and cross-domain transfer.
- Independent holdouts, red-team/adversarial evaluation, regression gates, benchmark versioning, human review, and protection against reward/metric gaming.
- Model registry, model cards, dataset cards, model lineage, checkpoint signatures/digests, tokenizer/config compatibility, artifact formats, and release attestations.
- Serving patterns: batch, online, streaming, edge/on-device, quantized, and hardware-specific inference; autoscaling, batching, caching, rate limits, authentication, tenancy, and isolation.
- Model observability: quality and safety signals, latency percentiles, throughput, token cost, memory, drift, data/feature skew, feedback quality, and alert thresholds.
- Shadow, canary, champion/challenger, A/B and rollback patterns; safe model promotion; compatibility and migration tests; retraining triggers; human approval; and incident response.
- Model retirement, deprecation, reproducibility, archival, and rollback to the last known-good release.

### DreamCo-specific independence and truth requirements
- Follow the owner-approved 120-model contract: 65 independent MasterBots plus 55 independent domain-specialist models, each with its own full-weight training lineage and exact target defined in `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`.
- Shared infrastructure is allowed; shared trainable weights, adapter-only substitutions, shared optimizer/checkpoint lineage, or hosted provider endpoints do not qualify as independent DreamCo models.
- A model is not trained because a workflow ran, a dataset was catalogued, a loss curve was generated, or a checkpoint-shaped file exists. Verify tensor count, checkpoint integrity, tokenizer, dataset rights and hashes, run lineage, independent holdout results, and release attestation.
- Training and deployment must be separate, explicitly authorized workflows. Ordinary pull-request CI must never start expensive training or production deployment as a side effect.

## 5. Cross-domain learning and transfer

CI/CD and MLOps are not isolated IT subjects. The college must teach their relevant principles across all domains:

- Finance and business: cost accounting, budgets, risk controls, auditability, forecasts, and measurable return.
- Science and research: reproducibility, experimental design, provenance, uncertainty, peer review, and responsible publication.
- Healthcare and other high-consequence fields: validation, privacy, traceability, human oversight, safety cases, and jurisdiction-specific rules.
- Robotics, industrial systems, and embedded computing: simulation-first testing, hardware-in-the-loop, deterministic builds, safety interlocks, staged rollout, and physical rollback constraints.
- Media and creator systems: asset provenance, consent, rights, render reproducibility, content moderation, latency, and service reliability.
- Education and human-AI work: accessible instruction, assessment validity, learner privacy, feedback quality, and teach-back.

Every lane receives shared foundations plus domain-specific labs. Cross-domain collaborators may share lessons and infrastructure but must retain canonical ownership and separate model/assessment evidence.

## 6. Continuously expanding knowledge map

Maintain one canonical, versioned taxonomy that can ingest authoritative standards, public specifications, academic and professional disciplines, official product documentation, open-source ecosystems, package registries, security advisories, and approved educational resources.

Every taxonomy record must include:
- stable subject/skill identifier, parent and related concepts, and canonical owner;
- scope, prerequisites, proficiency level, applicable domains, and dependencies;
- source/version/revision, publication and review dates, provenance, license/permission, and allowed uses;
- coverage state: discovered, queued, rights-pending, authored, reviewed, practiced, assessed, verified, mastered, stale, excluded-with-reason, or blocked;
- curriculum artifact, lab/test references, assessment and holdout IDs, evidence references, and last verified commit;
- freshness policy and next review trigger.

Discovery can be automated; rights decisions, ambiguous taxonomy ownership, high-impact content, and mastery promotion require the designated human review. Scheduled refreshes must report changes and propose reviewable updates; they must not silently publish unreviewed course content or mark mastery.

Use official standards and primary documentation where possible, record the edition/version, and teach both the stable underlying principles and current implementations. Include competing approaches, historical context, limitations, and emerging practices. Do not equate a vendor's feature catalog with the whole discipline.

## 7. CI-enforced curriculum and evidence gates

The implementation must extend the existing curriculum registry, G0–G6 ladder, course-track registry, source-rights controls, evidence ledger, and coverage gates. It must not add a competing database or curriculum router.

CI must progressively enforce:
1. Schema validity and stable unique IDs; no duplicate or orphaned subject/skill records.
2. Mapping of all 65 MasterBot lanes and all 55 domain-specialist targets to the relevant common and specialist curricula.
3. Required CI/CD and MLOps subject coverage, prerequisite edges, G0–G6 artifacts, and domain-specific practical labs.
4. Source provenance, version freshness, license/permission decisions, and fail-closed handling of unknown rights.
5. Generated catalog consistency and reproducibility from canonical sources.
6. Testable lab contracts, deterministic fixtures, safe sandbox policy, and no secret/network access by default.
7. Independent assessment and holdout evidence before verified/mastered states.
8. Regression reopening when standards change, a source becomes stale, or a learner fails a new assessment.
9. Signed, attributable evidence for any claim of model-weight training or production operation.

A missing mapping or missing required artifact must report blocked, not silently pass. CI checks should be risk-tiered: fast PR gates for schema, policy, and focused tests; broader scheduled or release gates for expensive integration, performance, security, and benchmark suites. Expensive training is a separately approved job, never a PR default.

## 8. Required measurements

Track learning quality and engineering efficiency separately.

**Learning:** subject coverage, prerequisite completion, practical task pass rate, holdout transfer, retention/retest, teach-back quality, assessment validity, and regression rate.

**CI/CD:** queue wait, critical-path duration, p50/p95 pipeline time, cache hit rate, test selection accuracy, flaky-test rate, rerun rate, failure detection time, escaped defect rate, artifact reproducibility, and cost per verified change.

**MLOps:** run reproducibility, data/model lineage completeness, training throughput, accelerator utilization, peak memory, time/cost per successful experiment, checkpoint recovery rate, evaluation latency, model quality/safety regression, drift detection time, rollback time, and cost per successful inference/task.

Metrics require definitions, denominators, time windows, and source evidence. Do not optimize pipeline speed by dropping meaningful tests or weaken model evaluation to improve apparent throughput.

## 9. Canonical implementation references and adoption

This standard is taught through, and must remain consistent with:
- `docs/CI_CD_HANDBOOK_DREAMCO.md` — delivery concepts and operational workflow.
- `docs/QUALITY/DREAMCO_LEARNING_PR_CICD_STANDARD.md` — lesson, PR, CI/CD and evidence quality requirements.
- `docs/governance/CI_CD_ENGINEERING_ROADMAP.md` — staged CI optimization and MLOps recommendations.
- `buddy/bootcamp/universal_model_quality_curriculum.yaml` — model quality, efficiency, safety and graduation policy.
- `docs/BOOTCAMP_GLOBAL_KNOWLEDGE_STUDY_ARCHITECTURE.md` — global source and study architecture.
- `config/buddy-college-curriculum.json` and the canonical course-track registry — college subject and course routing.

Adoption sequence:
1. Reconcile the taxonomy and canonical owners; do not duplicate existing IDs or registries.
2. Map existing CI/CD and MLOps materials into G0–G6 and identify missing lesson/lab/assessment artifacts.
3. Build original DreamCo lessons and synthetic or rights-cleared labs.
4. Add schema, coverage, provenance, and evidence validators to existing CI.
5. Run focused tests, full repository verification, sandbox labs, and independent assessments.
6. Publish coverage reports with exact commit and evidence references; keep unresolved areas blocked.
7. Refresh the taxonomy and course material on a scheduled cadence and after material standards/security changes.

**Readiness statement:** this document establishes the curriculum standard only. It does not certify that every subject has been authored, every lane has completed the courses, any model has mastered these practices, or any integration/training pipeline is production-ready.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
