# DreamCo Unified Eight-PR Production Execution Plan

**Repository:** `DreamCo-Technologies/Dreamcobots`  
**Planning baseline:** inspected `main` commit `687d1df929bcee40d717ea74aa85b23a8252f09f`  
**Status:** planning baseline only; no pillar is certified production-ready by this document.

## Executive objective

Deliver the approved seven DreamCo pillars plus a final production-hardening pillar through eight dependency-ordered, reviewable PR workstreams. Reuse canonical code, databases, registries, workflows and open PRs. Do not create parallel systems, silently replace security controls, or claim a check passed unless its exact-head run and evidence are available.

The user merges PRs. All work targets feature branches and PRs; no direct writes to `main`, merges, paid compute, public publishing, external provider charges, or production deployment are authorized by this plan.

## Governing invariants

1. **Exact-head evidence:** every test, security scan, benchmark, dispatch receipt and release attestation names the repository, full commit SHA, workflow run ID, required check, timestamp and evidence digest. Evidence from another SHA is historical only.
2. **Fail closed:** missing identity, tenant, authorization, consent, rights, signature, holdout, spend approval, provider readiness, backup, restore or test evidence blocks the operation.
3. **Authenticated identity:** `X-Tenant-ID` and `X-User-ID` are context assertions only; they are never trusted as authentication. Derive principal and tenant membership from verified credentials/session claims, then compare any supplied context headers to that principal.
4. **One source of truth:** reuse canonical `dream_brain.db`, `buddy_evidence.db`, existing migrations, registries, evidence ledgers and API surfaces. Do not invent a new SQLite database or duplicate catalog merely to satisfy a proposed filename. Establish the actual canonical paths and ownership before changes.
5. **No false operational status:** file presence, a green unit test, a queued workflow, a generated plan, a JSON checkpoint, a hash, a mock, or a self-reported boolean is not proof of training, consent, dispatch, integration, rendering, recovery or production operation.
6. **Least privilege and bounded automation:** autofix is limited to isolated `autofix/*` branches, maximum three attempts per incident, with protected workflow/governance paths and human review. Never allow the repair process to weaken the tests that detect its own failures.
7. **Data and asset rights:** use rights-cleared training corpora and asset-specific, revocable, unexpired consent. A family member prompt, a voice sample upload, a profile setting, or a generic checkbox is not consent to imitate another person.
8. **No unauthorized spend:** provider/model calls that incur charges require a verified, scoped, unexpired approval tied to tenant, provider, model, budget, purpose and idempotency key. Hard caps must be enforced atomically on the server.
9. **Truthful lifecycle:** Catalogued → Designed → Implemented → Repository-tested → Sandbox-tested → Integration-tested → Live-verified → Production-ready. Never skip a stage or infer a later stage from an earlier one.
10. **User choices retained:** Cloudflare is excluded; DigitalOcean Managed Agents are not an approved dependency; GitHub Pages is not the production backend.

## Eight-PR execution and ownership matrix

| PR | Pillar | Owner / canonical surface | Reuse and reconciliation | Required exact-head gate |
|---|---|---|---|---|
| PR-1 | Mainline & CI repair | Dreamcobots `.github/workflows/`, scripts, shared tests | Reconcile #19167, #19162, #18943 and existing exact-commit/repair workflows; consolidate only after mapping required triggers and check names | All required fast and full checks pass on exact head; branch-scoped concurrency; no weakened validators; autofix attempt cap and protected-path tests |
| PR-2 | Buddy identity & persistence | Existing Buddy server, identity middleware, persona and durable-chat stores | Reconcile #19179, #19098, #19097 and existing app/persona APIs; do not create a parallel `app_wiring.py` if the canonical app factory differs | Authenticated tenant membership, cross-tenant denial, transactional turn/task persistence, idempotent retries, replay rejection, restart recovery, side-effect outbox tests |
| PR-3 | Command Center & recovery | DreamCo-Command-Center UI/API plus Dreamcobots evidence APIs | Reconcile #19183 and existing Command Center data explorer; its branch is stale/diverged and must be rebuilt/transplanted | Real authenticated API reads, tenant scoping, CSP/security headers, durable writes, consistent SQLite online backup, isolated restore, full logical-content verification and recovery drill |
| PR-4 | Media Creator & CAP-11 | dreamco-media-studio and Buddy media integration | Reconcile #19186, #19184, #18978, #18975, #19167 and #19162; reuse existing storyboard planner, ConsentPolicyStore/ConsentVault and render components | Asset-specific CAP-11 grant, expiry/revocation/subject verification, approved real model weights, actual render receipt, ffprobe/container validation of playable MP4, provenance ZIP hash manifest |
| PR-5 | Bootcamp & Model Foundry | Existing 65-lane registry, trainer, data-rights gate, benchmark ledger | Reconcile #19181, #19178, #19100, #19099, #19005, #19102 and #18995; do not add another training queue or recipe registry | Canonical 65 lane IDs mapped without silent remapping; isolated rights-cleared train/validation/holdout; SPDX/provenance gate; signed run ticket; real worker/compute attestation; actual optimizer/weight-change receipt; measured independent holdout and regressions |
| PR-6 | Specialist Fleet | Existing specialist-repo catalog, MasterEcosystemHub and dispatch receipts | Reconcile existing 14 specialist/domain repository #1/#2/#4 PRs and capability manifests; keep 14 specialist roles distinct from 19 accessible org repos | Seven-stage lifecycle enforced in order; signed repository_dispatch receipt bound to repo + exact SHA + workflow run + nonce; replay rejection; per-repo contract/integration tests |
| PR-7 | Commercial operations | Existing Money OS, production gateway, marketplace and billing ledgers | Reconcile #928, #730 and existing gateway/auth/RBAC work before introducing a new commercial engine | Server-side entitlements; 5-tier RBAC; atomic tenant spend cap; verified approval records; idempotent webhook/payment intents; quote expiry; refund/charge approval; global emergency stop; sandbox provider contract tests |
| PR-8 | Production hardening & attestation | Existing governance/release gates and evidence DB | Reuse existing readiness scripts, SBOM/security scans, backup tooling and release workflows; no competing attestor | CSP actually verified from served responses; secret/SCA/SAST/SBOM gates; full backup/restore round-trip; rollback rehearsal; protected signing key; signed attestation bound to exact SHA and immutable test evidence; independent approval |

## Existing PR triage and branch policy

At the inspected snapshot:

- #19185 (the earlier approval-register/inventory PR) is **closed, not merged**. Its branch ref was no longer fetchable. Do not treat its successful checks as a merged baseline or continue relying on its branch. This document supersedes it as the current execution-plan proposal.
- #19183 Command Center and #19179 Buddy durable-chat PRs have old base SHAs compared with the inspected current mainline. Rebuild the changes on the current target branch; do not merge stale heads as-is.
- #19184 Media API dependency repair and #19186 Buddy media planner are current-mainline candidates to review and reuse. Their checks must be rerun after all fixes. #19186's known review blockers include trusted prompt classification, verified paid approval, actual API mounting and CAP-11 identity bridging.
- #19181/#19178/#19100/#19099/#19005/#19102/#18995 are overlapping training/foundry workstreams. Compare file-level diffs and contracts before deciding which are complementary. Resolve model architecture before training: the 54M/350M/1B customer product tiers are not a decision between a shared 54M backbone with 65 adapters and 65 independent models. Keep the architecture decision explicit and do not silently train a different design.
- #19167/#19162 and #18943 overlap in CI, media contracts and repair automation. Consolidate only after exact workflow trigger, permission, concurrency, path-filter and required-check behavior has been compared.
- Specialist repository PRs must be assessed against each repository's own current default branch. Passing checks in one repository do not certify another repository or prove the specialist role is production-ready.

A PR is eligible for owner review only after its current head is mergeable, all required checks are completed successfully, review threads are resolved, security findings are addressed, and its acceptance evidence is attached. Keep incomplete work in draft.

## Corrections required to the supplied sample code

The proposed sample `SpecialistFleetManager`, `CommercialOperationsEngine`, `ProductionHardeningAttestor` and `verify_7_pillars.py` are design sketches, not safe production implementations. Do not copy them verbatim.

### Specialist fleet

- Do not accept `test_passed=True` as integration evidence. Verify a signed CI receipt fetched from a trusted workflow identity and bound to the expected repository, commit SHA, workflow run, check suite, nonce and expiry.
- The seven lifecycle stages must be enumerated and transitions validated; `integration_verified` is not a substitute for the required discovered/configured/connected/authorized/healthy/sandbox-verified/production-verified progression.
- Validate capability uniqueness only where exclusivity is a declared contract. Shared platform capabilities are legitimate and should not be rejected as duplicates.
- HMAC keys must come from a managed secret, be rotated, scoped and never be generated from a public test constant in production.

### Commercial operations

- A string prefix such as `appr_` is not an approval. Resolve a durable approval record and verify actor, tenant, action, quote, amount, currency, provider, budget, expiry, revocation and one-time consumption.
- Quote expiry must be enforced; the sample writes the current time as expiry, making a new quote immediately expired if interpreted correctly.
- Use integer minor currency units or a decimal type, not binary floats, for financial arithmetic.
- Spend caps and idempotency must be checked and consumed atomically in a transaction with appropriate locking/constraints. Scope idempotency by tenant and operation; reject reuse with a different payload.
- Payment intents must not be marked `SETTLED` without a verified processor settlement webhook. A local SQLite insert is not a payment.
- Subscription plan updates must be tied to verified billing state and an auditable event; do not expose an unauthenticated method that can grant entitlements.

### Production hardening

- Verify full logical database content after restoring into an isolated database, not only table names and row counts. Use SQLite's online backup API, verify foreign keys and integrity, and test restore against a known snapshot.
- Use parameter-safe schema inspection and correctly quote identifiers. Never interpolate untrusted table names into SQL.
- A rollback command that copies a wildcard backup over a live database is unsafe. Produce a documented, tested recovery procedure with service quiescence, integrity checks and operator approval.
- Do not set `csp_policy_enforced=True` as a constant. Fetch/inspect the actual response headers and test the browser policy; nonce/hash behavior and report-only versus enforced mode must be distinguished.
- A local key literal is not a production signing key. Sign through the protected CI/KMS/HSM mechanism; record key ID, algorithm and verification material. A SHA-256 digest alone is not a signature.
- Secret scanning must cover the actual tracked source/artifact scope and use maintained scanners; a few regexes cannot certify the absence of secrets.
- Do not attest production readiness merely because a database exists and a supplied test-evidence hash is nonempty. Verify the evidence artifact's provenance and exact commit association.

### Seven-pillar verifier

The proposed `verify_7_pillars.py` must be changed from file-existence readiness to evidence-based reporting. It should:
- distinguish `MISSING`, `PRESENT_UNVERIFIED`, `BLOCKED`, `FAILED`, `PASSED`, and `NOT_APPLICABLE`;
- validate required files against canonical paths discovered in the repository, rather than requiring guessed paths such as client/mesh_control_center.html (planned — not in the repository yet) or buddy/server/app_wiring.py (planned — not in the repository yet) when those paths do not exist in the inspected mainline;
- inspect migration/schema versions and read-only database integrity only when the canonical database exists; never create an empty production DB during an audit;
- check the expected repository and exact `GITHUB_SHA`, and reject placeholder values;
- validate evidence schema, provenance, signature, expiry, scope and referenced artifact existence;
- avoid `overall_ready=True` unless every mandatory gate has independently passed; report readiness-for-test separately from production readiness;
- never write to the operational DB or trigger training, billing, rendering or dispatch as a side effect.

## Current repository path reality

The following proposed paths were not present at the inspected `main` snapshot and must not be treated as existing integration points: buddy/server/app_wiring.py (planned — not in the repository yet), buddy/persona/duplex_persona_engine.py (planned — not in the repository yet), client/mesh_control_center.html (planned — not in the repository yet), buddy/server/command_center_api.py (planned — not in the repository yet), buddy/governance/production_readiness.py (planned — not in the repository yet), `media_studio/server/app.py`, buddy/training/local_checkpoint_trainer.py (planned — not in the repository yet), scripts/select_division_batch.py (planned — not in the repository yet), `buddy/orchestrator/master_frontier_engine.py`, buddy_os/master_ecosystem_hub.py (planned — not in the repository yet), config/specialist_repos_catalog.json (planned — not in the repository yet), buddy/routing/command_core_division_bridge.py (planned — not in the repository yet), buddy/foundry/custom_model_foundry.py (planned — not in the repository yet), buddy/server/production_gateway.py (planned — not in the repository yet), and scripts/verify_7_pillars.py (planned — not in the repository yet).

Some related capabilities already exist under different paths or in separate repositories. Before creating a file, locate and inspect the canonical implementation and its tests. The existing `buddy/persona/custom_persona_studio.py` and `buddy/media/nl_script_writer.py` are present in the inspected mainline; their presence does not prove end-to-end activation.

## Detailed acceptance criteria

### PR-1 — Mainline & CI

- Fast validation (manifest/schema, secret scan, import/compile, changed-file policy) runs before expensive suites.
- Heavy test suites remain independent where they protect separate release surfaces; consolidation must not hide or skip checks.
- Concurrency uses workflow and ref (or equivalent group key) so unrelated branches/runs are not cancelled.
- Repair scripts create isolated branches, cap attempts at three per incident, log patch/evidence provenance, and cannot alter protected workflows, policies, branch protections or tests that enforce repair safety.
- Test the failure path: intentionally broken fixture, protected-file mutation, retry exhaustion, concurrent PR runs and main/feature isolation.

### PR-2 — Buddy identity, persistence and persona

- All Buddy APIs authenticate first and derive tenant/user identity from a verified principal.
- Every read/write is scoped to the authenticated tenant and authorized user; cross-tenant IDOR tests must fail.
- Persist turns, tasks, DAG checkpoints and state transitions transactionally. Use unique idempotency constraints and an outbox for external side effects.
- HMAC/replay protections use canonical payloads, key IDs, expiry, nonce uniqueness and constant-time signature comparison; rotate keys.
- Persona settings are tenant-scoped and user-controlled. Identity, likeness, voice and avatar use require separate explicit asset-specific consent where another person is involved.
- Crash/restart tests prove that work resumes without duplicate payments, provider calls, messages or media jobs.

### PR-3 — Command Center and recovery

- The UI consumes authenticated APIs; browser code never receives SQLite credentials or direct database access.
- Status/search/repository endpoints distinguish live telemetry, cached observations, planned work and unknown/unverified status.
- Every mutating endpoint has RBAC, tenant scope, CSRF/origin protections where applicable, audit logs and idempotency.
- Backup uses SQLite online backup or a quiesced consistent snapshot; restore is into an isolated target. Compare schema, row-level/logical content hashes, indexes, triggers, foreign keys and application invariants.
- Record backup source SHA, DB identity/schema version, timestamp, backup digest, restore target, verification results and operator identity. Perform and record a recovery drill.

### PR-4 — Media Creator / CAP-11

- The planner returns typed scenes, duration bounds, dialogue/lyrics, cast and asset references; no raw prompt can bypass policy or classification.
- Resolve consent for each subject, asset, intended use, territory/term and derivative modality; validate revocation and expiry immediately before render and again before publication/export.
- Verify actual model checkpoint files, hashes, licenses, model revisions, runtime and hardware compatibility. Missing weights means blocked, not mocked.
- The renderer must produce a playable MP4 with validated video/audio streams, duration, codec/container metadata and successful decode. A planned render or fake file is not a render pass.
- Export a ZIP containing the actual MP4, scene manifest, source/model/asset provenance, hashes, consent receipt references, license notices and certificate signature.
- The certificate describes provenance and granted permissions; it must not promise universal ownership or transfer rights not actually held.

### PR-5 — Bootcamp and Model Foundry

- Reconcile canonical division IDs, 65 MasterBot lanes and any supplemental/platform roles without silently treating taxonomy entries as trained divisions.
- Each lane has its own rights-cleared corpus manifest, deterministic train/validation/holdout split, dataset hashes and license/provenance records. Unmapped or uncertain data is quarantined.
- Training requires a signed run ticket, approved recipe, authorized worker, resource limits, checkpoint destination and explicit compute authorization.
- A run receipt records actual optimizer steps, examples/tokens, initial/final weight hashes, loss curves, validation/holdout metrics, software/hardware environment and failure reason.
- Promotion requires independent holdout, safety/regression tests and reproducibility checks. No training claim without weight deltas and measured evaluation.
- Architecture decision remains open until a documented benchmark-backed choice resolves shared backbone + adapters versus independent per-division models. Product tiers 54M Edge / 350M Workstation / 1B Sovereign are entitlement/packaging targets, not proof of model availability.

### PR-6 — Specialist fleet

- Canonical catalog defines each role, repository, owner, capability, API contract, permissions, evidence requirements and supported lifecycle stage.
- Reconcile the 14 specialist roles with the separately enumerated 14 domain/media repositories and 19 accessible org repositories; these sets are not interchangeable.
- Repository dispatch is authenticated and replay-resistant. Callback receipts bind sender, target, event, repository, exact SHA, run ID, nonce, expiry and result.
- Do not claim production verification from repository existence, manifest presence, workflow dispatch acceptance or health endpoint alone.
- Integration tests exercise real contracts between Buddy OS, division routing, specialists, evidence ledger and Command Center.

### PR-7 — Commercial operations

- Maintain a server-authoritative catalog for bots, plugins, model blueprints and subscription plans. All entitlements are rechecked at request execution time.
- Five-tier RBAC is defined explicitly with least-privilege actions and tenant boundaries.
- Quotes have immutable line items, currency, taxes/fees where applicable, expiry, pricing version and idempotency key.
- Payment processor webhooks require signature verification, timestamp tolerance, event deduplication and reconciliation. Never mark a payment settled locally without provider confirmation.
- Usage metering is append-only/auditable and reconciled with provider invoices. Enforce token/compute/storage limits and emergency stop atomically.
- Refunds, purchases, external provider calls and spend increases require verified approvals and audit events.

### PR-8 — Production hardening

- Security gates cover SAST, dependency vulnerabilities, secrets, license/SBOM, auth/RBAC, CSP, CORS/CSRF, SSRF, upload validation, rate limits and tenant isolation.
- Observability includes structured logs, trace/request IDs, metrics, alert thresholds and redaction; avoid storing secrets or sensitive content in logs.
- Backup/restore and rollback are tested, documented and signed.
- Release attestation references exact repo + SHA, workflow run IDs, required check conclusions, SBOM digest, artifact digests, test report digests, DB restore receipt, security scan results and signer key ID.
- A human owner approves production promotion; the attestation is evidence for that decision, not an autonomous deployment authorization.

## Delivery procedure

1. Re-fetch current default branch SHAs and open PR metadata before every implementation batch.
2. Inspect PR diffs, review threads, workflow runs and dependency relationships. Identify canonical file ownership and avoid duplicate implementations.
3. Build the smallest dependency-complete PR on a fresh branch from the current target SHA. Prefer one logical PR per pillar, with shared CI/storage fixes factored into PR-1/PR-2 rather than repeated in later branches.
4. Run targeted unit/integration/security tests, then the full required matrix on the exact head. Attach logs/artifact IDs and exact SHA.
5. Keep PR draft while any check is queued, cancelled, stale, failed, or missing; while review threads remain unresolved; or while external services/credentials/rights are not verified.
6. After the user merges, re-fetch main, run the downstream integration matrix, repair regressions in follow-up PRs, and repeat until the release gate is satisfied.
7. Never claim production-ready until live verification, rollback and owner approval are complete.

## Status vocabulary

- `PLANNED`: design accepted, implementation not verified.
- `PRESENT_UNVERIFIED`: code or configuration exists, operational proof missing.
- `IMPLEMENTED`: code is present; tests not yet complete.
- `REPOSITORY_TESTED`: required repository tests passed on the exact SHA.
- `SANDBOX_VERIFIED`: isolated runtime behavior and security boundaries passed.
- `INTEGRATION_VERIFIED`: connected services exchanged validated evidence on exact SHAs.
- `LIVE_VERIFIED`: authorized live operation verified with real provider/runtime evidence.
- `PRODUCTION_READY`: all prior stages, security, recovery, rollback and owner approval passed.
- `BLOCKED`: a required dependency, permission, evidence item or gate is missing or failed.

**Current conclusion:** all eight PR workstreams are planned. None is certified production-ready by this plan. The next implementation work is PR-1 and PR-2 dependency repair on fresh current-main branches, followed by the remaining pillars in the order above.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_custom_persona_studio.py](tests/test_custom_persona_studio.py)
- [tests/test_master_frontier_engine.py](tests/test_master_frontier_engine.py)
- [tests/test_nl_script_writer.py](tests/test_nl_script_writer.py)
