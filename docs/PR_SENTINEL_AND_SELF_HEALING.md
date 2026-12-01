# DreamCo PR Sentinel and Controlled Self-Healing

## Design

1. The PR Sentinel inspects PR metadata, changed paths and textual diff. It does not check out or execute PR code.
2. Existing repository CI remains responsible for tests, schemas, dependency review, Code Trust, division coverage and other configured checks.
3. The controlled healer is manually dispatched against a same-repository non-main branch. It merges main only when conflict-free and applies Ruff to changed Python files. Conflicts abort for human review.

A separate workflow publishes one updatable report comment after the Sentinel workflow completes. The publisher checks that the originating run belongs to this repository and has an associated PR. It checks out trusted default-branch code and does not execute PR code.

## Sentinel policy

- Conventional Commit title validation is blocking.
- Sensitive file paths and known high-confidence credential patterns in the diff are blocking.
- Closing issue references are checked when present. Missing issue references are advisory because not every change requires an issue.
- Tests are not labelled passed by the Sentinel. Their status remains delegated to repository-required checks.
- Secret values are never copied into reports.

## Healer policy

- main is never a target and is never pushed to.
- Dirty worktrees are rejected rather than stashed or overwritten.
- All merge conflicts abort; no ours/theirs conflict selection is performed.
- Rights ledgers, lockfiles, manifests, schemas, migrations, model weights and generated registries are never overwritten automatically.
- No __init__.py files are created automatically.
- Ruff is applied only to changed Python files.
- The healer does not execute project tests while holding write credentials. After it pushes a PR branch, normal PR CI must rerun.
- A repair result is REPAIRED_PENDING_PR_CI, never certification or merge approval.

## Cost and trust

The scripts use Python's standard library; Ruff is installed for the manual healer job. GitHub-hosted runner minutes, artifact storage and organization plan limits still apply. Free usage is not guaranteed for every account or workload.

The Sentinel is a policy gate, not a complete secret scanner or static-analysis replacement. Enable GitHub secret scanning and push protection or a maintained scanner where available. Branch protection and required checks must use exact check names emitted by successful runs.


## Automatic failure recovery

The automatic failure workflow listens only to completed failures from the named DreamCo PR/repository validation workflows.

- Same-repository PR failures may receive a conflict-free main merge and Ruff-only changes on the exact PR branch SHA.
- If the PR branch has advanced since the failed run, the healer skips the stale repair.
- After a safe branch update, it dispatches the Repository Test Matrix and Fleet runtime truth workflows on that branch.
- A failure on main may produce a separate Ruff-only repair PR for Python files changed by the failing commit. The workflow never pushes to main.
- The automatic worker does not execute project tests while holding write credentials. Non-mechanical test failures, missing dependencies, rights failures, semantic conflicts and ambiguous repairs remain human-reviewed.
- The manual workflow_dispatch healer remains available for an owner-selected PR branch.
