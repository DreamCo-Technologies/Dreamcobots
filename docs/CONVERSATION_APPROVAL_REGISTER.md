# DreamCo conversation approval register

**Status:** Initial reconciliation baseline; not an exhaustive transcript certification  
**Generated:** 2026-12-06  
**Primary implementation repository:** DreamCo-Technologies/Dreamcobots

## Interpretation rules

This register separates explicit user approval from proposals, preferences, examples, exclusions and unresolved choices. A request to build a capability is not consent to use a real person's voice, face, likeness, private data, or copyrighted material. Assistant suggestions and Markdown content are not user approvals by themselves. This baseline is compiled from accessible project context and repository evidence; it does not certify that every past conversation has been semantically reviewed.

## Confirmed user direction

| ID | Decision | Status | Implementation consequence |
|---|---|---|---|
| APR-001 | Dreamcobots is the primary source of truth; inspect other repositories and port useful capabilities deliberately, not blindly. | APPROVED | Canonical contracts and cross-repo ownership must be explicit. |
| APR-002 | Prepare reviewable PRs; user manually merges. | APPROVED | No direct merge to main; include tests, evidence and rollback notes. |
| APR-003 | Preserve valuable historical documents, code, bots and architecture. | APPROVED | Inventory and classify before consolidation; no mass deletion. |
| APR-004 | No fake tests, training, integrations, provider availability, deployments or production claims. | APPROVED | Evidence controls status; mocks/plans are not live execution. |
| APR-005 | Buddy is the user-facing planner/orchestrator for specialist repositories and capabilities. | APPROVED | Reuse shared routing, memory, policy, task contracts and telemetry instead of per-bot orchestrators. |
| APR-006 | Continue the 65-MasterBot / learning-division direction, with canonical ownership determined from registry data. | APPROVED DIRECTION | Resolve historic 45/46/55/65 counts from the current registry; do not hard-code. |
| APR-007 | Build DreamCo-owned creator/media capabilities so users can create creator content and videos. | APPROVED DIRECTION | Prioritize owned/local adapters, provider-neutral contracts, benchmarks, provenance and consent. |
| APR-008 | Build a one-sentence natural-language media planner producing scenes, script/dialogue or original lyrics, and cast bindings. | EXPLICITLY REQUESTED 2026-12-06 | Extend the existing StoryboardPlanner; do not introduce a second planner runtime. |
| APR-009 | Connect the planner to Command Center Studio with approved voice/avatar selection, style/genre selection, MP4 and ownership-certificate ZIP downloads. | EXPLICITLY REQUESTED 2026-12-06 | Extend the existing Studio UI and authenticated API; export only rendered, rights-cleared artifacts. |
| APR-010 | Make all repositories help Buddy operate more efficiently. | EXPLICITLY REQUESTED | Standardize manifests, task contracts, events, resource reporting, tests and impact-based integration. |

## Explicit exclusions / non-authorizations

| ID | Item | Status | Required handling |
|---|---|---|---|
| EXC-001 | DigitalOcean Managed Agents | NOT APPROVED; user said they only wanted to know who the provider was and has no account | Do not add as dependency or blocker. |
| EXC-002 | Cloudflare-dependent core implementation | EXCLUDED by prior user direction | Do not make Cloudflare a prerequisite for Buddy or media. |
| EXC-003 | Cloning a brother's or any real person's voice/likeness from the example prompt | NOT AUTHORIZED by the feature request | Require identity-specific, file-bound, purpose-specific, revocable consent and asset/model rights. A checkbox or mention in a prompt is not consent evidence. |

## Conflicts requiring owner-level resolution

| ID | Conflict | Safe interim resolution | Status |
|---|---|---|---|
| CON-001 | Shared ~45M backbone + 65 LoRAs vs 65 independent ~45M models vs older smaller-model recipes | Owner approved APR-019: 65 independent, fully trainable 45,000,000-parameter MasterBot models; shared-backbone/adapter is superseded and non-canonical. | RESOLVED — CANONICAL ARCHITECTURE APPROVED |
| CON-002 | 45 domain divisions + 20 platform bots vs historic 46/55/65 lane counts | Canonical registry is authoritative; preserve historical counts with source/date. | OPEN REGISTRY AUDIT |
| CON-003 | Media code in `media_studio/`, `stages/08_media_studio/`, `stages/10_media_studio/`, and `buddy/media/` | Reuse current creator contracts; assign one canonical owner per layer only after parity tests. Preserve all implementations meanwhile. | OPEN CONSOLIDATION |
| CON-004 | Requested client/mesh_control_center.html (planned — not in the repository yet) path not found in either current Dreamcobots or DreamCo-Command-Center main tree | Existing UI candidates are Dreamcobots `command-center.html` and Command Center artifacts/dreamco-dashboard/src/pages/studio.tsx (planned — not in the repository yet). Use the latter for production Studio unless another path is identified. | PATH RECONCILED |
| CON-005 | Static Command Center fallback vs authenticated backend persistence | Label local/demo fallback honestly; production data requires authenticated APIs and durable storage. | OPEN E2E VERIFICATION |

## Approval vocabulary

- **APPROVED:** explicit user approval or direct instruction.
- **REJECTED / EXCLUDED:** explicit user rejection or exclusion.
- **PROPOSED:** suggestion without known explicit user approval.
- **OPEN / CONFLICT:** incompatible requirements or missing decision.
- **NOT AUTHORIZED:** product feature may be approved, but a specific identity, dataset, model, external action or commercial use is not.
- **IMPLEMENTED / VERIFIED:** evidence-backed implementation state, separate from approval state.

## Reconciliation protocol

1. Preserve source conversation/document reference and date for each new decision.
2. Record user statements faithfully; never promote assistant-generated suggestions to approvals.
3. Link approved requirements to canonical owner, implementation, task, dependencies, tests, workflow, PR and evidence.
4. Keep conflicting decisions with their dates; ask only for the smallest unresolved decision.
5. This register never authorizes voice/likeness cloning, dataset training, external publishing, spending, deployment or other gated actions.
6. Update by PR; preserve historical entries rather than rewriting decision history.

## Immediate media implementation sequence

1. Add a natural-language adapter over `media_studio/services/storyboard_planner.py`.
2. Submit storyboard-backed jobs through authenticated `buddy/server/creator_studio_api.py` and `media_studio/services/creator_pipeline.py`.
3. Extend the authenticated Command Center Studio page and API.
4. Implement final MP4 retrieval and a provenance-backed ownership-certificate ZIP from actual consent, license, source and artifact hashes. A hash is not a digital signature.
5. Test with synthetic identities first; verify real provider/model availability before claiming production readiness.


## Additional recovered constraints and decisions (2026-12-06 reconciliation)

These entries preserve relevant directions recovered from earlier project context. The original conversation transcripts still need message-level linking before this can be called an exhaustive chat audit.

| ID | Decision / constraint | Status | Implementation consequence |
|---|---|---|---|
| APR-011 | DreamCo has 14 specialist assistant repositories in its broader architecture; the current 19-repository GitHub organization inventory is a separate repository count. | APPROVED ARCHITECTURE DIRECTION | Keep the 14 assistant roles distinct from the 19 accessible repositories; verify actual manifests and do not conflate either count with the 65 learning lanes. |
| APR-012 | The Bootcamp is an in-house AI/model-learning program using original lessons and rights-cleared sources, not an external-link-only course catalog. | APPROVED DIRECTION | Require authored/reviewed lesson content, source provenance, licensing, assessments and demonstrated learning evidence. |
| APR-013 | Buddy should use the Command Center as an operational view with durable, authenticated records; GitHub Pages is secondary and must not masquerade as the production database. | APPROVED CONSTRAINT | Keep application persistence, access control, backup/restore and live status separate from static generated dashboards. |
| APR-014 | User prefers complete end-to-end plans delivered in one coherent pass, with required PRs prepared before unrelated new ideas are introduced. | APPROVED WORKFLOW PREFERENCE | Group work by dependency order and finish the current feature slice before proposing unrelated expansions. |
| APR-015 | Cloudflare must not be a required dependency or blocker for core DreamCo work. | EXCLUDED | Keep deploy/runtime contracts provider-neutral and use already approved infrastructure. |
| APR-016 | DigitalOcean Managed Agents was an informational question only; user stated there is no account and did not approve integration. | NOT APPROVED | Do not add account setup, credentials, paid usage or deployment dependencies. |
| APR-017 | The example “my brother's voice” is a creative brief, not proof of the brother's consent or an approved voice asset. | NOT AUTHORIZED | Resolve the request to an unbound cast role; require the subject's own active, scoped, revocable consent and verified asset provenance before any voice/likeness generation. |
| APR-018 | Historical architecture alternatives: shared ~45M backbone with 65 adapters versus independent full-weight models. | SUPERSEDED BY APR-019 | Retain historical context only; do not use as the current architecture decision. |
| APR-019 | 65 independent, fully trainable 45,000,000-parameter MasterBot models; one per canonical MasterBot ID. | SUPERSEDED BY APR-020 | Historical decision only; do not use its 45,000,000 target or 65-only model count. |
| APR-020 | 65 independent MasterBot models plus 55 independent domain-specialist models; every model targets exactly 45,038,208 trainable parameters. | SUPERSEDED BY APR-022 | Historical decision only; see `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md` for the record. |
| APR-022 | All 120 models (65 MasterBots and 55 domain models) use one 54,342,144-parameter decoder: vocab 32,000, hidden 512, 12 layers, 8 heads, FFN 1,376. Owner's words on 2026-12-31: "54 m is for all the models and masterbots". | OWNER APPROVED — CANONICAL TARGET | Follow `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md` and `config/model-architecture-decision.json`. Training is still not authorized: each model needs rights-cleared data, a private holdout, approved compute and a signed run ticket. |

### Provenance boundary

Historical rows above are recovered from available project memory and repository decisions, not a complete message-by-message transcript export. APR-019 is separately supported by the owner's direct 2026-12-07 instruction recorded in its decision document. Keep other recovered rows classified as `recovered_context` until exact conversation/message references are attached. Do not upgrade any row to a stronger approval state based solely on assistant summaries.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
