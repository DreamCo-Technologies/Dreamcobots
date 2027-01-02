# Buddy Autonomous Engineering and Fleet Recovery Adoption

**Status:** Reviewed architecture/adoption contract; implementation remains gated by the existing safe-repair foundation and exact-head tests.  
**Date:** 2026-12-14  
**Canonical repository:** `DreamCo-Technologies/Dreamcobots`  
**Delivery rule:** PR-based; repository owner merges. No direct writes to `main`.

## Decision

Adopt the useful capabilities in the proposed Buddy Self-Healer, Issue Healer, Fleet Reconciler, merge-queue generator, and storage-retention ideas by extending the existing systems. Do not install parallel controllers or copy the supplied scripts/workflows verbatim.

The repository already has:
- Stage 06 keyless deterministic generated-artifact repair planning in `stages/06_repo_repair/`.
- A fixed generated-artifact command/path allowlist in `tools/buddy_safe_repair.py`.
- A separate human-reviewed repair-PR promotion workflow in `.github/workflows/promote-safe-repair-pr.yml`.
- A PR Recovery Engine in `tools/pr_recovery_engine.py` that inventories open PRs, compares exact heads to main, detects sensitive paths, and classifies replayability without replaying or merging changes.
- Incident intake, fingerprinting, recurrence and learning foundations described by `docs/BUDDY_REPAIR_ORCHESTRATOR_SPEC.md` and `docs/BUDDY_REPAIR_ORCHESTRATOR_IMPLEMENTATION_PLAN.md`.
- A canonical 120-model registry and explicit training-blocked state in `config/model-fleet-120-registry.json`.

These are the extension points and sources of truth.

## Adopted operating model

1. **Observe before acting.** Normalize issue, workflow, PR and branch observations into one idempotent incident record. Record repository, ref, exact commit SHA, workflow/job/step IDs, timestamps, sanitized failure fingerprint, affected paths, severity, recurrence, evidence references and lifecycle state.
2. **Deduplicate before scheduling.** Prefer exact identity (repository + commit + workflow run/job/step + fingerprint); then use bounded symptom similarity to link probable duplicates for human confirmation. Never discard a distinct failure merely because its text resembles another incident.
3. **Diagnose deterministically first.** Run read-only metadata, syntax, import, schema, generated-output and focused-test diagnostics locally or in an isolated runner. Do not start a new Actions run when an equivalent exact-SHA check is already queued or running.
4. **Repair only known-safe classes automatically.** Extend the Stage 06 fixed command allowlist and generated-artifact roots through reviewed code and regression tests. Source-code, dependency, workflow, test, contract, policy, security, auth, migration and secret-related failures remain diagnosis-only until a separately approved repair lane exists.
5. **Bound retries.** Keep a maximum of three attempts per stable incident fingerprint, with backoff for transient provider failures. A retry must target only failed jobs where supported; do not rerun successful jobs. A changed commit creates a new verification identity and must be re-evaluated.
6. **Use isolated repair branches.** Every candidate is based on a recorded current base SHA, uses a unique incident/repair identity, and is created in a clean worktree. Do not overwrite an existing branch, force-push without an explicit expected-head lease, or push to `main`.
7. **Open reviewable PRs only after structural validation.** Validate exact changed-path inventory, normalized paths, file modes, diff size, secret patterns, protected-path policy, and duplicate PR identity. A successful local test is not a merge approval.
8. **Generate an exact-SHA merge queue.** Include PR number, head SHA, base SHA, required checks, changed paths, dependency edges, conflicts, review state and queue status. Re-fetch the head and required checks immediately before any merge eligibility decision. The queue is advisory; owner-controlled merge remains the default.
9. **Verify integration after merges.** Re-read the resulting main SHA, run the applicable required checks, and attach post-merge evidence. Never infer main health from a PR's prior green checks.
10. **Retain evidence safely.** Use bounded retention for disposable artifacts, but preserve security, certification, release, training, provenance and incident evidence according to their retention contracts. A cleanup job must be dry-run by default and must never delete evidence merely to achieve a storage target.

## Protected-path and execution firewall

The proposed three-path firewall is insufficient. The protected policy must be centralized, path-normalized and deny-by-default for repair automation.

At minimum, repair automation must not modify:
- `.github/workflows/**`, `.github/actions/**`, workflow policy, deployment and release configuration;
- Stage 06, its validators, repair allowlists, CI failure-report sanitizers and PR promotion validators;
- security, identity, authorization, secrets, cryptographic signing, supply-chain, provenance and trust-gate code;
- tests that enforce security, authorization, privacy, release, evidence or production gates;
- model registry, dataset rights, holdout, training authorization, checkpoint certification and release-gate contracts.

Path checks must reject absolute paths, traversal, alternate separators, symlinks, case/Unicode normalization ambiguities and paths that resolve outside the repository. The check must inspect both the declared path and the resolved destination. A repair must never be allowed to edit its own policy or validator.

## Workflow and credential isolation

The proposed workflow must not expose `OPENAI_API_KEY` or another privileged secret to code from a pull request. PR code is untrusted even when the branch is in the same repository. Do not run candidate scripts with write-capable credentials.

Use separate jobs and trust domains:
- PR verification: read-only token, no provider secrets, no write permissions.
- Trusted failure observation: metadata-only workflow-run intake; do not publish raw logs or tracebacks.
- Repair planning: keyless deterministic planner, no candidate execution.
- Candidate verification: isolated unprivileged runner, network disabled unless a specific test requires an allowlisted endpoint.
- PR promotion: trusted workflow code checks out only the trusted base, validates the candidate diff structurally, and opens a review-only PR.
- Deployment/release: separate protected environment with explicit owner approval.

Any model-assisted diagnosis is a later optional adapter. It receives only minimized, redacted evidence and selected source excerpts after secret scanning and prompt-injection handling. It cannot write directly to a branch or approve/merge a PR. Model output is an untrusted proposed patch and must pass the same validator and tests as any other candidate.

## Why the supplied scripts are not production-safe as written

The supplied examples are useful design input but must not be copied as executable automation:

- The proposed standard-library import injector relies on fragile log regexes, prepends imports without syntax-aware placement, and does not prove semantic correctness.
- It creates synthetic teacher-bank rows and a generic 120-entry `buddy-custom-001..120` list when files are absent. This would manufacture curriculum/model readiness and conflict with the canonical 65 MasterBot + 55 domain-model registries.
- The sample trainer command treats one synthetic task as readiness evidence. It cannot establish 120 independent trained models.
- The LLM endpoint is `https://openai.com`, not an API endpoint. More importantly, sending arbitrary failure logs and source files to a model requires explicit data minimization, secret redaction, privacy review and an approved credential boundary.
- The issue healer checks only branch names, resets branches with `git checkout -B`, force-pushes, and opens PRs without a trustworthy exact-head validation lifecycle. It can overwrite user work or create duplicate work.
- The fleet reconciler's proposed automatic union/ours-side lockfile handling can silently discard semantic changes. JSONL key collisions can overwrite records. Conflict resolution must be domain-aware and human-reviewed when semantic equivalence is not proven.
- Deleting every zero-ahead branch is unsafe: branches may be protected, referenced by an open PR, used by a release, or intentionally retained. A stale timestamp alone is not deletion authorization.
- The proposed artifact/run purger can delete certification evidence and logs needed for incident response. Retention must be class-based, not a blanket 24-hour/7-day purge.
- `cancel-in-progress: true` can cancel useful work and cause repeated runs; concurrency keys and cancellation policies must distinguish superseded PR-head checks from durable repair/incident work.
- Installing PyTorch in every repair job wastes runner time and is unnecessary for repository syntax, metadata and curriculum inventory checks. Install only pinned, minimal dependencies required by the selected test plan.

## Fleet reconciliation and merge-queue contract

The reconciler is initially **read-only**. It inventories branches and PRs, paginates to completion, records exact head/base SHAs, and classifies:
- identical to main / no unique commits;
- open PR with unique changes;
- orphan branch with unique changes;
- already represented by another PR or commit;
- stale/diverged;
- conflict;
- protected/sensitive-path candidate;
- unknown / incomplete inventory.

An incomplete API pagination, permission failure, missing SHA or unresolved branch identity must produce `BLOCKED_INCOMPLETE_INVENTORY`, never a partial success.

No automatic orphan consolidation, branch deletion, conflict resolution, force update, merge, or artifact deletion is enabled by this adoption. These operations require a separate narrowly scoped reviewed implementation with dry-run output, explicit allowlists, expected-SHA leases, rollback, audit records and owner approval.

The merge queue is built from file-level and dependency evidence, not only file overlap. Each entry records exact PR head SHA and base SHA, required checks at that head, review status, conflicts, dependency references, and a freshness timestamp. Any head or base change invalidates the entry and requires a fresh check. A PR's checks cannot be reused after a commit changes.

## Curriculum and 120-model readiness

Readiness checks must consume the canonical registries and existing curriculum generators:
- 65 independent MasterBot model identities;
- 55 independent domain-specialist model identities;
- 120 total independent full-weight model targets;
- the approved crosswalk remains a relationship map, not an identity merge;
- every target has its own curriculum, dataset-rights state, train/validation/holdout lineage, tokenizer, training run, checkpoint, evaluation and release identity.

The readiness sweeper may report missing artifacts and create reviewable work items. It must not seed fake curriculum content, invent datasets, create generic model identities, mark an unreviewed lesson complete, or launch training merely because a manifest exists.

Training remains blocked for each target until the existing model-fleet policy verifies rights-cleared data, compute approval, exact architecture migration, independent initialization, full-weight training, checkpoint hashes, private holdout evaluation and signed evidence. Inventory/readiness is not training proof.

## Efficiency policy and measurable outcomes

The engine should optimize verified work, not minimize a single counter at the expense of correctness.

Track:
- duplicate incident observations linked rather than reprocessed;
- duplicate workflow runs avoided by exact-SHA status checks;
- runner minutes spent on useful diagnostics and tests;
- cache hit rate and dependency installation time;
- retries per incident fingerprint;
- deterministic repair success rate;
- false repair and regression rate;
- time to verified resolution;
- PRs reused versus duplicated;
- stale queue entries invalidated before merge;
- retained evidence completeness and storage by evidence class;
- model/provider calls and token spend (target zero for deterministic workflows).

Do not promise zero runner minutes or zero duplicate runs: GitHub event delivery, required checks and external systems can produce unavoidable work. The measurable objective is to eliminate avoidable duplicate work while preserving every required verification gate.

## Implementation sequence and exit criteria

### Phase A — inventory and contract tests
- Refresh the full paginated PR, issue, branch and workflow-run inventory.
- Map existing Stage 06, incident learning, PR recovery, promotion and model readiness systems.
- Add regression fixtures for duplicate incidents, stale SHAs, incomplete pagination, protected paths, traversal, symlinks, malicious logs, secret-like strings, branch collisions and changed base/head SHAs.
- Exit: complete inventory with exact source timestamps and no duplicate controller.

### Phase B — deterministic incident and check coordinator
- Reuse existing incident fingerprint and Stage 06 planner.
- Add exact-SHA check lookup and in-flight-run suppression.
- Retry only failed transient jobs within the three-attempt budget.
- Exit: idempotent tests demonstrate one canonical incident and no duplicate run for the same eligible exact-SHA failure.

### Phase C — safe repair promotion
- Extend only the reviewed generated-artifact allowlist.
- Add isolated worktree, expected-head lease, structural diff validation and rollback receipts.
- Keep PR creation human-reviewable and merge owner-controlled.
- Exit: malicious fixtures cannot escape allowlists or modify protected gates; all successful repairs are represented by exact-head PRs.

### Phase D — fleet reconciliation and merge queue
- Build a read-only, fully paginated portfolio inventory first.
- Produce dependency-aware, exact-SHA merge queue with stale-entry invalidation.
- Do not delete branches or artifacts in this phase.
- Exit: fixture repositories prove correct classification, deduplication, dependency order, and stale SHA rejection.

### Phase E — curriculum and training readiness
- Audit canonical 65/55 registries, curriculum evidence and per-target training prerequisites.
- Report gaps without inventing content or training evidence.
- Exit: 120 targets are individually accounted for and each readiness state is backed by source evidence; no target is labeled trained without a real signed run receipt and checkpoint verification.

### Phase F — governed retention
- Inventory artifact classes and retention owners.
- Implement dry-run reporting and deletion previews only after required retention periods and evidence exceptions are approved.
- Exit: tests prove certification, security, training and release evidence cannot be purged by routine cleanup.

## Production promotion rule

This document is an adoption contract, not a claim that the autonomous engine is implemented or production-ready. Promote each phase only when its code, tests, exact-head CI, security review and operational evidence pass. Keep the current keyless Stage 06 behavior and human-reviewed PR promotion as the active safe baseline until a replacement passes the same gates.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/buddy_safe_repair.py](../../tools/buddy_safe_repair.py); focused test: [tests/test_buddy_safe_repair.py](../../tests/test_buddy_safe_repair.py).
- Component: [tools/pr_recovery_engine.py](../../tools/pr_recovery_engine.py); focused test: [tests/test_pr_recovery_engine.py](../../tests/test_pr_recovery_engine.py).
