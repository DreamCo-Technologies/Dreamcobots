# DreamCo daily portfolio scanning and Buddy engineering Bootcamp

## Objective

Run one efficient daily, read-only inventory across every repository the GitHub connection can access under DreamCo-Technologies. The connected organization inventory observed during implementation contains 19 repositories, but the scanner discovers the organization inventory live on every run; it does not hardcode 19 or assume that all repositories are accessible to a workflow token. It separately reconciles the 14 engineering/language-platform repositories in the specialist federation registry against the 14 independent Buddy assistant repositories in `config/completion/chat-requirements-registry.json`. The 14 assistant repositories are not substituted by the engineering repositories. Media Studio remains catalogued inside Dreamcobots and is not counted as a standalone repository.

## Canonical components

- Scanner: \`tools/dreamco_portfolio_scan.py\`
- Existing incident classification and pagination helpers: \`tools/buddy_hourly_reconciliation.py\`
- Canonical taxonomy: \`buddy_os/debugging/failure_taxonomy.yaml\`
- Policy: \`config/buddy-portfolio-scan-policy.json\`
- Daily workflow: \`.github/workflows/dreamco-daily-portfolio-scan.yml\`
- Focused tests: \`tests/test_dreamco_portfolio_scan.py\`
- JSON report: \`reports/dreamco-portfolio-scan.json\`
- Human-readable report: \`reports/DREAMCO_PORTFOLIO_HEALTH.md\`
- Bootcamp drill queue: \`reports/buddy-portfolio-bootcamp-queue.json\`
- Portfolio closure ledger: [Issue #19454](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19454)

## What is scanned

For each discovered repository, the scanner reads:
1. Repository metadata and default branch.
2. All paginated open issues.
3. All paginated open pull requests, recording base/head branch and exact SHAs.
4. Workflow runs over the last 30 days, including failures, cancellations, pending work, and successful observations, correlated against the exact current default-branch SHA.
5. Dependabot, code-scanning, and secret-scanning alert inventories.
6. The recursive Git tree for test files, source files, workflows, documentation, dependency manifests, security policy, and evidence-path candidates.
6. Dependabot, code-scanning, and secret-scanning alert inventories.
7. The specialist federation registry, specialist engineering catalog, and required independent assistant repository registry; expected-but-unavailable repositories are recorded as fleet gaps and Bootcamp tasks, not silently omitted. Secret scanning records alert metadata and source links only; it never retrieves or stores secret values.

The scanner records a direct GitHub URL for each issue, PR, failed run, repository, and tree source. It records missing README/license/tests/workflows/security-policy/dependency-manifest foundations as investigation candidates. A missing foundation is not silently converted into a code failure.

## Status board meanings

| Status | What it means |
|---|---|
| Working | A specific exact-commit check or independently verified behavior has a passing receipt. |
| Failing | A source-linked workflow, test, or runtime observation reports a failure. |
| Missing | An expected repository asset or required evidence has not been found. |
| Needs testing | Implementation or tests exist, but the required check has not been run against the current exact SHA. |
| Sandboxed | A real isolated execution receipt exists and verifies its source SHA, test result, and artifact hashes. A directory or filename containing "sandbox" is not enough. |
| Integration-tested | A real integration receipt verifies the connected components, exact versions, and outcome. |
| Live-verified | An authorized live observation exists with timestamp, scope, and source evidence. |
| Production-ready | All applicable functional, security, rights, privacy, cost, observability, recovery, and owner-approval gates pass. |

Repository test state is classified as missing test files, failing on the exact default-branch SHA, partial workflow success on that SHA with the full required-check set still unknown, or needs testing because no exact-head workflow evidence exists. A successful historical run is not treated as current.

Sandbox and integration path candidates are shown separately as RECEIPT_PATHS_PRESENT_UNVERIFIED. A path or filename is not a receipt. The central runtime-connection ledger counts signed sandbox/runtime receipts, and the production evidence ledger supplies the separate 24-hour soak and release-gate state. Live and production states remain unverified unless their own receipts exist.

## Efficient daily workflow

1. Discover the current organization repository list from GitHub; never use a stale fixed count.
2. Fetch paginated issue, PR, workflow-run, and tree metadata.
3. Preserve incomplete scans as blocked with the inaccessible repository and API error. A partial inventory is never presented as complete.
4. Produce a single JSON evidence bundle, Markdown summary, and Bootcamp learning queue.
5. Upload the report and queue as a 90-day workflow artifact and surface the Markdown report in the Actions run summary.
6. Use the source links to jump directly to the failing run, issue, PR, manifest, test, or repository instead of searching Google for context already in DreamCo.

The metadata scanner reads only four central JSON evidence manifests in addition to repository metadata and Git trees: the 120-model registry, separate 55-domain registry, production evidence ledger, and runtime connection evidence. It counts per-target weight/tokenizer/training-receipt/holdout file presence and records verified sandbox/runtime connection receipts and 24-hour soak state. A second read-only source scanner shallow-clones every discovered accessible repository and inspects tracked text files for implementation markers; it never runs repository scripts, tests, builds, hooks, or arbitrary commands. It classifies matches as test fixtures, learner exercises, abstract contracts, demo/mocks, blocked external integrations, documentation gaps, or unfinished production implementations. Findings link to exact source lines and redact source excerpts. Repository code remains untrusted until checked out in a separately isolated repair/test environment. The daily inventory is the fast index; focused diagnosis and execution happen only for selected findings.

## Buddy Bootcamp: learn by diagnosing and fixing

Every open issue, failed workflow, missing repository foundation, and source marker requiring review becomes a source-linked drill candidate. The intake adapter converts these candidates into the existing `dreamco.learning_execution_request.v1` contract and routes them through `buddy/bootcamp/live_learning_bridge.py`; the normal FleetExecutor remains the execution authority. The prepared packets remain awaiting approval and do not start execution or training. The existing `buddy/agent/agentic_workbench.py` provides deterministic tools (`symbol_map`, `search_repo`, `read_file`, `apply_patch`, `write_file`, `run_terminal`, `load_instructions`, and `review_diff`), but its `run_mission` explicitly returns `PLANNED_NOT_EXECUTED` because no reasoning adapter is configured. The portfolio intake does not yet bind those tools to repair tasks, so its requests are diagnosis plans only. Existing Stage 06 can still perform only its pre-approved deterministic generated-artifact repairs. The next repair-lane gate is to connect an explicit reasoning adapter to the guarded workbench, run it in a real isolated sandbox, and promote only reviewable PRs. Each drill must follow:

\`Observe \u2192 Baseline \u2192 Reproduce \u2192 Root cause \u2192 Repair candidate \u2192 Focused tests \u2192 Regression \u2192 Independent verification \u2192 Teach-back \u2192 Record\`

Buddy should learn the engineering method, not memorize the error text:
- classify the failure using the existing taxonomy;
- trace the issue to the exact source, workflow, commit, test, and owner;
- distinguish code defects from missing credentials, approvals, hardware, rights, or provider availability;
- reproduce the smallest deterministic case;
- propose the smallest durable fix;
- preserve failing tests and add a regression test;
- run the smallest useful test set before broader verification;
- compare before/after correctness, latency, resource use, and repair cost;
- explain the root cause and teach the reusable lesson back.

The generated queue defaults to \`training_eligible=false\` and \`rights_status=REVIEW_REQUIRED\`. Public repository visibility does not automatically authorize model training. Only approved, rights-cleared, privacy-reviewed, non-sensitive learning material may be promoted into the training corpus. User data and private holdouts remain private.

## What Buddy may repair

- Existing Stage 06 deterministic generated-artifact repairs may run only for the exact allowlisted paths and commands already governed by \`tools/buddy_safe_repair.py\`.
- Buddy may prepare a source-code repair candidate in an isolated branch/worktree after a separate sandboxed repair lane is approved and tested.
- Every candidate must include source issue/run links, baseline, exact base/head SHA, changed-path inventory, test plan/results, regression results, security/rights impact, rollback plan, and a teach-back record.
- Source code, tests, CI workflows, security/auth, cryptography, secrets, data rights, migrations, model registries, holdouts, training authorization, and deployment policies remain protected from automatic mutation.
- No automatic merge, deployment, production credential change, paid compute, model training, issue closure, branch deletion, or evidence deletion.

This is not a refusal to let Buddy repair code. It is the separation between **Buddy doing the engineering work** and **Buddy granting itself production authority**. Once the repair lane has isolated execution, bounded permissions, regression evidence, and PR-only promotion, Buddy can do substantially more of the coding and debugging itself.

## Access prerequisite for private repositories

The daily workflow uses \`DREAMCO_PORTFOLIO_READ_TOKEN\` when configured and falls back to the workflow's \`GITHUB_TOKEN\`. For complete organization coverage, configure the optional token as a fine-grained token or GitHub App installation token with read-only access to all intended repositories and the required contents, issues, pull requests, and Actions metadata. Do not grant write permissions for this scanner. If a private repository is inaccessible, the report marks it blocked and the coverage status incomplete; it never counts it as empty or healthy.

## Efficiency and data-science measures

The report records repository counts, issues and PRs, failed/pending/successful runs, missing foundations, category/severity distributions, and per-repository test/workflow inventory. Future extensions should add:
- time-to-first-diagnosis and time-to-verified-fix;
- repeated failure rate by stable fingerprint;
- exact-SHA duplicate workflow runs avoided;
- test pass rate with explicit numerator/denominator and skipped counts;
- flaky-test recurrence and rerun rate;
- repair success and regression rate;
- sandbox escape/security incident count;
- p50/p95 runtime and runner minutes by test family;
- cache hit rate and dependency-install time;
- evidence completeness and stale-receipt rate;
- verified fixes reused as Bootcamp lessons;
- provider/model calls and token spend, with deterministic scans targeting zero.

Do not report averages without denominators, combine different test populations, treat missing values as zero, or infer causality from correlations. Keep raw run records and exact sources inspectable.

## Validation

Run locally in a checked-out repository with GitHub CLI authenticated read-only:

\`\`\`bash
python -m pytest -q tests/test_dreamco_portfolio_scan.py
python tools/dreamco_portfolio_scan.py --org DreamCo-Technologies --max-pages 20 --workflow-days 30
python tools/dreamco_portfolio_source_scan.py
python buddy/bootcamp/portfolio_repair_intake.py
\`\`\`

A complete report is only complete when organization, issues, PRs, workflow runs, and every repository tree are fully paginated and accessible. A successful script exit does not certify any repository as production-ready.
