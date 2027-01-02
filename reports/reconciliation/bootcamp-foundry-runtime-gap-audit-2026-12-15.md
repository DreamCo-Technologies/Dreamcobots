# Runtime, Golden Suite, Red-Team, Command Center, Bootcamp and Foundry Audit

- Repository: `DreamCo-Technologies/Dreamcobots`
- Main baseline inspected: `ef7c00255abc531d626d8ebe3fb0cb7e37b63f6e`
- Snapshot captured: `2026-12-15T04:30:20.982Z`
- Status: audit findings; no production readiness claim.

## Governed runtime integration

Existing components found on the inspected main baseline:

- `server/oauth-login.ts`: verifies sealed, unexpired OAuth sessions and derives the stable opaque `oauth_<digest>` owner identity through `getAuthenticatedOAuthIdentity`.
- `buddy/fleet_runtime/permissions.py`: reads `buddy_os/governance/approval_policy.yaml`; read-only and sandbox can run unattended, while repository writes, external side effects, destructive actions and deploys require their governed approval paths.
- `buddy/capabilities/runtime.py`: exposes adapter discovery, paired-host checks, exact-argument/revision approval fingerprints, short-lived one-use grants and a no-argument audit event.
- `buddy/fleet_runtime/executor.py`: loads canonical bot manifests and runs the four deterministic shared engines; it is not a general arbitrary-code sandbox.
- `tools/run_capability_sandbox.py`: launches candidate test suites in Docker with `--network=none`, read-only filesystem, dropped Linux capabilities, memory/CPU/PID limits and bounded timeout. It executes candidate pytest tests; it is not a general-purpose runtime adapter for arbitrary Buddy objectives.
- `buddy/orchestrator/master_frontier_engine.py` on draft PR #19478: implements the governed pipeline and signed evidence receipts, but still requires host-provided principal, policy, capability resolver, sandbox and verifier adapters.

**Integration verdict:** the OAuth identity, canonical policy, host-grant session and candidate-test sandbox exist as separate pieces. They are not yet bound into one production execution path. In particular, the candidate-test Docker adapter must not be represented as an arbitrary task executor, and the Python engine must receive a principal derived by the authenticated host—not a caller-supplied ID. The current runtime route describes a task packet and reports live end-to-end execution as not executed pending authenticated deployment. No production execution is claimed.

## Golden Suite and red-team

- No verified 25-task governed-agent Golden Suite execution report was found on the inspected main baseline.
- The current engine unit tests cover policy denial, a declared network-enabled capability, missing/untrusted approval, Ed25519 approval binding and replay, verifier failure, receipt/output tampering, and failed-state non-commit.
- Existing traversal protections are present in `buddy/agent/agentic_workbench.py`; credential-like task-state rejection is present in `buddy/capabilities/task_store.py`. These are not yet proven to be enforced on every governed-agent execution path.
- The engine does not yet provide an integrated prompt-injection/tool-allowlist boundary or independently metered per-task budget enforcement.
- No Pass@1, recovery rate, P50/P95, or per-task cost figures are reported here: the requested 25 real multi-step executions have not been run through a verified production-equivalent runtime.

## Command Center evidence truth

- Owner-scoped Command Center records are backed by authenticated OAuth identity and owner-scoped database access.
- The governed engine emits HMAC-signed execution receipts tied to a commit SHA, but code search found no Command Center consumer that verifies these receipt signatures, expiry/freshness and exact current-main SHA. This is a gap finding, not a claim that no unrelated evidence source exists.
- Therefore a green status must remain unavailable until the display path independently verifies receipt integrity, trusted signer/key identity, exact current `main` SHA, evidence type, expiry/freshness, and the relevant verifier checks. A queued workflow or static status file is not sufficient.

## Bootcamp and 120-target Foundry

### Main baseline counts

- MasterBot registry: 65 records.
- Domain training registry: 55 records.
- Approved crosswalk: 45 primary links, 10 collaborator links, 20 shared-platform MasterBots, zero unresolved MasterBot/domain mappings.
- Model fleet registry: 65 MasterBot model records + 55 domain model records = 120 unique model IDs and 120 unique artifact roots. Every record declares a 45,038,208-parameter full-weight target and is `SPECIFIED_NOT_TRAINED`.
- The canonical 120-model registry does not count adapter-only models or shared trainable backbones as independent targets.
- Domain curriculum manifest and `data/dreamco_training/division_curricula/`: 55 domain curricula (330 lessons, 275 exercises, 110 projects, 220 assessments declared in the manifest).
- `masterbots/` contains 65 identity folders. The sampled `masterbots/dream-finance/` folder contains a README and manifest, not a separate curriculum tree; a full per-folder curriculum audit remains required.
- The declared `artifacts/model-fleet/masterbots/` and `artifacts/model-fleet/domains/` roots are absent on main. The repository has a separate `artifacts/division-model-fleet/division-model-fleet.json` summary, not 120 per-target weights/tokenizers/checkpoints/optimizer states/receipts.
- The five-prerequisite gate implementation and documentation exist. The `config/training-readiness/` and `data/clean_room/120_targets/` paths were not found on main. This audit does not inspect protected CI secrets or claim they are absent. No signed dataset, private holdout, ticket, compute lease, or worker attestation was proven for any target.

### Existing recovery candidates

- PR #19477 contains a seven-college, G0–G6 DreamCo-authored curriculum blueprint and image-distillation additions. Its head is 80 commits ahead and 326 behind current main (diverged); no workflow runs were returned for its exact head. It must be transplanted selectively, not merged wholesale.
- PR #19437 contains a 120-target catalog, 120 training recipes, a native local scratch trainer, generator/tests and a dedicated recipe workflow. Its head is 15 commits ahead and 656 behind current main (diverged). Its exact-head Actions inventory has 29 completed runs: 25 successes and 4 failures (Code Trust Gate, Repository Test Matrix, Full System Certification and generated Buddy Success refresh). The successful recipe/preflight checks are historical evidence for that old PR head only. Its recipes explicitly say `RECIPE_ONLY_NOT_TRAINED`, and artifact roots are `PLANNED_PATHS_NOT_CREATED`. This is reusable implementation evidence, not proof of weights or training.
- Both PRs need fresh-main recovery branches, overlap review, and exact-head CI before any merge consideration.

## Repository reconciliation snapshot

PR #19480's companion JSON records all 1,127 branch refs (including each head SHA) and all 66 open PRs, with 66 open-PR head branches and 1,060 branches that have no open PR. Those 1,060 are **review candidates only**, not stale/deletion candidates. Branch age, ancestry, unique commits, workflow side effects and recovery value have not yet been evaluated for every branch.

## Safe cleanup and release controls

1. Preserve all open PR head branches and `main`.
2. For every branch without an open PR, compare its exact head with current main, inspect commits and file-level unique work, inspect associated workflows/permissions/deploy triggers, and recover useful work before proposing deletion.
3. Do not delete a branch until a separate owner-approved cleanup list names the exact branch and its recovery evidence.
4. Required checks must pass on the exact current PR head; stale green runs do not count.
5. Do not mark a capability green until live, signed, unexpired evidence matches current main and the configured trusted runtime.
6. No training, production deployment, merge, branch deletion, or paid compute was performed by this audit.


## Exact-head CI snapshot for governed-agent PR

At `2026-12-15T04:30:52.003Z`, PR #19478 head was `fe84ac21d047ecaa2b11eba8c0e03b0502cc18be` (base `ef7c00255abc531d626d8ebe3fb0cb7e37b63f6e`). Its 24 associated workflow runs were: 8 queued, 15 pending, 1 cancelled, 0 completed successes, and 0 completed failures. No exact-head green result is available yet.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-realtime-chat-runtime.test.ts](tests/buddy-realtime-chat-runtime.test.ts)
- [tests/fleet-runtime.test.ts](tests/fleet-runtime.test.ts)
- [tests/oauth-login-policy.test.mjs](tests/oauth-login-policy.test.mjs)
