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

## Duplicate and recovery queues

Branches with the exact same head SHA are grouped as duplicate branch tips. This is strong evidence that the refs currently point to identical commit history, but their associated PRs and ownership still need checking before any archive decision.

The recovery queue prioritizes diverged branches with fewer unique commits first. This is an ordering aid, not a claim that the branch is conflict-free or safe to merge.

## Recovery rules
A branch thousands of commits behind with zero unique commits may already be fully represented in main. It is an archive candidate only after associated PRs, tags, and required content are checked.

A diverged branch with unique commits must be reconciled in an isolated branch created from current main. Inspect unique commits and changed paths; rebase or cherry-pick only with conflict detection and regression tests. Never force-push the source branch or merge a stale branch wholesale.

## Learning rules
Store decisions with repository, branch, exact main SHA, branch SHA, ahead/behind counts, linked PR, disposition, tests, and reviewer. A stale branch is not a training example. Only human-reviewed and verified recovery outcomes can become Buddy lessons. Conflicted or failed attempts remain unresolved incidents.

## Safety
The inventory is read-only on remote refs. It does not push, rebase, delete, open PRs, merge, or deploy. Reports are evidence and a recovery queue, not proof of merge readiness.


## Controlled recovery workflow

The manual recovery executor accepts one explicitly named source branch per run. It rebases only in an isolated local recovery branch, preserves merge structure where possible, stops on conflicts, performs whitespace and Python syntax checks, and packages a Git bundle. Publishing a draft PR requires the separate `create_recovery_pr=true` dispatch input. The publish job does not execute source-branch code, and no merge or source-branch update is performed.


## Failure and safety semantics

- A successful Git merge-base query records the exact shared ancestor.
- Exit code 1 means the histories are genuinely unrelated and routes the branch to manual review.
- Missing objects, other Git failures, process-launch errors, and command timeouts are inspection failures. They never become an "unrelated history" classification.
- Recovery runs only in a disposable worktree. The original remote branch is fetched and read but never rebased, force-pushed, deleted, or merged.
- A recovery artifact records the exact source SHA, main branch name and SHA, merge base, conflict paths, validation results, and whether any mutation occurred.
- A recovery PR is created only through an explicit workflow dispatch and remains a draft for human review.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_branch_recovery.py](tools/buddy_branch_recovery.py)
- [tools/buddy_branch_recovery_executor.py](tools/buddy_branch_recovery_executor.py)
- [tools/buddy_branch_recovery_ledger.py](tools/buddy_branch_recovery_ledger.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_branch_recovery.py](tests/test_buddy_branch_recovery.py)
- [tests/test_buddy_branch_recovery_executor.py](tests/test_buddy_branch_recovery_executor.py)
- [tests/test_buddy_branch_recovery_ledger.py](tests/test_buddy_branch_recovery_ledger.py)
