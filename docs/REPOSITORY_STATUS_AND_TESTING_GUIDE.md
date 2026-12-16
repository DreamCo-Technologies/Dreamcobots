# Repository Status, Testing, and Sandbox Guide

**Purpose:** Give every Markdown requirement and implementation a truthful, evidence-backed lifecycle state without moving source files or confusing a plan with a working feature.

**Canonical source:** `DreamCo-Technologies/Dreamcobots` on `main`. Repository and file ownership remain with their existing paths. This guide is an index and status contract, not a claim that every feature has passed.

## 1. Status vocabulary

| Status | Meaning | Minimum evidence | Next permitted action |
|---|---|---|---|
| `WORKING_VERIFIED` | The named behavior works in its stated scope. | Exact commit, reproducible test or runtime receipt, passing result, timestamp, scope and owner. | Maintain and regression-test. |
| `FAILING_CONFIRMED` | A real defect or failed check was reproduced. | Exact commit, failing command/check, run URL, failing test or log excerpt, owner. | Repair on a review branch and add regression coverage. |
| `NEEDS_WORK` | Implementation is partial, missing, inconsistent, or not yet proven. | Requirement source and specific missing/contradictory implementation or evidence. | Design and implement; do not call it working. |
| `READY_FOR_TESTING` | Code and test prerequisites exist, but the relevant test has not yet passed on the exact candidate head. | Changed paths, test command, dependencies, fixtures and isolation plan. | Run the named test suite. |
| `READY_FOR_SANDBOX` | The candidate is safe to execute in an isolated environment, but execution has not yet been evidenced. | Threat model, least-privilege permissions, network/secret policy, resource limits, rollback and test plan. | Execute only in the named sandbox. |
| `SANDBOX_VERIFIED` | The named sandbox run completed and passed. | Exact source SHA, sandbox identity/config, signed or durable run receipt, artifacts and test results. | Proceed to integration testing if authorized. |
| `INTEGRATION_TESTED` | The named components worked together in a controlled integration environment. | Exact component revisions, integration environment, dependency/provider state, logs and receipt. | Prepare live verification. |
| `LIVE_VERIFIED` | A real deployed endpoint or provider operation was checked successfully. | Deployment/environment identity, timestamp, safe probe/action, result and authorization scope. | Monitor and maintain. |
| `PRODUCTION_READY` | All required release gates pass for the explicitly named scope. | Exact-head required CI, security/supply-chain review, operational readiness, rollback, monitoring, privacy/rights review and live evidence where applicable. | Owner-approved release only. |
| `BLOCKED_EXTERNAL_SETUP` | Code may be present, but credentials, provider configuration, hardware, account authorization or external environment is unavailable. | Exact missing prerequisite and the gate it blocks. | Owner configures/authorizes; never simulate success. |
| `UNKNOWN_UNREVIEWED` | No adequate evidence has been collected. | Explicitly record that evidence is absent. | Inspect before making a claim. |

A file can contain a specification for a feature whose implementation is `NEEDS_WORK`. A passing unit test does not establish production readiness. A sandbox plan does not establish a sandbox run. A generated artifact or registry row does not establish trained weights, a connected provider, or a deployed service.

## 2. Required status record

Every requirement or capability record should include:

- Stable requirement/capability ID and exact Markdown source path plus heading.
- Repository, owning code path(s), test path(s), workflow(s), and responsible subsystem.
- Current status, confidence, and status reason.
- Exact tested commit SHA; never inherit a pass from another branch or older commit.
- Test command, CI run URL, result, timestamp, and relevant failure excerpt.
- Sandbox/integration/live environment identifiers and durable receipts when applicable.
- Missing dependencies, credentials, rights approvals, hardware, and external setup.
- Related issue/PR, dependencies, next action, and rollback/recovery path.
- Last reviewed timestamp and reviewer/automation identity.

Unknown fields remain unknown. Do not fill missing evidence with assumed values, percentages, synthetic success, or inherited badges.

## 3. Markdown organization without breaking imports

Do not bulk-move or rename the existing Markdown corpus. Many files are linked from workflows, code, generated catalogs, and other documents. Organize it through a generated index and requirement registry while preserving canonical paths.

Use these navigation groupings:

1. **Canonical contracts and architecture** — approved invariants, schemas, registries, API/runtime contracts.
2. **Implemented and verified** — only requirements with exact-head test or runtime evidence.
3. **Known failures** — reproducible failures, root cause, owner, regression test, repair PR.
4. **Needs implementation** — accepted requirements with missing code, tests, dependencies or integration.
5. **Ready for testing** — code and prerequisites present; named tests still pending.
6. **Ready for sandboxing** — isolation and policy prerequisites complete; sandbox run pending.
7. **Sandbox/integration/live verified** — keep each evidence stage distinct.
8. **Blocked on external setup** — provider credentials, account authorization, hardware, data rights or deployment prerequisites.
9. **Historical and superseded** — preserve history, label supersession and link to the canonical replacement.
10. **Unknown/unreviewed** — do not silently classify as complete.

Each document should state whether it is a normative contract, implementation guide, plan/proposal, runbook, audit report, historical record, or generated artifact. Conflicting documents must be reconciled through an approval/decision record; do not delete one side or silently choose a winner.

## 4. Existing source-of-truth tooling

Use and validate the existing tools instead of creating competing inventories:

- `docs/MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md` — path-level cross-repository Markdown inventory and known traceability boundaries.
- `docs/CONVERSATION_APPROVAL_REGISTER.md` — approved decisions and source references.
- `docs/MARKDOWN_REQUIREMENTS_AUDIT.md` and `config/markdown-requirements-audit.json` — Markdown requirement extraction.
- `tools/audit_markdown_implementation_gaps.py` and `config/buddy/markdown-implementation-gap-policy.json` — requirement-to-code/test/workflow gap audit.
- `tools/markdown_capability_compiler.py` — explicit fenced-block capability compilation.
- `buddy_os/learning/requirement_traceability.yaml` — lifecycle traceability records.
- `tools/build_documentation_catalog.py` — current Dreamcobots-only Markdown catalog; it classifies tracked documents as `plan`, `needs_work`, `tested`, or `needs_testing`. Its `tested` override requires the exact verified commit, successful GitHub Actions URL, and existing `tests/` paths. It reads `config/documentation-status-overrides.json` and writes `command-center/data/documentation-status.json` plus `website/data/command-center/documentation-status.json`.
- `docs/documentation-status-register.json` — separate owner-review register; its current `entries` object is empty and is not the input read by the catalog generator.
- `docs/MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md` — December 6 cross-organization snapshot of 19 repositories and 2,149 Markdown/text files; semantic review is explicitly partial. It is not a live catalog.
- `BUDDY_ENGINEERING_INDEX.md` — canonical entry point and continuation order.

Generated reports must be regenerated by their owning tool. Do not hand-edit generated outputs to make the status look better.

## 5. Current recovery observations (2026-12-15)

These are candidate-branch findings from the inspected GitHub Actions runs, not a claim that `main` is failing:

- PR #19515 / branch `fix/canonical-fleet-boundary-in-success-program-20261215`: Code Trust Gate failed a Media Studio bridge contract test. The bridge uses safe lazy imports; the policy test expected obsolete `MEDIA_STUDIO_ROOT` and `sys.path.insert` symbols. The test was updated to assert the actual lazy-import contract. Fresh exact-head CI is still required.
- PR #19518 / branch `test/120-target-independence-regressions-20261215`: Native Local Foundry Contract failed because a test expected stale exception wording; the implementation correctly reports the v2 recipe contract. The assertion was updated. Fresh exact-head CI is still required.
- PR #19517 / branch `feat/dora-aft-training-strategy-20261215`: an earlier Training Strategy College Contract run failed because tensor hashing called NumPy in a CPU-only PyTorch environment. The inspected current branch implementation now hashes CPU tensor bytes without NumPy. Re-run the complete suite on the latest branch head; do not treat the old run as current proof.
- PR #19517 Fleet Runtime Truth: the full folder audit also recorded buddy (1,490 passed, 15 failed, 1 collection error) and buddy_os (219 passed, 1 failed, 1 collection error). Detailed collection traces identify `ModuleNotFoundError: jsonschema` in `tests/test_governed_receipts_api.py`; PR #19520 adds the shared pinned CI dependency to both Fleet Runtime Truth jobs. The other reported test failures still require per-test artifact traces and a fresh exact-head run; do not assume the dependency fix resolves all of them.\n- PR #19518 Full System Certification: the exact-head receipt was blocked by `production_runtime_smoke`. The readiness probe reported the database healthy but the application not ready; Stripe, Stripe webhook and OpenAI configuration were absent in that CI environment. This is an external configuration/readiness blocker, not permission to weaken certification.
- Repeated PR Review and MR Issue Gate startup notifications reported “No jobs were run.” Investigate workflow event/condition/permissions and branch-head context separately from test failures.

Links:
- [PR #19515](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19515)
- [PR #19517](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19517)
- [PR #19518](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19518)
- [PR #19520](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19520)
- [Full System Certification run](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49573515285)
- [Native Local Foundry Contract run](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49573515152)
- [Training Strategy College Contract run](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49573342852)
- [Code Trust Gate run](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49572512874)

## 6. Main-branch recovery snapshot (2026-12-15)

The inspected main-branch CI snapshot is commit `5fb508db0bf6d033469141bc99340c61e04be966`. These are separate, evidence-backed failure families:

- **Code Trust Gate:** the changed-code policy did not have a sufficiently direct focused test mapping for `tools/build_buddy_public_site.py`. PR #19524 adds a public-site preflight test and binds the builder to it.
- **Repository Implementation Quality Gate:** governed-agent schema validation rejected an invalid `commit_sha`, but its diagnostic omitted the instance field path expected by the contract test. PR #19524 includes the JSON path in validation errors.
- **Buddy Safe Generated-Artifact Repair:** the dependency-review tests expected a floating action tag and a path-filtered workflow, while the desired gate is present on every main PR and reports explicit not-applicable when no dependency files changed. PR #19524 aligns the workflow/test contract and keeps the third-party action SHA-pinned.
- **Buddy Preventive Engineering:** static test fixtures contained credential-shaped literals. PR #19521 constructs the synthetic fixtures at runtime. A fresh exact-head scan is still required.
- **Release Supply Chain Evidence:** the full-history Gitleaks triage inventory contains 310 findings across 252 fingerprint groups (249 generic API-key, 54 Stripe-shaped, 3 AWS access-key, 2 GitHub PAT and 2 private-key rule matches). PR #19521 removes current tracked fixture literals but does not erase history. Every historical finding remains manual-review-required; rotate any genuine credential before any explicitly approved history cleanup. No allowlist or force-push has been applied.
- **Daily branch health / PR preservation:** the classification unit tests passed, but GitHub returned HTTP 422 while generating one PR's changed-file diff and the audit aborted. PR #19525 prefers exact local three-dot diffs for same-repository PRs, uses the API for forks, and still marks unavailable coverage incomplete rather than passing it.
- **PR Review and MR Issue Gate:** GitHub returned `startup_failure` with zero jobs; the run could not be retried because no jobs were created. PR #19526 fixes a separate confirmed manual-dispatch bug by isolating the PR-only job and giving dispatch runs a unique concurrency key. It does not claim to explain GitHub's zero-job startup failure.

### Production and training evidence boundary

The main Full System Certification run reports `status=blocked`, `core_operational_certified=false`, `runtime_connections_verified=false`, and the sole explicit release blocker `production_runtime_smoke`. It does not authorize a fully-operational claim.

The same receipt reports:
- `production_ready_profiles = 0`
- `live_competitor_benchmarks_completed = 0`
- `live_end_to_end_profiles_passed = 0`
- `verified_live_resource_hosts = 0`
- `production_ready_divisions = 0`
- `indexed_divisions = 55` (45 canonical plus 10 supplemental in the older fleet/search catalog)

The canonical `config/model-fleet-120-registry.json` does independently contain **65 MasterBot records plus 55 separate domain-model records = 120 unique model targets**, with zero shared trainable backbones and zero adapter-only models counted. The 55 names in `config/generated/bots.catalog.json`'s division list exactly match the 55 domain-model names; the 65 MasterBot records are not all represented as separate division documents in the older DreamSearch index. Therefore the model-identity registry is present, but the user requirement that all 120 be represented as divisions is still an indexing/catalog integration gap. All 120 model records currently declare `SPECIFIED_NOT_TRAINED`, and their weight, tokenizer, lineage, optimizer, checkpoint, dataset-manifest, training-receipt and holdout paths are explicitly `PLANNED_PATHS_NOT_CREATED`. The registry is not training execution evidence. Capability slots, profile counts, manifests and plans are not training runs or production-ready models.

### Candidate repair status

- PR #19515: Media Studio bridge test contract corrected; exact-head CI pending.
- PR #19517: current branch head now uses NumPy-free CPU tensor-byte hashing and includes a regression test. The earlier failing run is tied to an older head; the Training Strategy College Contract has a fresh run queued on the current head.
- PR #19518: native foundry assertion corrected; exact-head workflow evidence must still be checked.
- PR #19520: adds `jsonschema` to Fleet Runtime Truth jobs. The prior folder audit also reported 15 failures in `buddy` and 1 in `buddy_os`; those failures remain unresolved until per-test artifact traces and fresh exact-head results are inspected.
- PR #19515 Fleet Runtime Truth also exposed three real failures in `tests/test_dreamco_investigation_profiles.py`: `BuddyOpenSourceLab` lacked the tested `investigation_plan` API. PR #19527 implements the governed, non-executing plan contract with authorization, scope, budget, immutable revision, credential-free URL, and no-secret/no-network gates. Merge/rebase prerequisites still apply before the fleet audit can be considered clean.
- PR #19521: removes credential-shaped literals from current security fixtures; historical findings remain blocked on manual review.
- PR #19524: current-main CI contract and focused-test repairs.
- PR #19525: PR continuity audit HTTP 422 fallback.
- PR #19526: PR auditor manual health dispatch correction.

No new capability in this audit has been promoted to `SANDBOX_VERIFIED`; sandbox plans and code presence are not sandbox execution receipts. No capability has been promoted to `PRODUCTION_READY`.

The current main-branch catalog snapshot contains **1,978 tracked Markdown files**: 1,945 `needs_testing` (98.3%), 32 `plan` (1.6%), 1 `needs_work` (0.1%), and **0 `tested`**. `config/documentation-status-overrides.json` currently has no overrides. Zero `tested` means no document currently meets the catalog's exact-commit + successful-run + tracked-test evidence rule; it does not prove every described feature is broken. The existing Command Center Docs tab reads this catalog, but its filter currently exposes only these four document-triage states.

The current documentation catalog generator remains a conservative four-state document classifier. The ten-stage lifecycle in this guide is the capability/release evidence model; it must not be represented as a completed per-document semantic review. The cross-organization 2,149-file inventory is a dated path snapshot, not proof that every file has been read, reconciled or tested.

Links:
- [PR #19521 — credential fixtures](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19521)
- [PR #19524 — mainline CI contract repairs](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19524)
- [PR #19525 — PR continuity audit fallback](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19525)
- [PR #19526 — PR auditor dispatch correction](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19526)
- [PR #19527 — governed investigation planning](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19527)
- [Main Full System Certification run](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49555959941)
- [Daily branch health run](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49496975215)
- [Release Supply Chain Evidence run](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49555959759)

## 7. Release and promotion rule

Promotion is monotonic and evidence-driven:

`UNKNOWN_UNREVIEWED → NEEDS_WORK → READY_FOR_TESTING → READY_FOR_SANDBOX → SANDBOX_VERIFIED → INTEGRATION_TESTED → LIVE_VERIFIED → PRODUCTION_READY`

A confirmed failure returns the affected capability to `FAILING_CONFIRMED` until repaired and reverified. External prerequisites use `BLOCKED_EXTERNAL_SETUP`. No lifecycle transition is automatic merely because a file, profile, workflow, dashboard control, or generated report exists.

The final status must be scoped: a subsystem can be production-ready while the overall platform remains blocked. Keep the 120 independent model targets, 65 MasterBots plus 55 separate domain models, and the 45,038,208-parameter target distinct from training execution evidence. A curriculum or training recipe is not a completed training run.
