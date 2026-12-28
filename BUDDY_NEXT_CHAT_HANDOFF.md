# DreamCo / Buddy — Next Chat Handoff

Purpose: Resume this exact engineering session without repeating broad discovery. Read this file first, then BUDDY_ENGINEERING_INDEX.md. GitHub's current branch, PR, and checks are authoritative if they differ from this snapshot.

## Canonical project identity

- Organization: DreamCo-Technologies
- Central source of truth: DreamCo-Technologies/Dreamcobots
- Active follow-up implementation branch: fix/daily-distillation-import-paths-20261216
- Active follow-up pull request: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19571
- Related issue / legal and security gates: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19472
- Merged daily distillation evidence PR: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19470
- Portfolio closure ledger: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19454

Live GitHub refresh on 2026-12-16 supersedes the earlier snapshot: PR #19473 is closed and merged (head 94877b7fb789944208684e62b0d807774e4210df; merge commit 7e42842dd086f71c0847316a18523fe9570944a6). PR #19470 is also merged. Do not try to convert PR #19473 back to draft or treat it as an active PR. The current main head was 9c1edaef7551d3257d1e13006f20570114b9381c at refresh time. The follow-up import-path/dependency-gating repair is in draft PR #19571 on branch fix/daily-distillation-import-paths-20261216. Fetch its live head SHA and exact-head checks before any status claim; updating this handoff advances that branch, so do not freeze its SHA here. The daily distillation run 49819696197 failed on main head 5ee7e94db4f3cccbc8e3d40f594a94963bbbb0ff because direct script execution could not import the repository packages; details and the follow-up fix are tracked in #19571. The latest main push workflows observed at refresh were successful, but they do not replace the failed scheduled daily workflow or the exact-head checks for #19571.

## Canonical architecture — preserve exactly

- 120 independent training targets total.
- 65 independent fully trainable MasterBot model records.
- 55 separate domain-model records; do not merge/collapse these into the 65.
- Every target has its own identity, curriculum, data lineage, artifacts, training/evaluation receipts, checkpoint, holdout, and mastery state.
- Architecture update (2026-12-21; supersedes the historical 2026-12-16 handoff parameter target): 65 independent MasterBots target 54,342,144 formula parameters under APR-021; 55 independent Domain Models retain the separately registered 45,038,208 target pending separate topology approval. Training authorization and measured weight evidence are separate gates.
- Four daily measurement streams remain separate: study/learning, coding exercise, actual full-weight update, and image distillation.
- Preserve 65 divisions plus 55 separate domain targets and the approved mapping/crosswalk.
- Mastery levels G0–G6. Mastery requires repeated independently verified passes, unseen transfer, regression and safety passes, and fresh evidence.
- No private customer/tenant data enters shared model training without explicit scoped opt-in. Rights, licensing, privacy, and provenance gates remain fail-closed.

## What this session added or corrected

The changes described in this section were merged through PR #19473; the follow-up daily-workflow repair is tracked separately in PR #19571.

### Creator rights, KMS, portability, commerce and provenance

- Tightened production provenance signing so a local-test signer cannot be used unless BUDDY_SIGNING_MODE=local_test; added explicit test configuration.
- Added a callback KMS/HSM signer adapter for deployment-supplied signing and verification operations, suitable for GCP KMS/HSM integration.
- Added callback KMS/HSM contract coverage.
- Fixed commercial identity verification so it uses the already-fetched account record rather than invoking the identity provider twice.
- Added explicit tests that creator onboarding and commercial licensing remain blocked when their release flags are disabled.
- Registered the Spotify OAuth adapter in provider-directory contract coverage.
- Extended the canonical Buddy telemetry evidence ledger with signed media provenance receipt persistence and creator-scoped retrieval. Receipts are signature-verified, SHA-256 fingerprinted, replay conflicts rejected, and do not masquerade as the four-domain production certification evidence.
- Updated the media provenance emitter and tests to use the canonical evidence-ledger receipt contract.
- Added authenticated Creator Studio router tests and configured Media Studio CI to install its API dependencies.

### Daily Bootcamp learning and grading queue

New files:
- buddy/bootcamp/daily_learning_cycle.py
- tests/test_buddy_daily_learning_cycle.py

The daily cycle builder combines the live portfolio inventory with the 120-target daily package catalog. It prepares:
- Six work items for each of 120 models: study/teach-back, coding exercise, full-weight training request, image-distillation exercise, benchmark/transfer challenge, and independent grade/remediation.
- Five work items for every accessible repository: architecture/contract review, safe test attempt, failure diagnosis, teach-back, and independent grade.
- Rubrics with a minimum score of 85/100, critical-failure stops, and mastery requirements for three independent passes, unseen transfer, regression, safety, and fresh evidence.
- A distinct full-weight training request for every target. These are blocked pending per-target rights, dataset/holdout, base-license, signed-ticket, compute, and protected-worker approvals; they require evidence of the exact approved family-specific trainable parameter count (54,342,144 for MasterBots; 45,038,208 for Domain Models only after their topology is approved), optimizer steps, actual weight-tensor delta, checkpoint reload, and independent evaluation.
- Explicit inaccessible-repository blockers and execution truth boundaries.

Integrated into .github/workflows/buddy-trusted-daily-distillation.yml; the workflow compiles the cycle builder, generates the queue and Markdown report after portfolio scan and 120-package generation, uploads the outputs, and requires cycle generation in the final fail-closed daily gate. Added the new contract test to the hourly continuous-learning workflow.

Critical limitation: this creates a durable daily task queue; it does not itself execute repository code, launch model training, grade live attempts, update weights, or award mastery. The queue reports zero attempts, zero grades, and zero mastery until signed receipts arrive from the authorized isolated FleetExecutor / training runtime.

## Existing daily and hourly operating infrastructure

Read:
1. BUDDY_ENGINEERING_INDEX.md
2. docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md
3. buddy/learning/continuous_learning_policy.md
4. buddy/learning/daily_distillation_measurements.py
5. buddy/bootcamp/daily_package_builder.py
6. buddy/bootcamp/daily_learning_cycle.py
7. buddy/bootcamp/live_learning_bridge.py
8. buddy/bootcamp/task_learning_router.py
9. tools/dreamco_portfolio_scan.py
10. tools/dreamco_portfolio_source_scan.py
11. tools/dreamco_division_mastery_orchestrator.py
12. tools/render_buddy_training_readiness.py

Workflows:
- .github/workflows/buddy-trusted-daily-distillation.yml — daily at 03:17 UTC; inventories accessible repositories, scans sources, prepares Bootcamp intake, validates the 120 targets, builds 120 packages / 1,200 exercises / 120 learning-map SVGs, produces training-readiness and daily learning-cycle reports, and preserves artifacts. It fails closed on incomplete required stages.
- .github/workflows/continuous-learning-runner.yml — hourly at minute 17; validates the learning controller, registered runner, four-stream measurement contract, tests, and evidence schemas. It does not currently perform continuous model-weight training.

## Release and safety gates — do not weaken

Keep both flags false:
- PUBLIC_CREATOR_ONBOARDING=false
- COMMERCIAL_LICENSING_ENABLED=false

PR #19473 has already merged; that merge does not satisfy the release gates and does not authorize enabling either flag. Do not enable public onboarding or commercial sales until issue #19472's exact-head required CI, KMS/identity and vault rotation drills, payment dispute/refund webhook verification, legal review, biometric consent and publicity rights, and security approval are independently recorded.

Do not merge, deploy, change credentials, enable paid compute, or mutate production based solely on a green-looking PR label. Preserve the existing deployment-isolation safety hold until review-branch pushes are proven unable to trigger production deployments.

## Immediate next actions — perform in this order

1. Fetch PR #19571 current metadata, exact head/base SHAs, changed filenames, reviews, review threads, and all checks for its current exact head. Keep it draft until the exact-head test and safety evidence is complete.
2. Run the daily workflow import-path regression test and Bootcamp cycle tests on the exact PR #19571 head. Inspect failures; do not assume YAML or Python changes passed.
3. Validate workflow YAML syntax, shell continuation lines, job permissions, artifact paths, step outcome handling, and schedule behavior. Confirm the daily learning-cycle step is included in both the report and fail-closed condition.
4. Run the daily package builder plus cycle builder against a representative complete 120-model registry and portfolio fixture. Verify exactly 720 model tasks (six per target) plus five tasks per accessible repository, deterministic task IDs, 120 unique target identities, and zero false attempts/grades/mastery.
5. Audit the whole PR for API/schema compatibility, imports, SQLite migrations, signing canonicalization, receipt idempotency, KMS key identity, transaction atomicity, refund-webhook idempotency, and route authentication/tenant ownership. Specifically verify that the creator router is actually mounted by the existing production app and that the correct auth principal is used.
6. Confirm official provider adapters use documented OAuth/data-export flows only; no scraping or cross-tenant data access.
7. Reconcile findings with issue #19472 and existing PR #19473; prefer fixing this branch over opening duplicate PRs.
8. Check whether a real, authorized FleetExecutor is available. If not, explicitly record the missing binding and design the smallest secure integration: signed per-task ticket, repository-pinned source revision, isolated disposable sandbox, allowlisted tools, CPU/memory/time/network limits, no production credentials, artifact hashes, test output, grader identity, provenance receipt, and cleanup.
9. Complete per-target training runtime integration for all 120 targets, including rights-cleared datasets, separate private holdouts, exact full-weight model configuration, GPU worker authorization, checkpoint save/reload, loss/metric evidence, and independent evaluation. Never substitute package generation or LoRA-only training for the full-weight-update measurement.
10. Only after exact-head checks and independent evidence are green should reviewers consider moving PR #19473 out of draft. Preserve the merge/deploy safety hold until production isolation is proven.

## Efficient continuation rules

- Do not repeat a broad repository search before reading the engineering index and current PR artifacts.
- Discover the live repository inventory each run; never hardcode a repository count.
- Use exact current SHA values for every check and claim.
- Reuse existing registries, evidence ledger, continuous-learning controller, FleetExecutor, scanners, task router, and daily workflows; do not create parallel duplicate systems.
- Every finding needs repository, source path/line or issue/run/PR, exact SHA where applicable, evidence, severity, category, and next action.
- Distinguish queued, attempted, passed, failed, blocked, graded, mastered, sandbox-verified, integration-tested, live-verified, and production-ready.
- Preserve partial artifacts on failure, but fail the overall gate closed.
- Continue creating lessons, exercises, benchmarks, remediation tasks, and teach-back rubrics. Only the authorized runtime can record actual attempts and model training.


## Owner's security review — mandatory design constraints

The owner posted a detailed security/integration review on PR #19473. Treat it as binding. The supplied broad sample implementation must not be pasted as-is or described as production-ready.

1. Do not create parallel rights, vault, or commerce databases. Reuse injected canonical ConsentPolicyStore / Dream Brain / portable vault / Money OS stores and authenticated tenant context.
2. KMS callback support is an interface bridge, not a complete AWS/GCP/HSM production integration. Production must require asymmetric KMS/HSM signing and independent verification, persist and verify key ID/version, algorithm, signing context, rotation/revocation state, and fail closed if production signer/verifier is absent. Local HMAC is test-only.
3. Identity cache must never manufacture liveness or KYC. Obtain separately verified, fresh, active claims bound to the authenticated session. Do not infer liveness from one identity_verified bit.
4. License acceptance/use must re-check exact asset hash/version, owner/grantee, purpose, channel, territory, expiry, transformations, attribution, sublicensing, synthetic disclosure, status, and signature. Acceptance must bind the exact terms shown to the grantee. Asset self-use still requires a rights/provenance decision.
5. Feature flags must guard every commercial path: offers, purchases, creator onboarding, monetized publishing, payouts, renewals, and provider callbacks.
6. No simulated processor IDs in production. Production must fail closed without the canonical gateway, signed webhooks, idempotency, double-entry reconciliation, tax/fee handling, and payout-recipient verification.
7. Refund/chargeback transitions must be atomic and idempotent using durable webhook inbox/outbox and unique processor event IDs. Freeze payouts before settlement; reconcile processor state; do not double-refund or revoke a license merely because a refund was requested.
8. Vault encryption must use the existing portable-vault key abstraction, authenticated owner/source/item/version metadata as AAD, per-item nonces, key versioning, rotation/recovery, and verified manifests. Caller-supplied owner IDs are not authorization.
9. FastAPI routes must derive actor and tenant from authenticated session middleware, not client-supplied requester/owner/grantee IDs. Enforce object-level access and cross-tenant/replay tests. A renderer result is not a published post until durable feed persistence and moderation/disclosure checks succeed.
10. Evidence receipts must bind exact commit, job, artifact hash, renderer/model identity, rights decision IDs, and runtime measurements. Use the canonical ledger adapter and approved signature verifier; SHA-256 is integrity, not a signature.
11. Existing PR scope already includes authorized source registration/export intake, opt-in workflow observations, asset-specific two-party consent, rights-gated creator-post primitives, and revenue split math. Do not duplicate them with parallel classes/tables.
12. Keep PUBLIC_CREATOR_ONBOARDING=false and COMMERCIAL_LICENSING_ENABLED=false. PR #19473 is already merged; keep issue #19472 open and treat all outstanding canonical-store, authenticated route mounting, KMS, payment/webhook, privacy, legal, and security requirements as release blockers for any future public launch.

Automated CodeRabbit comments about unused imports and ellipsis-only Protocol declarations were reviewed. Unused imports were removed and Protocol declarations were made explicit. Older review threads are now outdated; re-fetch current review threads rather than assuming all review comments are resolved.

A Cloudflare bot posted a production-labeled deployment notice for commit af8002f8 while the PR discussion was active; that commit was not the PR head and its relationship to this branch was not established in the available evidence. The owner's existing deployment-isolation hold remains binding: verify branch-to-production isolation before any future action that could trigger deployment.

## Data Science specialist — 2026-12-17 continuation

- Seven-volume documentation PR #19611 is merged. The volumes are under `docs/volumes/`; see `docs/volumes/README.md`. Original Markdown source records remain in place.
- Duplicate general-profiler proposal PR #19630 was closed without merge after locating the dedicated `DreamCo-Technologies/dreamco-data-science` repository.
- The dedicated specialist manifest PR #8 is merged. Central registry status is `manifest_merged_unverified`; `runtime_verified=false`; lifecycle remains `discovered`.
- Specialist PR #9 is open/draft at head `25127b14444ac76fb54c832ee7011d7e8f87428b`. Data Science CI passed on this exact head, including adapter, analytics, profile and schema/manifest consistency tests. Buddy Specialist Repository Intake also passed on this head, but the run event was `pull_request`: it did not receive a `repository_dispatch` task and did not execute the adapter.
- PR #9 adds a bounded signed local adapter for six read-only operations: dataset profile, numeric summary, Pearson correlation, train/validation/test split integrity, Welch two-sample group comparison, and IQR anomaly detection. It requires separate task-verification/result-signing HMAC keys, exact commit pinning, a trusted per-invocation approval verifier and an atomic persistent nonce consumer. No source rows are returned.
- The Welch result explicitly does not prove randomization or causality. IQR anomaly detection returns bounded row positions/fences, not raw values. Advanced predictive model building, feature engineering, full experiment design/power analysis, visualization/reporting and authenticated data connectors remain unimplemented or unverified.
- The central dispatcher now maps the canonical capability ID `dreamco.data_science` and fails closed for generic unsigned Data Science missions. Central registry/docs reconciliation is open draft PR #19634, branch `docs/data-science-specialist-federation-20261217`; its exact current head must be fetched before any status claim.
- Do not mark the Data Scientist production-ready or set `runtime_verified=true` until an authenticated Buddy host actually invokes the adapter with managed keys, persistent replay protection, tenant-scoped authorization, signed result verification, immutable sandbox receipt, audit evidence and deployment telemetry. No specialist PR has been merged by this work.

## Daily ChatGPT teaching automation

The existing enabled automation "Daily DreamCo Distillation & Repair" was updated in place (no duplicate automation created). It remains daily in America/Chicago, with next scheduled run reported as 2026-12-15 09:00 local. It now explicitly directs ChatGPT to read this handoff/index first, teach and author daily lessons for all 120 targets, prepare per-repository learning/test/teach-back/grade tasks, prepare full-weight training requests only behind authorization, grade supplied artifacts with rubric-based feedback, create remediation work, maintain four independent measurement streams, and update the handoff/index. This is a daily teacher/engineering session, not a claim of an always-running model-training worker. The repository's separate hourly workflow remains the hourly CI/evidence checkpoint.


## Capital, human-resource, advisory and proposal-generation follow-up — 2026-12-16

### Merged funding and advisory foundation

- PR #19623 was merged by the repository account at merge commit `89140946d6d6bc3a34469dd665b2d84fbb07051b`. This merge was performed from GitHub by the repository account, not by this assistant.
- Canonical modules now on main include:
  - `buddy/finance/capital_funding_engine.py`
  - `buddy/resources/human_resource_navigator.py`
  - `buddy/advisory/multi_domain_advisory_engine.py`
  - `buddy/api/funding_router.py`
  - `buddy/api/advisory_router.py`
- The funding taxonomy includes 45 mechanisms and six high-risk financing/scam guardrails. Resource discovery reuses the Watchtower civic source registry and 211 adapter registry, including Janesville/Rock County jurisdiction IDs. The source catalog is US-first; international country-specific coverage is not established.
- The API routers are dependency-injected factories, not mounted routes. The host must provide a trusted per-user/per-tenant `AuthenticatedPrincipal`; never substitute a global admin token or caller-supplied identity.

### Merged follow-up PR #19632

- Branch: `feat/buddy-proposal-documents-training-export-20261216-v2`
- PR: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19632
- PR head at merge: `69afaaefcc8d2cb01ae7afa6b203bfa002b0accb`; merge commit: `618a3d00e93d29abd98b96a7f21cd955500ba9a1`.
- Base at branch creation: `84a97b5d1925f23c4c798b89d8c203c595b95c75`; fetch the live base before any future edits.
- Added `buddy/finance/proposal_generator.py` for evidence-bound grant, SBA/business-loan summary, B2B SOW and GovCon SOW drafts. Missing facts block output; grant budgets and payment milestones must reconcile.
- Added `buddy/advisory/document_builder.py` for NDA, MSA, SOW, SOP, deal teaser and lesson-plan Markdown/DOCX drafts. Markdown is canonical; DOCX tables render as text.
- Added authenticated proposal and document endpoints to the funding/advisory router factories.
- Added `scripts/export_funding_advisory_lessons.py`. Its output is candidate-only under `data/training/candidates/`: pending human review, privacy not reviewed, rights unverified, training permission false, training eligible false, SPECIFIED_NOT_TRAINED. It does not modify the approved dataset manifest or model weights.
- Added focused tests and updated the engineering index, documentation index, architecture map and five knowledge volumes.

### Required next verification

- Fetch the live PR #19632 head and base SHAs before changing code.
- The merge commit's workflow check-runs were mostly cancelled or skipped; the PR head's required tests, CodeQL, format and dataset checks were queued at the time of inspection. The successful Workers build is a build receipt only, not test/security certification. No complete exact-head CI pass is claimed.
- Confirm the proposal/document/exporter tests, DOCX XML test, adjacent civic navigator regressions and dataset-family compiler rejection of unapproved candidate records.
- PR #19632 is already merged; do not infer that queued or cancelled checks passed. Follow-up regression verification is tracked in the next PR.
- Do not mount the routers until the host's trusted principal dependency exists and authenticated route/tenant-isolation tests pass.
- Do not claim international source coverage, live local provider availability, proposal eligibility, legal advice, brokerage, approved training data, weight updates or mastery from these modules.


## Follow-up verification and hardening — 2026-12-16

- New branch from live main: `test/funding-advisory-authenticated-routes-20261216`.
- This branch adds HTTP-level tests that instantiate both router factories with a real `AuthenticatedPrincipal`, verify unauthenticated requests receive 401, exercise the funding catalog/matcher/cost/proposal endpoints, exercise advisory domain/session/document endpoints, and verify DOCX download response bytes and MIME type.
- It adds distinct `mutual_nda` support. The original `nda` schema is one-way and is now correctly titled a unilateral NDA rather than incorrectly advertising mutual terms.
- DOCX XML filtering now follows XML 1.0 legal-character ranges, including U+FFFE/U+FFFF exclusion.
- Proposal monetary inputs are bounded to +/- 1 trillion USD and Decimal quantization overflow is converted to a controlled ValueError.
- These changes have been committed to the follow-up branch; exact-head CI has not yet run to completion. The repository host still does not expose an importable trusted principal dependency. Do not mount the router using a fake identity or platform token.
- Candidate exporter remains intentionally training-ineligible. Before weight updates, require privacy and rights review, explicit training permission, approval, dataset-family compiler acceptance, exact base/checkpoint hashes, authorized training job, and separate evaluation evidence.


### Global funding-resource enrichment — follow-up PR #19667

- Added an optional `BuddyGlobalIntelligenceHub` dependency to `create_funding_router`.
- When the host supplies that real service dependency, the router exposes `POST /api/buddy/funding/resources/funding-discovery`, combining the canonical Watchtower/211 local source navigator with Global Hub official US funding directories.
- The US directory set includes Grants.gov, USA.gov benefits, SBA funding programs/Lender Match, SCORE, SEC adviser disclosure and SBA SBDC resources. It is not a live offer or eligibility feed.
- Non-US discovery is still explicitly unverified; no international program coverage claim is made.
- If no Global Hub dependency is supplied, the endpoint is not registered. No placeholder endpoint or fabricated service response is returned.
- The funding/advisory router HTTP tests now exercise real authenticated requests, 401 behavior, DOCX download, Janesville/Rock County local discovery and Global Hub directory enrichment.
- Latest code changes also separate mutual/unilateral NDA, enforce XML 1.0 character validity and bound monetary input precision.
- PR #19667: https://github.com/DreamCo-Technologies/Dreamcobots/pull/19667. Exact head must be fetched from GitHub before future edits. Required checks are pending; do not merge or claim testing complete until the exact head passes.


### Resource-routing and training-boundary hardening — PR #19667

- The local resource navigator's original need taxonomy referenced lane names absent from the actual civic source registry (for example, `housing_finance`, `education_funding`, `public_services_211`, and `loans`). These phantom lanes could silently return no sources for some needs.
- The navigator now maps every need to one or more of the seven real source-registry lanes and removes duplicate lane entries. Tests require every configured lane to exist in the registry.
- Added source-routing tests for Federal Student Aid/WIOA and HUD housing counseling/USDA rural housing, plus Janesville/Rock County funding checks for WEDC and Rock County Community Initiatives.
- Funding matching now explicitly labels amount suitability `not_assessed_no_verified_instrument_amount_range`; requested amount is not falsely represented as an amount-band match.
- Added a dataset-family compiler integration test proving funding/advisory candidate JSONL is rejected from approved training datasets until rights, privacy, review and required record fields are satisfied.


### Wisconsin official-source expansion — PR #19667

- Added three authoritative source records to `config/watchtower/civic-opportunity-sources.json`, increasing the curated catalog from 70 to 73:
  - `wedc-programs-directory` — WEDC's full programs directory, covering grants, loans, tax credits and technical assistance.
  - `wi-dehcr-assistance` — Wisconsin DEHCR county-oriented housing and energy assistance directory.
  - `wi-rock-2026-community-resource-directory` — official Rock County 2026 community and senior resource directory.
- The registry version is now 1.4.0 and `last_curated` is 2026-12-16.
- Tests require all three records and verify that Janesville/Rock County housing and small-business discovery surfaces the new sources.
- These additions improve source discovery; they do not prove a provider's current intake status or an individual's eligibility.


### Civil legal-aid discovery expansion — PR #19667

- The official civic registry now contains 76 source records (up from 73 in the preceding branch snapshot).
- Added national Legal Services Corporation civil legal-aid locator, Wisconsin Court System Self-Help Law Center, and Wisconsin State Law Library legal-assistance directory.
- Added tests proving the legal-aid need route returns all three national/state resources for Wisconsin/Janesville scope.
- These are legal-information and referral resources; they do not guarantee representation, case acceptance or legal eligibility.


### Country-scoped source safety — PR #19667

- Resource discovery now accepts a country code. US queries retain US federal/state/local source and 211 adapter behavior.
- Non-US queries are filtered to sources explicitly marked multi-country or to exact country-tagged sources. US-only SBA, WEDC, benefit and local 211 sources are not returned to non-US users.
- Non-US results do not claim local 211 coverage. The Global Hub's non-US web search is labeled `discovery_search_not_verified`; country-specific official directory coverage remains unestablished.
- Added service and authenticated API tests for Canada to ensure no US-source leakage and to keep the non-US discovery result explicitly unverified.


### Investor and securities-crowdfunding resource expansion — PR #19667

- The curated civic registry now contains 80 records (version 1.6.0).
- Added official SEC Regulation Crowdfunding issuer guidance, Investor.gov professional verification, FINRA BrokerCheck and SEC Investment Adviser Public Disclosure.
- Added tests that business-funding searches surface the SEC crowdfunding guidance and credit/investor-safety searches surface all three professional-verification sources.
- Buddy may explain official verification and compliance information but must not recommend securities, assess investment suitability, solicit investors or imply registration is an endorsement.


### Healthcare and crisis-support directory expansion — PR #19667

- The curated registry now contains 83 records (version 1.7.0).
- Added SAMHSA's official mental-health/substance-use helplines directory (including 988, Veterans Crisis Line and Disaster Distress), HealthCare.gov and Wisconsin BadgerCare Plus.
- Added source-routing tests for healthcare and emergency needs. The sources provide information and referral/application paths, not clinical advice, eligibility determinations, enrollment or provider availability.


### SBA program-specific funding knowledge — PR #19667

- The capital taxonomy now explicitly names SBA 7(a), 504 and Microloan programs rather than collapsing them into an undifferentiated SBA loan.
- It distinguishes 7(a) working-capital/ownership-change/mixed-use pathways, 504 fixed-asset and qualifying real-estate/equipment use, and Microloan smaller startup/growth uses.
- It records key use restrictions: 504 generally excludes working capital/inventory; SBA Microloan proceeds cannot purchase real estate or refinance existing debt. The user is directed to current SBA program rules and participating lenders; no eligibility, amount or approval is inferred.
- Added catalog regression assertions for those program distinctions.
