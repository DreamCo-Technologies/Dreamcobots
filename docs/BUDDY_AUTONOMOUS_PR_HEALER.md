# Buddy Autonomous PR Healer

## What it does

The batch workflow inspects up to 50 open same-repository pull requests per batch in one serialized runner. It is triggered by a failed GitHub check suite, a four-hour schedule, or manual dispatch. It reads check runs for the exact PR head SHA, excludes fork PRs, and treats workflow approval blocks as operational blockers rather than code defects. After each completed triage attempt it records a non-sensitive marker comment bound to the PR head SHA, main SHA, and a fingerprint of current check-run IDs/statuses/conclusions plus mergeability and mainline distance. Later batches skip only the same exact state, so a new commit, new main SHA, or changed check result can be reconsidered. This prevents the first 50 PRs from permanently occupying every scheduled batch. It distinguishes failed checks from queued, skipped, neutral, cancelled, and action-required states. It also compares every candidate branch with current main, so a branch that is behind main is queued for reconciliation even when its own checks are green.

Each eligible PR is handled in a detached temporary Git worktree. The healer fetches the PR and current main, attempts to reconcile main into the isolated candidate, and automatically resolves only JSONL conflicts where both index stages contain valid JSON objects. It canonicalizes and deduplicates records. Other conflicts are escalated for human repair.

For changed Python files, Ruff may apply its supported safe fixes. The workflow does not infer package names from import names, run pip installs based on tracebacks, rewrite generated model registries, choose one side of lockfiles, or apply unreviewed model-generated code.

The full repository pytest collection must succeed and collect at least one test. The complete pytest suite must then pass with at least one test actually executed and passed; an all-skipped suite is rejected even though pytest returns exit code zero. The receipt records collected, passed, and skipped test counts. Test subprocesses receive a small environment allowlist (PATH, temporary HOME/TMPDIR, locale, and Python bytecode control), not inherited runner variables or GitHub/cloud credentials. Checkout credentials are not persisted. Tests are rejected if they modify the tracked/untracked worktree state. PR-controlled tests run only inside a Docker container with network disabled, a read-only source bind mount, read-only root filesystem, dropped Linux capabilities, no-new-privileges, bounded PIDs/CPU/memory, and temporary writable filesystems. The container receives no GitHub token, cloud credentials, Docker socket, or host filesystem mounts beyond the candidate source (read-only). Fork PRs are excluded, and this workflow must not be given unrelated secrets. If Docker or the trusted sandbox image is unavailable, verification fails closed.

A verified repair is pushed to a new deterministic healer branch and opened as a **draft child PR targeting the original PR branch**. This creates a reviewable path for bringing the original PR forward to current main without force-pushing its branch or main. The healer rechecks the main SHA before publishing and defers if main moved during repair. The original PR is not considered caught up until the child PR is reviewed/merged and exact-head checks pass. No PR is auto-merged.

## Distillation and data handling

The module buddy/learning/repair_distiller.py writes an idempotent, provenance-only JSONL lesson after a successful non-empty test run with at least one passing test. It validates repository identity and full immutable Git SHAs, rejects symlinked lesson paths, and will not append duplicate lesson IDs. It stores repository/PR identity, immutable source/base/verified commit SHAs, root-cause categories, test receipt metadata, and SHA-256 digests of the observed failure trace and patch. **Raw failure traces and raw patches are never persisted in the lesson** because they can contain credentials, personal data, or proprietary source. The source PR head SHA identifies the failed workflow evidence; the verified commit SHA identifies the repair patch. The lesson stores both immutable references and never stores raw trace or patch contents.

A lesson is labelled VERIFIED_REPAIR_METADATA_NOT_YET_TRAINED and REVIEW_REQUIRED_BEFORE_MODEL_TRAINING. Passing pytest does not establish ownership, commercial licensing, model mastery, or training completion. The lesson is included in the draft repair PR, not pushed directly to main.

## Operational requirements

Configure repository secret BUDDY_HEALER_TOKEN as a fine-grained PAT or GitHub App token with repository permissions:
- Contents: read and write
- Pull requests: read and write
- Checks: read
- Actions: read

When the dedicated token is absent, a read-only readiness job publishes a BLOCKED configuration artifact and no repair job, code checkout, lesson, or write permission is activated. A manually requested repair still fails explicitly. Scheduled and event-triggered readiness checks report the blocker without retrying unavailable repair work. Availability is not proof that the token has the required permissions; the repair job retains its dedicated-token check.

The workflow runs every four hours or by manual dispatch, serializes all runs globally, and has a 330-minute job limit. The script has a 270-minute processing budget so the receipt can be uploaded before job timeout. It can defer remaining PRs when the budget expires.

## Deliberate limitations

This implementation currently has no configured LLM patch-synthesis adapter. It classifies observed failures and applies only the bounded deterministic repairs described above; cases requiring code reasoning are escalated. It does not install dependencies from inferred import names. A model-router endpoint, authentication contract, data-retention policy, and patch-review policy must be integrated and tested before enabling autonomous LLM patch generation.

The workflow itself must still complete a successful exact-head CI run and an initial supervised batch before production activation is declared. A passing unit test for the distiller is not proof that all PRs are healed. Every draft child PR must pass its own applicable repository checks and human review before it can be merged.


Before the pytest gate, the healer runs Ruff format, Ruff autofix/check, and Black `--check` on changed Python files. Formatter or lint failures stop the repair instead of being hidden. The trusted test image is built from the current `main` checkout and its dependency manifests; PR source is mounted read-only only at test time. The workflow checks out `main` explicitly, never the untrusted event SHA. Failed check-suite events for `main` itself are ignored to avoid a self-trigger loop.
