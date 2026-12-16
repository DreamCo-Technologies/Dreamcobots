# Buddy Autonomous PR Healer

## What it does

The batch workflow inspects up to 80 oldest-updated open pull requests in one serialized runner. It reads check runs for the exact PR head SHA, excludes fork PRs, and treats workflow approval blocks as operational blockers rather than code defects.

Each eligible PR is handled in a detached temporary Git worktree. The healer fetches the PR and its base, attempts to reconcile the latest base, and automatically resolves only JSONL conflicts where both index stages contain valid JSON objects. It canonicalizes and deduplicates records. Other conflicts are escalated for human repair.

For changed Python files, Ruff may apply its supported safe fixes. The workflow does not infer package names from import names, run pip installs based on tracebacks, rewrite generated model registries, choose one side of lockfiles, or apply unreviewed model-generated code.

The full repository pytest collection must succeed and collect at least one test. The complete pytest suite must then pass. Test subprocesses receive a small environment allowlist (PATH, temporary HOME/TMPDIR, locale, and Python bytecode control), not inherited runner variables or GitHub/cloud credentials. Checkout credentials are not persisted. Tests are rejected if they modify the tracked/untracked worktree state. This is an isolated source snapshot, not an OS/container or network sandbox: test code still runs with the runner user's filesystem and network privileges. Fork PRs are excluded, and this workflow must not be given unrelated secrets.

A verified repair is pushed to a new deterministic healer branch and opened as a **draft child PR targeting the original PR branch**. The original PR branch and main are never force-pushed. No PR is auto-merged.

## Distillation

The module buddy/learning/repair_distiller.py writes a JSONL lesson only after a successful non-empty test run and requires both a real failure trace and a non-empty patch. It stores source/head/base/verified commit identifiers, failure and patch hashes, the test command and collected test count. Known secret shapes cause the sample to be rejected rather than silently stored.

A lesson is labelled VERIFIED_REPAIR_CANDIDATE_NOT_YET_TRAINED and REVIEW_REQUIRED_BEFORE_MODEL_TRAINING. Passing pytest does not establish ownership, commercial licensing, model mastery, or training completion. The lesson is included in the draft repair PR, not pushed directly to main.

## Operational requirements

Configure repository secret BUDDY_HEALER_TOKEN as a fine-grained PAT or GitHub App token with repository permissions:
- Contents: read and write
- Pull requests: read and write
- Checks: read
- Actions: read

The workflow runs every four hours or by manual dispatch, serializes all runs globally, and has a 330-minute job limit. The script has a 270-minute processing budget so the receipt can be uploaded before job timeout. It can defer remaining PRs when the budget expires.

## Deliberate limitations

This implementation currently has no configured LLM patch-synthesis adapter. It classifies observed failures and applies only the bounded deterministic repairs described above; cases requiring code reasoning are escalated. It does not install dependencies from inferred import names. A model-router endpoint, authentication contract, data-retention policy, and patch-review policy must be integrated and tested before enabling autonomous LLM patch generation.

The workflow itself has not been run against the repository's full PR fleet in this change. A passing unit test for the distiller is not proof that all PRs are healed. The first scheduled/manual run must be reviewed through its receipt and draft repair PRs.
