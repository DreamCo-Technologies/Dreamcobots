# DreamCo Builder-Bot and Failure Taxonomy

**Purpose:** Give Buddy, Google-assisted reviewers, CI triage, and human maintainers one consistent vocabulary for classifying every builder bot, capability gap, failure, and production-readiness blocker.

## Canonical sources

- Bot inventory and control declarations: `buddy_os/registry/bot_registry.yaml`
- Failure categories and severity mapping: `buddy_os/debugging/failure_taxonomy.yaml`
- Machine-readable bot record contract: `schemas/builder_bot_record.schema.json`
- Hourly PR/issue/failure reconciliation: `tools/buddy_hourly_reconciliation.py`
- Safe PR branch refresh: `tools/branch_conflict_team.py`

Do not create parallel taxonomies. Extend these sources when new failure types or bot roles are discovered.

## Required bot classification

Each discovered bot record must carry:

| Field | Meaning |
|---|---|
| `id` | Stable bot identifier |
| `capability_domain` | Functional domain (or `UNCLASSIFIED` until verified) |
| `role` | Operational role, not a marketing description |
| `lifecycle_stage` | Highest lifecycle stage with required evidence |
| `readiness_state` | Verified, blocked, partial, or unclassified |
| `repository` | Canonical owner/repository |
| `modes` | Supported operating modes |
| `controls` | Declared control verbs; not proof of granted permissions |
| `permission_profile` | Actual verified permission profile or explicit unknown |
| `input_contract_ref` / `output_contract_refs` | Machine-readable I/O contracts |
| `test_suites` | Tests that exercise this bot's declared capabilities |
| `evidence_refs` | Exact commit-pinned test, sandbox, integration, and live evidence |
| `failure_families` | Taxonomy families this bot can detect or help remediate |

A newly discovered bot is recorded as `CATALOGUED` and `UNCLASSIFIED` until its contract and evidence are inspected. Do not invent a test suite, permissions, ownership, or runtime status to fill a field.

## Failure families

- **build:** syntax, compilation, type-checking, bundling, dependencies, assets.
- **runtime:** startup, crash, timeout, memory, concurrency, availability.
- **integration:** APIs, authentication, MCP, webhooks, providers, rate limits.
- **data:** schema, migrations, corruption, cache drift, serialization, provenance.
- **workflow:** CI, deployment, permissions, artifacts, secrets, action configuration.
- **security:** vulnerabilities, secret exposure, privilege, policy violations, unsafe execution.
- **quality:** flaky tests, regressions, accessibility, visual defects, performance, coverage.
- **architecture:** duplicate systems, circular dependencies, contract drift, coupling, ownership overlap.
- **product:** broken flows, missing capabilities, misleading status, unsafe defaults.
- **branch_management:** behind-main drift, merge conflicts, protected branches, stale bases, patch loss.
- **bot_agent:** tool contracts, sandbox escape, retry exhaustion, agent loops, bot identity.
- **evidence:** missing receipts, stale SHAs, invalid attestations, incomplete coverage, unsupported claims.
- **traceability:** orphaned issues/PRs, missing requirement/test links, approved work not tracked.
- **external_blocker:** missing owner secrets, hardware, provider outages, licensing, approvals.

## Severity and priority

The canonical taxonomy uses `sev0` through `sev4`. Reporting tools may map these to user-facing priorities:

| Priority | Severity | Meaning |
|---|---|---|
| P0 | sev0 | Emergency security or data-loss risk |
| P1 | sev1 | Production outage or critical user blocker |
| P2 | sev2 | Major degraded capability |
| P3 | sev3/sev4 | Limited regression, noncritical defect, or improvement |

Never lower severity merely to make a dashboard green.

## Production-readiness lifecycle

`CATALOGUED → DESIGNED → IMPLEMENTED → REPOSITORY_TESTED → SANDBOX_TESTED → INTEGRATION_TESTED → LIVE_VERIFIED → PRODUCTION_READY`

Each transition requires independent evidence for the exact commit. A passing unit test does not prove sandbox safety; a sandbox pass does not prove live integration; a live integration does not prove production readiness.

## PR and failure continuity

Every finding must link to its source issue, affected bot/subsystem, exact workflow run/job/step, failing commit, relevant files, candidate repair PR, test evidence, and remaining owner blocker. Every PR reconciliation must preserve unique patch content and provenance. A closed PR is not considered landed unless its merge commit is an ancestor of current main and the changed behavior/files are present.

## Google and public discovery

Public documentation and sanitized aggregate reports may be indexed by search engines. Private repository contents, secrets, personal data, raw internal logs, and private evidence must never be published. Report crawlability separately from actual Google indexing; indexing is not guaranteed.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/branch_conflict_team.py](../../tools/branch_conflict_team.py); focused test: [tests/test_branch_conflict_team.py](../../tests/test_branch_conflict_team.py).
- Component: [tools/buddy_hourly_reconciliation.py](../../tools/buddy_hourly_reconciliation.py); focused test: [tests/test_buddy_hourly_reconciliation.py](../../tests/test_buddy_hourly_reconciliation.py).
