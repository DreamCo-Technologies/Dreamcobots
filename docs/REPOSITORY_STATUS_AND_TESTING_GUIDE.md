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
- `docs/documentation-status-register.json` — explicit evidence-backed status overrides; its current empty entries mean no manual override is established.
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

## 6. Release and promotion rule

Promotion is monotonic and evidence-driven:

`UNKNOWN_UNREVIEWED → NEEDS_WORK → READY_FOR_TESTING → READY_FOR_SANDBOX → SANDBOX_VERIFIED → INTEGRATION_TESTED → LIVE_VERIFIED → PRODUCTION_READY`

A confirmed failure returns the affected capability to `FAILING_CONFIRMED` until repaired and reverified. External prerequisites use `BLOCKED_EXTERNAL_SETUP`. No lifecycle transition is automatic merely because a file, profile, workflow, dashboard control, or generated report exists.

The final status must be scoped: a subsystem can be production-ready while the overall platform remains blocked. Keep the 120 independent model targets, 65 MasterBots plus 55 separate domain models, and the 45,038,208-parameter target distinct from training execution evidence. A curriculum or training recipe is not a completed training run.
