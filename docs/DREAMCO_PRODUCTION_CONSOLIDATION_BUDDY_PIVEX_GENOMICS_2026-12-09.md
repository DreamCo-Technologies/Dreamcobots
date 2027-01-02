# DreamCo Production Consolidation — Buddy, Pivex, and Biomedical/Genomics

**Date:** 2026-12-09  
**Canonical repository:** `DreamCo-Technologies/Dreamcobots`  
**Status:** `SPECIFIED` — this document is an integration contract and execution backlog, not proof that the systems are production-ready.

## 1. Authority and non-negotiable controls

- Buddy OS is the single orchestration, policy, approval, routing, scheduling, and execution boundary. Dream Brain is the memory/knowledge layer.
- Extend existing contracts, registries, queues, evidence stores, and schedulers. Do not create a competing orchestrator, second scheduler, duplicate division, or parallel provider registry.
- Keep the existing 65 divisions, the 300-capability target, and 14 specialist responsibilities distinct. Keep the user's approved 65 independent 54M division-model target; do not silently replace it with a shared-backbone/adapter strategy.
- Keep a maximum of 20 concurrent model-training jobs, subject to verified compute, storage, budget, and protected-environment approvals.
- Preserve the owner-controlled GitHub PR workflow. No automatic merge, branch-protection bypass, force push, production write, trading action, financial application submission, or regulated clinical action.
- A catalog entry, configuration flag, workflow, synthetic fixture, plan, or passing unit test is not evidence of a live provider connection, real model training, clinical validation, or production readiness.
- Use the status ladder: DISCOVERED → SPECIFIED → IMPLEMENTED → UNIT_TESTED → REPOSITORY_TESTED → SANDBOX_VERIFIED → INTEGRATION_VERIFIED → LIVE_VERIFIED → PRODUCTION_VERIFIED. Any missing prerequisite remains BLOCKED or at its last evidenced state.
- No Cloudflare dependency. Do not introduce Cloudflare as a blocker or deployment prerequisite.

## 2. Unified product boundary

Buddy is the user-facing assistant and orchestrator. It routes a request to the existing domain owner, applies policy, checks capability and connector lifecycle, gathers only permitted data, creates a bounded task packet, invokes a sandbox or authorized adapter, records evidence, and returns a result with uncertainty and next steps.

Every routed task must carry:
- user/tenant scope and request ID;
- canonical capability ID and owning division;
- data classification, purpose, source provenance, and retention rule;
- provider/model/tool identity and version;
- policy decision and approval scope;
- timeout, retry, idempotency, and cancellation behavior;
- input/output hashes where appropriate;
- execution state, structured error, and evidence receipt;
- explicit distinction between recommendation, draft, simulation, and external action.

Lifecycle states are independent: discovered, configured, connected, authorized, healthy, sandbox-verified, and production-verified. A provider must not advance because a user selected it or a manifest exists.

## 3. Opportunity & Civic Support Engine — merged work, unfinished production gates

PR #19270, **Universal Opportunity, Public Support & Funding Engine**, is merged. Reuse its Stage 09 Watchtower scanners, civic navigator, provider catalog, SQLite receipts, and policy files. Do not fork the engine.

### User outcomes

- Federal, state, county, city, tribal, and territory public-benefit discovery, where authoritative sources exist.
- 211-style local referrals for food, housing, utilities, health access, transportation, childcare, and crisis/community support.
- Workforce, American Job Center, WIOA, retraining, and supportive-service discovery.
- Grants, research awards, loans, microloans, guarantees, procurement, subcontracting, tax incentives, prizes, and in-kind support, clearly classified rather than conflated.
- Government contracting readiness, SAM.gov, NAICS/solicitation matching, APEX support, state/local vendor portals.
- Credit education and user-reviewed genuine-error workflows; no false disputes or score guarantees.
- Personal and business funding-pathway comparison, including credit-card products only through lawful, authorized, current provider information and explicit user review.
- Global discovery by country and jurisdiction using official government and trusted nonprofit sources; disclose unsupported regions and incomplete catalogs.

### Production gates

1. Turn the current curated starter directory into versioned jurisdiction/provider adapters. A directory is not exhaustive coverage.
2. Resolve jurisdiction from user-provided or consented location, then confirm the actual service area, eligibility rules, deadline, source date, and application route.
3. Add provider-specific terms/licensing review, explicit opt-in, health checks, freshness limits, rate limits, retries, provenance, and contract tests.
4. Wire the lanes into the existing authenticated Buddy route and Watchtower scheduler. Do not enable schedules until tenant isolation, authorization, observability, and kill switches pass.
5. Use a secure document vault and scoped draft workflow for application materials. Do not request passwords, MFA codes, SSNs, EINs, bank credentials, or full credit reports in chat.
6. Never submit applications, bids, registrations, disputes, payments, loan/credit applications, purchases, or redemptions without the user's explicit review and final authorization.
7. Keep per-customer data isolated. Shared multi-tenant SQLite is not acceptable as a production substitute for tenant-level access control.
8. Verify actual authenticated integration, source freshness, failure behavior, and post-deploy telemetry before claiming live coverage.

## 4. Pivex comparison and Buddy trading architecture

Pivex is a third-party simulated prop-trading evaluation product. Buddy must treat published Pivex rules as a versioned external compliance profile, not as Buddy's own trading strategy or a guarantee of passing.

### Verified published Pivex challenge profile (recheck before every use)

The Pivex Help Center and published terms describe the following standard challenge conditions:
- 10% profit target based on initial simulated balance;
- 4% maximum daily drawdown;
- 6% maximum overall drawdown;
- at least 5 trading days;
- consistency rule: the best trading day must not exceed 50% of total realized profit;
- challenge and funded stages use simulated capital; the funded stage has no fixed profit target, while the loss limits and consistency conditions continue to apply.
- The 4% daily limit is reset according to Pivex's published trading-day convention (00:00 UTC); verify the applicable account type, add-ons, terms, and current rules before calculating.

Official references:
- https://help.pivex.com/en/support/solutions/articles/156000324181-what-are-the-trading-challenge-objectives-and-rules-
- https://help.pivex.com/en/support/solutions/articles/156000324708-what-is-a-consistency-rule-and-when-does-it-apply-
- https://legal.pivex.com/terms
- https://pivex.com/trading

### Separate Buddy components

**A. Pivex Compliance Companion (read-only compliance workspace)**
- Imports user-provided account statements/trade exports or uses a supported, explicitly authorized provider connection.
- Maps each trade and trading day to the correct Pivex rule version and account stage.
- Calculates daily equity drawdown including open/unrealized P&L and applicable fees when the source data supports it.
- Tracks the best-day consistency ratio, minimum trading days, profit target, open positions at target, and missing evidence.
- Shows source timestamp, timezone, calculation method, confidence, and unresolved data.
- Produces a pre-trade checklist and post-session compliance report.
- Never claims Pivex endorsement, official account access, guaranteed eligibility, or a guaranteed funded outcome.

**B. Sovereign Trading Intelligence (independent research and risk analysis)**
- Owns strategy research, market-data quality, backtesting, paper trading, portfolio/risk analytics, and strategy evaluation.
- Must not use the Pivex Compliance Companion as an execution engine or let a prop-firm target override strategy risk controls.
- Supports read-only analysis and simulation by default. No live orders, deposits, withdrawals, account changes, or automated trading.
- Any future broker execution requires a separately reviewed capability, explicit user authorization, broker terms review, hard risk limits, kill switch, idempotent order controls, reconciliation, audit trail, and a protected production release.

### Separation and acceptance criteria

- Separate data models, policies, credentials, lifecycle states, and evidence ledgers for compliance monitoring and strategy research.
- Never share or infer Pivex account credentials. No browser automation to place trades or evade platform rules.
- Challenge rules are configurable and versioned by product, account type, add-ons, and effective date; do not hard-code old values as universal truth.
- Risk engine must fail closed on stale/missing equity, fees, timezone, trade history, or account-stage data.
- Add boundary tests at just below, exactly at, and just above each threshold; include open positions, fees, partial closes, UTC day rollover, negative/zero profits, withdrawals/adjustments, and missing records.
- Use an internal safety buffer below any third-party maximum loss threshold. Never encourage trading to recover a breach or to force the profit target/consistency ratio.
- No wagering or betting execution. The existing Watchtower sports EV lane remains analytical-only.

## 5. Biomedical & Genomics pipeline

Reuse the existing:
- `buddy/bootcamp/biomed_study_engine.py`
- `data/bootcamp/biomed_genomics_tracks.json`
- existing Bootcamp source-rights, policy-gate, evidence-ledger, and sandbox infrastructure.

The current biomedical engine is an educational, synthetic/reference-sequence sandbox. It rejects PHI and identifiable human genomic data and requires item-level rights/provenance for reference sources. The current curriculum's division mapping is explicitly marked pending reconciliation with the live division registries. Do not silently assume IDs 48, 47, and 23 are authoritative until the canonical registry confirms them.

### Division responsibilities (subject to registry reconciliation)

- DreamHealth (requested division 48): health education, medical-literature literacy, anatomy/physiology concepts; never clinical decision-making.
- DreamScience (requested division 47): scientific method, molecular biology, reproducible computation, evidence appraisal.
- DreamBiotech (requested division 23): bioinformatics, synthetic sequence labs, biotechnology concepts, and simulated robotics/lab workflows.

### Pipeline stages

1. **Question and scope:** classify as educational, computational, literature review, or regulated clinical/human-subject work. Reject or route out any patient-specific diagnosis, treatment, prescribing, triage, or clinical decision.
2. **Source-rights gate:** require item-level SPDX/license evidence, canonical source URL, release/version, retrieval timestamp, checksum, rights-review ID, attribution, commercial-use permission, and withdrawal/expiry status. Do not infer commercial permission from public availability or repository membership.
3. **Privacy gate:** reject PHI, identifiable human genomic data, raw patient genomes, re-identification attempts, and unauthorized customer/clinical records. Synthetic sequences are the default. Reference data must have documented lawful rights and no prohibited personal data.
4. **Curriculum and task planning:** map approved learning objectives to original DreamCo lessons, labs, quizzes, and competency rubrics. Separate educational case studies from real clinical work.
5. **Isolated compute:** run deterministic CPU-first exercises in a network-disabled sandbox; resource limits, dependency lock, input validation, and output-size limits are mandatory. External tools require an independently approved adapter.
6. **Analysis:** support validated file parsing, sequence QC, reference versioning, alignment, variant representation, and reproducible bioinformatics only after method-specific validation. The current equal-length SNV comparison is not a general variant caller; do not describe it as one.
7. **Human/robot boundary:** robots may operate simulations only by default. Real wet-lab, human-subject, clinical, or regulated activities require qualified human supervision and applicable institutional, ethics, biosafety, privacy, and legal approvals.
8. **Evaluation:** test scientific correctness, parser robustness, reproducibility, provenance, privacy leakage, failure behavior, and interpretation boundaries. Require independent expert review for any higher-risk research workflow.
9. **Evidence:** record task ID, division, source manifest IDs, input/output hashes, tool and version, parameters, deterministic seed, runtime, test/evaluation outcomes, reviewer, and timestamp in the existing evidence system. Hashes are integrity checks, not signatures or proof of scientific truth.
10. **Release:** remain sandbox-only until source rights, privacy, security, reproducibility, division ownership, CI, independent review, and deployment telemetry are verified.

### Required genomics coverage

- DNA/RNA chemistry, replication, transcription, translation, codons, inheritance using synthetic examples;
- FASTA/FASTQ parsing and quality checks;
- reference provenance, coordinate systems, alignment concepts, SNV/indel distinctions and variant normalization;
- gene expression, molecular biology, protein sequence/structure concepts;
- reproducible computational biology and scientific-literature appraisal;
- synthetic sequencing/sample-tracking simulations;
- ethics, consent, privacy, data minimization, biosafety, and limits of inference.

No patient risk scoring, genetic diagnosis, treatment recommendations, pharmacogenomic prescribing, clinical variant interpretation, or medical-device claims are in scope.

## 6. Cross-workstream integration contracts

| Boundary | Required behavior |
|---|---|
| Buddy router → Watchtower | Route by canonical capability ID; authenticated tenant context; scoped task; explicit approval; receipt |
| Buddy router → Pivex Companion | Read-only account data; explicit import/connection; rule-version binding; no order tools |
| Buddy router → Sovereign Trading Intelligence | Research/paper-trading sandbox; separate risk policy; no live order route |
| Buddy router → Biomedical pipeline | Educational scope; rights/privacy gate before data reaches compute; sandbox-only |
| Dream Brain → all workstreams | Store approved project knowledge and evidence references; do not ingest sensitive source data or private records without explicit authority |
| Command Center → all workstreams | Display evidence-backed states and blockers; no static snapshot presented as live telemetry |
| CI → all workstreams | Deterministic offline tests, schema validation, security checks, and explicit skip/block reporting for external integrations |

## 7. Production release checklist

A workstream is production-verified only when all applicable items are evidenced on the exact release candidate:

- [ ] canonical registry and ownership reconciled;
- [ ] contracts and schemas validated;
- [ ] focused tests and regression tests pass;
- [ ] repository-wide required checks pass;
- [ ] security/privacy/rights review completed;
- [ ] secrets stored only in approved secret management;
- [ ] authentication, authorization, tenant isolation, and audit verified;
- [ ] provider terms and data-use rights reviewed;
- [ ] sandbox and failure-injection tests pass;
- [ ] external integration contract tests pass;
- [ ] protected deployment approval and rollback tested;
- [ ] live smoke tests and telemetry verified;
- [ ] user-facing status and residual limitations accurately published.

A missing check is a blocker, not a reason to weaken the gate.

## 8. Execution order

1. Inventory and reconcile current main, open/merged PRs, source files, tests, division IDs, capability IDs, and workflow owners.
2. Keep #19270 merged implementation; wire it into Buddy and the existing Watchtower scheduler only after tenant isolation and approvals are proven.
3. Implement the Pivex compliance profile as read-only and versioned; keep Sovereign Trading Intelligence isolated and simulation-first.
4. Harden and test the existing biomedical/genomics pipeline; reconcile division ownership and add method-specific validation before expanding analysis.
5. Add cross-workstream integration tests and evidence contracts.
6. Run focused tests, full repository checks, security review, sandbox verification, integration tests, and live smoke tests.
7. Open a separate implementation PR for each independently reviewable workstream after evidence exists. Keep this consolidation document as the shared contract.
8. Owner reviews and merges; no automatic production enablement.

## 9. Known gaps at consolidation time

- The merged #19283 review also recorded a P1 reference-sequence validation concern: the reference baseline needs independent origin, manifest, eligibility, and rights verification; the course-track registry test expectations need updating. Follow-up is tracked in #19286 and must be fixed before expanding reference-data use.
- The Pivex implementation is tracked separately in #19287; no Pivex connector or compliance calculator is claimed by this consolidation.
- The #19270 Buddy/Watchtower and provider integration work is tracked in #19288.

- PR #19270 is merged, but its own description states that concrete provider adapters, authenticated Buddy orchestration, scheduled execution, secure reviewed document workflows, tenant isolation, and production verification remain.
- The current Pivex work was specified in conversation; this document does not claim a Pivex connector, live account integration, or completed trading compliance software exists.
- The biomedical/genomics engine and curriculum files exist, but their presence does not prove all tests pass, clinical review, real laboratory integration, or production readiness. The curriculum itself marks division mapping as pending registry reconciliation.
- No real model training, clinical validation, wet-lab execution, broker execution, provider onboarding, or production deployment is claimed by this document.


## 10. Biomedical sequence-ingestion contract and unresolved ownership

The current biomedical sequence sandbox accepts only explicitly declared synthetic inputs or reference inputs accompanied by an item-level, immutable, rights-reviewed source manifest. It rejects patient/PHI and identifiable-human-genome sources, does not persist raw sequence payloads in its evidence ledger, and records content hashes and task receipts only.

The sequence parser implementation adds bounded FASTA and strict four-line FASTQ parsing. FASTQ quality is interpreted as Phred+33, sequence and quality lengths must match, optional minimum-quality thresholds are enforced, and malformed/duplicate records are rejected. Parsing receipts contain record identifiers, lengths, quality summaries, and hashes—not sequence or quality strings. The parser is educational infrastructure, not a clinical variant caller or a validated production aligner. Unequal-length comparisons remain blocked until a separately validated alignment/variant workflow is integrated.

**Division ownership is intentionally still blocked.** The requested curriculum IDs are DreamHealth 48, DreamScience 47, and DreamBiotech 23. The current canonical MasterBot registry instead lists DreamHealth 25, DreamScience 30, and DreamLegal 23; DreamBiotech is not a canonical MasterBot entry. The proposed curriculum also lists DreamBiotech at a different lane number. No biomedical lesson, dataset, model, or evidence receipt may be routed to those divisions until the canonical domain/MasterBot registries and owner approvals are reconciled. Do not silently rename DreamLegal, reassign IDs, or treat a proposed lane as approved.

This work does not establish real clinical validation, wet-lab integration, a live sequencing instrument, external provider connectivity, or model-weight training. Those remain separate evidence-gated acceptance items.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/bootcamp/biomed_study_engine.py](../buddy/bootcamp/biomed_study_engine.py); focused test: [tests/test_biomed_study_engine.py](../tests/test_biomed_study_engine.py).
