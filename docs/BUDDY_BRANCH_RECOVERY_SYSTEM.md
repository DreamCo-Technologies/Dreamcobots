# Buddy Branch Recovery System

## Purpose
Inventory every remote branch against the exact current `main` commit, distinguish stale refs from unique work, and build an evidence-backed recovery queue for repositories with thousands of branches.

## Inventory
- Fetch all remote branch refs in one Git operation.
- Capture the exact main SHA and every branch-tip SHA.
- Compute ancestry-based ahead/behind counts using Git's merge-base and rev-list.
- Classify branches as `UP_TO_DATE`, `ALREADY_INTEGRATED_OLD_REF`, `AHEAD_OF_MAIN`, `DIVERGED_WITH_UNIQUE_WORK`, `UNRELATED_HISTORY`, or `INSPECTION_INCOMPLETE`.
- Publish JSON and Markdown reports with per-branch evidence.
- Run nightly or manually from GitHub Actions.

## Recovery rules
A branch thousands of commits behind with zero unique commits may already be fully represented in main. It is an archive candidate only after associated PRs, tags, and required content are checked.

A diverged branch with unique commits must be reconciled in an isolated branch created from current main. Inspect unique commits and changed paths; rebase or cherry-pick only with conflict detection and regression tests. Never force-push the source branch or merge a stale branch wholesale.

## Learning rules
Store decisions with repository, branch, exact main SHA, branch SHA, ahead/behind counts, linked PR, disposition, tests, and reviewer. A stale branch is not a training example. Only human-reviewed and verified recovery outcomes can become Buddy lessons. Conflicted or failed attempts remain unresolved incidents.

## Safety
The inventory is read-only on remote refs. It does not push, rebase, delete, open PRs, merge, or deploy. Reports are evidence and a recovery queue, not proof of merge readiness.
