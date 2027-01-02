# Repository Recovery Control Plane

## Mission

One evidence-first operating system coordinates source inventory, CI failures, issue queues, pull requests, and branch recovery. It turns each finding into a traceable repair task, validates a proposed fix on its exact commit, and preserves unresolved work until post-repair verification.

## Connected workstreams

| Workstream | Implementation / owner PR | Required evidence |
|---|---|---|
| Whole-repository readiness registry | `tools/production_readiness_registry.py` | Tracked-path inventory, subsystem coverage, exact-SHA test receipts |
| Remote branch inventory and safe catch-up | `tools/buddy_branch_recovery.py` | Every branch head, main SHA, merge-base, ahead/behind, unique commits, disposition |
| Shared CI contract repairs | The pull request that repairs each contract | Reproduced root cause, regression test, exact-head required checks |
| Canonical CI incident fingerprinting and learning | `.github/workflows/dreamco-ci-incident-triage.yml`; `tools/buddy_failure_learning.py` | Stable workflow/job/step fingerprints, one canonical root-cause issue with per-run occurrence comments, and verified lessons only after regression proof; the current workflow allowlist and scheduled reconciliation remain integration gaps |
| GitHub queue snapshot | `tools/github_recovery_inventory.py`; `tools/recovery_queue.py` | Pagination-complete branches, open PRs/issues, and one-day workflow-run occurrence snapshot; queues link canonical CI incident issues instead of creating duplicate per-run incident tasks |

The control plane must not duplicate their engines or create a competing source of truth.

## End-to-end lifecycle

1. **Collect** — inventory tracked files, branches, PRs, issues, workflows, and failure artifacts. Record retrieval time, exact source SHA, API pagination, and completeness.
2. **Normalize** — the existing `dreamco-ci-incident-triage.yml` and `buddy_failure_learning.py` own CI workflow/job/step fingerprints and canonical incident occurrence history. Other findings use stable file/line, test, or branch identities. Do not create a second CI fingerprint or incident engine.
3. **Cluster** — reuse the existing CI incident fingerprint and issue ledger; distinguish repeated run occurrences from independent root causes. The recovery queue reports workflow-run counts separately and creates tasks from canonical issues, not one duplicate task per run.
4. **Prioritize** — `tools/recovery_queue.py` converts canonical open issues and PRs into stable, prioritized tasks. It reports recent CI failure/cancellation occurrence counts separately; the existing incident workflow owns CI root-cause grouping. Rank security/privacy and data-loss risks first, then broken mainline checks, release blockers, production defects, and backlog work. Preserve owner decisions and external blockers.
5. **Assign** — link every finding to its existing issue/PR or create a single canonical issue only when no matching record exists. Record dependencies and duplicate/superseded relationships.
6. **Repair** — reproduce on an isolated branch from current main; make the smallest safe correction; add regression coverage. Do not patch main directly.
7. **Verify** — run the affected tests plus dependent required checks against the exact candidate SHA. Preserve logs, artifacts, tool versions, and test scope.
8. **Review** — open/update a reviewable PR with finding IDs, root cause, changed paths, risk, test evidence, and rollback notes.
9. **Integrate** — merge only when the repository's branch protection permits it, required checks pass on the exact current head SHA, required human review approvals are present, the PR is not a draft, mergeability is true, and no blocking review threads remain. An assistant may execute a merge only under explicit owner authorization and must pass `expected_head_sha` to GitHub so a moved head is rejected. If any gate is missing, stale, failing, or ambiguous, stop and leave the PR open.
10. **Retest and learn** — rerun affected checks on the merge SHA, close findings only after post-merge evidence, and update Buddy's root-cause playbook with verified patterns.

## Branch recovery policy

- Never equate "behind main" with obsolete. Compute merge-base, ahead/behind, and unique commits.
- Classify branches as already-integrated, fast-forwardable, diverged-with-unique-work, unrelated-history, protected, PR-associated, or inspection-blocked.
- Preserve unique commits. For diverged branches, create an isolated reconciliation candidate and compare patch IDs / file-level changes before proposing a cherry-pick or rebase.
- Never auto-delete, force-push, rebase, or merge. Require owner approval for destructive or history-rewriting operations.
- Keep branch head SHA and source main SHA in every recovery artifact.

## Pull-request policy

For every open PR, capture head/base SHA, changed paths, draft/state, labels, reviews, required checks, mergeability, linked issues, and dependency relationships. Detect:
- stale base / divergence,
- duplicate or overlapping patches,
- conflicting files,
- failing or missing checks,
- security and secret-scanning findings,
- PRs superseded by merged work,
- unrelated or obsolete branches,
- review/owner decisions still required.

Do not bulk-close or merge PRs based on age, title similarity, or behind count.

## CI and issue repair policy

- A failed workflow run creates or updates a root-cause finding keyed by stable fingerprint.
- Retain every occurrence's run ID, workflow, job, step, exact SHA, event, branch, timestamps, and redacted annotation/log references.
- Inspect the first actionable failure; separate infrastructure cancellation, flaky tests, code defects, permissions, and external dependency outages.
- Fix shared root causes once, then run regression tests across all affected workflows.
- Never mark an issue fixed merely because a later unrelated run passed.
- Never weaken, skip, or replace governed tests to obtain a green check.

## Automation boundaries

The GitHub collector is read-only. It paginates API results and writes a sanitized JSON artifact; it does not include issue bodies, comments, secrets, or credential values. The deterministic queue builder writes JSON and Markdown task views for canonical open issues and PRs. Workflow-run records remain occurrence evidence; root-cause grouping stays with the existing CI incident workflow and learning helper. The queue does not create duplicate per-run CI tasks, close issues, change branches, or merge PRs. Workflow runs are collected for a configurable recent window (default 90 days); historical failures must remain represented by the durable issue/finding ledger.

The Git-native branch recovery inventory in `tools/buddy_branch_recovery.py` is authoritative for branch graph classification. The resumable GitHub compare batch in `tools/branch_audit.py` is a secondary cross-check only: it pins both the default-branch SHA and every branch head SHA at inventory start, and cannot independently authorize a recovery or deletion. Cleanup requires both inventories to be complete, the same exact branch head and main SHA to be classified `ALREADY_INTEGRATED_OLD_REF` by `tools/buddy_branch_recovery.py`, matching Git/API ahead and behind counts, explicit `has_open_pr: false`, plus fresh open-PR, protection, divergence, archive-tag, final-head, and atomic Git `--force-with-lease` checks. Malformed pages, unknown protection/PR state, a Git inspection error, or any disagreement blocks the action.

Repair automation may create isolated candidate branches and PRs only under separately reviewed permissions and explicit policy. It must never merge autonomously. A user-authorized assistant may merge only after every safe-merge gate above is independently verified on the exact head SHA. Delete, force-push, history-rewriting rebase, production deployment, external spending, and secret changes remain separately approval-gated; no broad merge authorization extends to those actions.

## Completion definition

The system is not complete until:
- every Git-tracked path and every remote branch is inventoried on a named SHA;
- every open PR and issue is paginated and reconciled;
- every workflow run in the declared time window is collected, and historical failures remain linked;
- every actionable finding has a stable ID, owner, severity, root cause, next action, and evidence;
- branch/PR/issue relationships and duplicates are resolved without losing unique work;
- repair candidates pass exact-SHA tests and review;
- post-merge verification is attached to the resulting main SHA;
- remaining external/owner blockers are explicit rather than hidden.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/branch_audit.py](tools/branch_audit.py); focused test: [tests/test_branch_audit.py](tests/test_branch_audit.py).
- Component: [tools/buddy_branch_recovery.py](tools/buddy_branch_recovery.py); focused test: [tests/test_buddy_branch_recovery.py](tests/test_buddy_branch_recovery.py).
- Component: [tools/buddy_failure_learning.py](tools/buddy_failure_learning.py); focused test: [tests/test_buddy_failure_learning.py](tests/test_buddy_failure_learning.py).
- Component: [tools/github_recovery_inventory.py](tools/github_recovery_inventory.py); focused test: [tests/test_github_recovery_inventory.py](tests/test_github_recovery_inventory.py).
