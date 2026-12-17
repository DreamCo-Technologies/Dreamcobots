# Buddy Read-Only Pull Request Triage

## Purpose

This is the first, read-only stage of the Buddy PR catch-up workflow. It inventories open same-repository PRs, binds every check result to the exact head SHA, compares each head with current main, and produces a reviewable JSON/Markdown artifact.

## What it does

- Runs on PR opened/synchronize/reopened events, failures from six explicitly named core validation workflows, a four-hour schedule, or manual dispatch. The `workflow_run` allowlist excludes this triage workflow, preventing recursion. PR events use the default read-only `GITHUB_TOKEN`; no secrets or write permissions are granted. Because a `pull_request` workflow definition is taken from the PR merge commit, that definition must remain read-only. The job checks out only trusted `main` and never checks out, imports, installs, or executes PR source code. Newer read-only triage runs supersede obsolete runs for the same PR/head.
- Inspects up to 100 open PRs per batch (default 50).
- Captures exact PR head/base SHAs, main SHA, base branch, mergeability state, check-run outcomes, legacy commit-status contexts, and ahead/behind counts.
- Separates failed, pending, skipped/neutral, no-check, behind-main, non-main-base, conflict, and incomplete-inspection states.
- Redacts common credential and contact-identifier patterns from PR titles and API error summaries.
- Uses only the standard library and the read-only GitHub Actions token. Regression tests reject literal backslashes before GitHub expression markers so the token, repository, concurrency key, input limit, and artifact name resolve correctly.

The workflow-run trigger reads GitHub metadata only. It does not download or trust artifacts from the failed workflow; all check details are fetched directly from the GitHub API by exact commit SHA. The PR trigger is also metadata-only: the workflow uses a read-only token, no secrets, and trusted-main checkout, and does not execute PR source.

## Explicitly not done

- Does not check out, import, install, or execute pull-request code.
- Does not claim a root cause from a failed check name.
- Does not write branches, comments, labels, issues, or pull requests.
- Does not merge or deploy.
- Does not treat pending, skipped, cancelled, neutral, or incomplete checks as passing.

## Next stage

A separate, explicitly approved repair workflow may consume the exact-head report and propose a focused patch. Any PR-controlled tests must run in a separate, genuinely isolated environment with no publishing token, no mounted runner credentials, and no network access. Publishing must be a distinct least-privilege job that never executes the untrusted test artifact. This triage workflow deliberately does not implement that boundary by itself.
