# Markdown-to-code traceability inventory

**Status:** Baseline map; semantic review remains partial  
**Generated:** 2026-12-06  
**Full path snapshot:** `reports/repository-markdown-inventory-2026-12-06.json`

## Inventory coverage

Recursive Git trees were read from the default branch of all 19 repositories returned by the authenticated DreamCo-Technologies organization listing. All returned trees reported `truncated: false`.

| Repository | Branch | .md / .mdx / .txt |
|---|---|---:|
| Dreamcobots | main | 2,103 |
| DreamCo-Command-Center | main | 23 |
| Dreamco | main | 6 |
| Ai-bots | main | 2 |
| demo-repository | main | 1 |
| dreamco-game-simulation | main | 1 |
| dreamco-rust-runtime | main | 1 |
| dreamco-cpp-inference | main | 1 |
| dreamco-c-embedded | main | 1 |
| dreamco-swift-platform | main | 1 |
| dreamco-kotlin-android | main | 1 |
| dreamco-go-cloud | main | 1 |
| dreamco-data-science | main | 1 |
| dreamco-robotics | main | 1 |
| dreamco-gpu-compute | main | 1 |
| dreamco-devops-infrastructure | main | 1 |
| dreamco-security-engineering | main | 1 |
| dreamco-industrial-automation | main | 1 |
| dreamco-language-labs | main | 1 |
| **Total** | **19** | **2,149** |

Snapshot totals: 1,951 `.md`, 198 `.txt`, and no `.mdx` files returned. It records repository, branch, path, blob SHA and byte size. This is a complete path inventory of the returned default-branch trees, not a semantic review of every file, all branches, inaccessible repositories, untracked files or private conversation transcripts.

## Existing traceability infrastructure

| Layer | Existing owner | Evidence / path | Next action |
|---|---|---|---|
| Conversation decisions | This register | `docs/CONVERSATION_APPROVAL_REGISTER.md` | Reconcile every accessible historic conversation and attach source references; unknown states remain unknown. |
| Markdown checklist | Existing audit | `docs/MARKDOWN_REQUIREMENTS_AUDIT.md`, `config/markdown-requirements-audit.json` | Regenerate against current main; prior 1,816 count is historical and not current. |
| Markdown gap audit | Existing tool | `tools/audit_markdown_implementation_gaps.py`, `config/buddy/markdown-implementation-gap-policy.json`, `reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md`, `.github/workflows/buddy-markdown-gap-audit.yml` | Validate current outputs, false positives/negatives and generated artifacts; do not hand-edit generated reports. |
| Structured capability compiler | Existing tool | `tools/markdown_capability_compiler.py`, `docs/MARKDOWN_TO_CAPABILITY_COMPILER.md`, `.github/workflows/markdown-capability-compiler.yml` | Keep explicit fenced-block-only compilation; link candidate IDs to tasks, tests and isolated execution evidence. |
| Requirement lifecycle | Buddy OS | `buddy_os/learning/requirement_traceability.yaml` | Extend records with source ref, approval state, repo owner, dependencies, PR, evidence and rollback. |
| Bot ownership | Canonical 65-MasterBot registry | Compiler validates owners against registry | Resolve 45/46/55/65 historic counts using registry data. |

## Media Studio requirement-to-code map

| Requirement | Canonical candidate | Existing code | Tests / workflows | Status / gap |
|---|---|---|---|---|
| Natural-language brief to scenes, shots, script and cues | Dreamcobots `media_studio` | `media_studio/services/storyboard_planner.py`; `media_studio/docs/STORYBOARD_PLANNER.md` | `media_studio/tests/test_storyboard_planner.py`; `.github/workflows/media-creator-pipeline.yml`; `.github/workflows/media-studio-tests.yml` | Planner is typed/provider-injected; its own doc says no production LLM provider is wired and it is not mounted into customer API. PARTIAL. |
| Authenticated storyboard-to-job submission | Dreamcobots Creator Studio | `buddy/server/creator_studio_api.py`; `media_studio/services/creator_pipeline.py` | `media_studio/tests/test_creator_studio_api.py`; creator-pipeline workflows | Typed job API exists; planner integration not yet wired. PARTIAL. |
| Approved voice/avatar bindings | Dreamcobots rights services | `media_studio/core/consent_policy.py`; `media_studio/core/consent_vault.py`; `buddy/media/consent.py`; `buddy/media/model_license_gate.py`; `buddy/media/provenance.py` | CAP-11 consent tests; `.github/workflows/cap11-media-studio-phase1.yml`; `.github/workflows/media-voice-studio-phase2.yml` | Trusted asset IDs only; recheck tenant, exact-file hash, purpose, expiry, revocation, commercial scope and model license. NOT AUTHORIZED from prompt text alone. |
| Final MP4 render and download | Creator Pipeline / verified renderers | `media_studio/services/creator_pipeline.py`; `media_studio/services/creator_renderers.py`; `media_studio/core/media_assembler.py`; Stage 08 director engine | Media pipeline and renderer tests; Stage 3 CI | Actual provider/model availability and end-to-end MP4 artifact retrieval need verification. UNVERIFIED E2E. |
| Ownership Certificate ZIP | Provenance / sellability boundary | `buddy/media/provenance.py`; `buddy/media/sellability_gate.py`; creator pipeline | Provenance/sellability tests and workflows | Inspected evidence does not yet establish a complete downloadable MP4 + certificate ZIP contract. Certificate must derive from actual rights, source, consent, model and artifact evidence. GAP TO VERIFY. |
| Production Media Studio UI | DreamCo-Command-Center | artifacts/dreamco-dashboard/src/pages/studio.tsx (planned — not in the repository yet); artifacts/api-server/src/routes/media.ts (planned — not in the repository yet); artifacts/api-server/src/lib/mediaProviders.ts (planned — not in the repository yet); lib/db/src/schema/media_jobs.ts (planned — not in the repository yet) | Command Center UI/API CI; media route tests to inspect | Existing UI has media kind/prompt and job history; it does not yet provide full storyboard editor, trusted voice/avatar picker, or MP4 + certificate ZIP. PARTIAL. |
| Legacy/static Command Center | Dreamcobots | `command-center.html`; `command-center/app.js`; `command-center/styles.css` | `tests/command-center-page.test.mjs`; `tests/command-center-persistence-contract.test.mjs` | Static fallback is not authenticated production Media Studio. Do not create a duplicate client/mesh_control_center.html (planned — not in the repository yet) until its owning app is confirmed. |

## Duplicate implementations to reconcile without deleting history

| Concern | Current candidates | Consolidation rule |
|---|---|---|
| Storyboard / shot planning | `media_studio/services/storyboard_planner.py`; `stages/08_media_studio/director.py`; `stages/10_media_studio/shot_planner.py`; `stages/10_media_studio/storyboard.py` | Use typed Creator Studio planner as application contract; retain Stage 08/10 as legacy/adapters until parity tests justify retirement. |
| Rendering / orchestration | `media_studio/services/creator_pipeline.py`; `stages/08_media_studio/core/director_engine.py`; `stages/10_media_studio/render_orchestrator.py` | One durable job lifecycle and consistent rights gate per operation. |
| Voice / identity | `buddy/media/consent.py`; `media_studio/core/consent_policy.py`; `media_studio/core/consent_vault.py`; `buddy/persona/custom_persona_studio.py` | One canonical identity/consent contract; storage adapters cannot weaken tenant, subject, file hash, purpose, expiry or revocation. |
| Command Center | Dreamcobots static `command-center.html`; separate Command Center React Studio page | Production creator UI candidate is authenticated React Studio; static UI remains a separate status/navigation surface. |

## Cross-repository efficiency contract

Every specialist repository should help Buddy through shared interfaces, not its own orchestrator:

1. Versioned capability manifest: canonical owner, task types, inputs/outputs, permissions, dependencies, health and evidence.
2. Stable task contract and idempotency key; async job IDs for long-running work.
3. Structured lifecycle events and trace IDs for queued/running/blocked/failed/succeeded states.
4. Honest resource, cost, latency, quality, model/license and offline-availability reporting.
5. Shared auth, consent, provenance, logging, retries, cancellation and error contracts.
6. Local unit tests in each repo; impact-based contract/integration tests from Dreamcobots.
7. Keep secrets and model/data artifacts out of Git; use immutable evidence references.
8. Independent build/version lifecycle per repo, with Buddy as cross-repo planner and policy gate.

## Required structured requirement fields

`requirement_id`, `source_type`, `source_ref`, `decision_date`, `approval_state`, `canonical_owner`, `repository`, `capability_id`, `implementation_paths`, `task_or_issue`, `dependencies`, `test_paths`, `workflow_paths`, `pr_refs`, `evidence_refs`, `status`, `rollback`, `last_verified_at`.

## Execution order

1. Regenerate and validate Markdown inventory/gap audit on current main.
2. Reconcile accessible conversation history and existing project notes into the approval register.
3. Freeze canonical media ownership and API contract before adding planner or UI code.
4. Add a natural-language adapter over StoryboardPlanner; asset IDs come from trusted server context.
5. Extend authenticated Command Center Studio UI/API to submit storyboard-backed Creator Pipeline jobs.
6. Add verified MP4 retrieval and provenance-backed certificate ZIP.
7. Run cross-repository contract tests, then sandbox/E2E tests with synthetic identities first.
8. Verify live providers and deployment before any production-ready claim.


## Active PR dependency and overlap snapshot (2026-12-06)

This is a targeted review of PRs directly affecting Markdown governance, Buddy, Creator Studio, Command Center persistence, and model training. It is not yet a line-by-line reconciliation of every open PR returned by organization search.

| PR | Current metadata | Overlap / dependency | Reconciliation action |
|---|---|---|---|
| [#19185](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19185) | Draft; mergeable | This approval and inventory baseline | Review and merge before treating the register/snapshot as canonical. |
| [#19186](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19186) | Draft; mergeable | Adds natural-language planner facade and authenticated plan route; tests require the existing FastAPI/TestClient dependency chain | Keep separate from docs PR; verify media test dependencies and provider configuration before promotion. |
| [#19184](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19184) | Draft; mergeable | Adds FastAPI API extra, httpx development dependency, and dependency contract tests | Candidate dependency prerequisite for Creator Studio API tests; verify that the media-studio test workflow installs the declared extras. |
| [#19167](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19167) | Open; not mergeable | Overlaps #19162 in `.github/workflows/media-studio-tests.yml`, `media_studio/pyproject.toml`, and `media_studio/tests/test_creator_pipeline.py` | Consolidate with #19162; do not merge both independently. |
| [#19162](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19162) | Open; not mergeable | Same media CI files as #19167 plus separate CI-tooling repair | Split unrelated CI-tooling repair from the shared media dependency/test fix, then rebase one canonical media repair. |
| [#18975](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18975) | Draft; mergeable against feature branch | Base is `feat/cap11-consent-vault-phase1-20261201`, not main; that branch's foundation is represented by #18978 | Resolve and merge/rebase the CAP-11 base first; do not treat as mainline-ready. |
| [#18978](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18978) | Open; not mergeable | CAP-11 consent API, browser console, and media CI; overlaps media workflow and consent-vault owners | Reconcile against current main and #19167/#19162 before promotion. |
| [#19183](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19183) | Draft; mergeable | Command Center data explorer, persistence and recovery; changes Node routes and dashboard assets | Relevant to durable Command Center data, but not a substitute for the separate authenticated Media Studio API bridge. |
| [#19181](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19181) | Draft; mergeable | Overlaps #19178 in 54M recipe workflows, config, generator and training tests | Choose one canonical training recipe implementation after comparing acceptance gates; avoid merging both copies. |
| [#19178](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19178) | Draft; mergeable | Same 65-division native training workflow/config family as #19181 | Reconcile with #19181 and the unresolved shared-backbone vs independent-model decision before merge. |
| [#18993](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18993) | Draft; not mergeable | Reworks Markdown compiler and gap auditor files that already exist on main | Compare against main's compiler contract and keep only missing, tested integration changes. |

### Merge sequencing rules

1. Resolve same-file conflicts before asking the owner to merge any overlapping PRs.
2. Merge foundational dependencies before feature branches based on them; rebase dependent PRs to current main.
3. Do not merge duplicate training recipes, consent APIs, or media test workflow edits together without one canonical owner.
4. Recheck all dependent workflows after each merge; the pre-merge status of a dependent PR is not post-merge evidence.
5. PR mergeability metadata is not test evidence. At this snapshot, CI runs for #19185 and #19186 remain queued/pending; the PR review/MR issue gate has reported a `startup_failure` on #19186.


## Follow-up PR reconciliation — 2026-12-06

- [PR #19186](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19186) now contains the Buddy-facing `buddy/media/nl_script_writer.py` facade, optional original lyrics in the typed storyboard contract, authenticated `POST /api/buddy/creator/plan`, provider allowlist/paid-approval gating, and focused tests. It remains a draft; its Actions runs were queued/pending at the inspected snapshot. It is not yet mounted in a production Buddy host and does not render media.
- [PR #19184](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19184) is the focused API test dependency repair (FastAPI/httpx). Keep this dependency separate from feature logic and verify its exact-head tests before relying on the API test suite.
- [PR #19185](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19185) is the canonical approval-register and 2,149-file repository path-inventory baseline. Do not maintain parallel approval registers or duplicate inventories; merge unique reconciliation notes into this branch.
- [PR #19183](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19183) is the Command Center persistence/data-explorer draft. It does not implement the service-to-service Buddy Creator API bridge or prove backup/restore readiness.
- The actual Command Center production UI candidate is DreamCo-Command-Center:artifacts/dreamco-dashboard/src/pages/studio.tsx (planned — not in the repository yet); its current API surface is artifacts/api-server/src/routes/media.ts (planned — not in the repository yet) and artifacts/api-server/src/routes/biometric.ts (planned — not in the repository yet). The current page supports generic media prompt/jobs and a broad consent acknowledgement, while biometric enrollment is a separate self-enrollment path. Do not treat the generic checkbox or a user's own enrollment as authorization to clone a different person's voice.
- The cross-repository media integration must establish a verified server-to-server identity mapping between Command Center's authenticated `req.user.id` and Buddy's `AuthenticatedPrincipal`, reconcile the Command Center biometric enrollment ledger with CAP-11 consent grants, and recheck rights/revocation in CreatorPipeline. Do not pass client-supplied asset IDs or owner IDs as trusted identity.
- Final MP4 download and an ownership/provenance certificate ZIP remain unverified. The certificate must be a factual evidence package, not a promise of legal title or ownership transfer. It must be generated only from actual rendered artifacts, output hashes, approved model/checkpoint revisions, asset provenance, applicable consent receipts and attribution obligations.


## Inventory and planner safety review addendum — 2026-12-06

- The 2,149 path records contain **2,130 unique Git blob SHAs**: 19 repeated-content entries across 19 duplicate SHA groups. This is exact byte-identical Git blob reuse, not evidence that the corresponding files are duplicate implementations. Preserve the paths and review owners before any deduplication.
- The current Command Center media routes use authenticated user sessions, but the generic `consent: true` media checkbox is a user acknowledgement, not a subject-specific CAP-11 grant. The biometric API currently supports a user's own active enrollment and revocation; it is a separate ledger from Buddy's CAP-11 `ConsentPolicyStore`. A cross-service resolver must bind the authenticated subject, tenant, modality, exact source hash, use purpose, expiry and revocation before returning trusted asset IDs.
- Review of the #19186 planner branch identified a provider-boundary risk: the original `BuddyStoryboardProvider` labeled every prompt `data_classification="public"` and trusted any non-empty paid approval ID. PR #19203 adds mandatory injected classification, scoped paid-approval and usage-settlement contracts; it binds checks to the authenticated tenant/user and exact provider/model, rejects non-public data, requires unrevoked/unexpired approval with a positive reserved budget, and records usage after success or failure. This is a code-level fail-closed mitigation only: no production verifier/ledger is configured or proven live, so external provider calls remain unavailable until those trusted services are wired and independently tested.
- The Command Center UI/API integration should be a separate cross-repository PR after the Buddy planning route's host mount and identity/consent bridge contracts are reviewed. Do not pass a client-selected asset ID directly to Buddy or claim that a generic media checkbox authorizes another person's voice or likeness.


## Specialist repository federation and taxonomy reconciliation — 2026-12-11

- The canonical division structure is **65 stable MasterBot identities** (45 primary domain divisions plus 20 shared-platform MasterBots) and **55 separate domain-specialist model profiles**. The approved crosswalk records 45 exact-name primary mappings and 10 collaborator mappings. A collaborator mapping does not merge model identity or training lineage.
- The canonical model target is **120 independent full-weight models**, each exactly **54,342,144 measured trainable parameters**. APR-020 supersedes APR-019's 65-only, 45,000,000-parameter decision and the earlier shared-backbone/adapter proposal. Each model needs its own tokenizer, rights-cleared data lineage, private holdout, training run, checkpoint, benchmark, endpoint and release evidence.
- The connected organization inventory currently exposes 19 repositories. The 14 language/platform engineering repositories are not substitutes for the 14 dedicated Buddy specialist assistant repositories (dreamco-buddy-core, dreamco-onet-classifier, dreamco-curriculum-forge, dreamco-fcc-delta-sync, dreamco-reverse-architect, dreamco-data-foundry, dreamco-model-foundry, dreamco-division-evaluator, dreamco-edge-runner, dreamco-repo-sentinel, dreamco-ci-autofixer, dreamco-pr-auditor, dreamco-sandbox-executor, and dreamco-portal-gateway). Their absence is tracked in issue #19279.
- The specialist federation registry currently records five merged capability-manifest PRs, nine open manifest PRs, and one additional Industrial Automation implementation PR. All 14 engineering specialists remain runtime-unverified until dispatch receipts, sandbox execution and production evidence are independently verified. Media Studio remains catalogued within Dreamcobots and is not dispatchable as a standalone specialist repository.
- Mapping, manifests, and green repository CI do not establish trained weights, Buddy execution, sandbox verification, or production readiness. Keep the lifecycle evidence-gated and preserve the distinction between repository implementation and live integration.
