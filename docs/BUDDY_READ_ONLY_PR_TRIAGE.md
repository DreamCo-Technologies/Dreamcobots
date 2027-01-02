# Buddy Read-Only Pull Request Triage

## Purpose

This is the first, read-only stage of the Buddy PR catch-up workflow. It inventories open same-repository PRs, binds every check result to the exact head SHA, compares each head with current main, and produces a reviewable JSON/Markdown artifact.

## What it does

- Runs when a PR opens, synchronizes, or reopens; after failed PR-triggered runs from an explicit allowlist of validation workflows; on a four-hour schedule; or by manual dispatch. The allowlist excludes this workflow itself and prevents recursive failure triggers. It checks out only `main`; it never checks out or executes PR code. A newer PR-update inspection supersedes an older one for the same PR, while each failed workflow-run event has its own run-ID group.
- Inspects up to 100 open PRs per batch (default 50).
- Captures exact PR head/base SHAs, main SHA, base branch, mergeability state, check-run outcomes, legacy commit-status contexts, and ahead/behind counts.
- Separates failed, pending, skipped/neutral, no-check, behind-main, non-main-base, conflict, and incomplete-inspection states.
- Redacts common credential and contact-identifier patterns from PR titles and API error summaries.
- Uses only the standard library and the read-only GitHub Actions token. Regression tests reject literal backslashes before GitHub expression markers so the token, repository, concurrency key, input limit, and artifact name resolve correctly.

The workflow-run trigger accepts failed `pull_request` or `pull_request_target` upstream events only. Push, schedule, dispatch, and other non-PR completions produce an explicit not-applicable message without checkout or API inspection; mainline incidents remain the incident workflow's responsibility. A PR-triggered failure without a confirmed association still fails closed rather than claiming a successful inspection. The workflow-run trigger reads GitHub metadata only. It does not download or trust artifacts from the failed workflow; all check details are fetched directly from the GitHub API by exact commit SHA.

## Explicitly not done

- Does not check out, import, install, or execute pull-request code.
- Does not claim a root cause from a failed check name.
- Does not write branches, comments, labels, issues, or pull requests.
- Does not merge or deploy.
- Does not treat pending, skipped, cancelled, neutral, or incomplete checks as passing.

## Next stage

A separate, explicitly approved repair workflow may consume the exact-head report and propose a focused patch. Any PR-controlled tests must run in a separate, genuinely isolated environment with no publishing token, no mounted runner credentials, and no network access. Publishing must be a distinct least-privilege job that never executes the untrusted test artifact. This triage workflow deliberately does not implement that boundary by itself.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_pr_triage.py](tools/buddy_pr_triage.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_pr_triage.py](tests/test_buddy_pr_triage.py)
- [tests/test_buddy_pr_triage_workflow.py](tests/test_buddy_pr_triage_workflow.py)
