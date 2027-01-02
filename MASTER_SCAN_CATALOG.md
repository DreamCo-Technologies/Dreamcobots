# Master Scan Catalog

This is the canonical catalog of repository-wide checks. Every scan execution must record timestamp, repository SHA, branch, scope, tool/version, command, exit code, duration, result, findings, evidence URI, and completeness.

| Scan family | Minimum scope | Required evidence | Status at registry introduction |
|---|---|---|---|
| Tracked-file inventory | All Git-tracked paths | Per-file inventory + SHA | Implemented by registry runner; CI test pending |
| Durable readiness history | Successful manual mainline scans | Run ID, exact source SHA, artifact digests, completeness and branch-audit progress | Implemented by dedicated ledger branch workflow; CI verification pending |
| Source/static analysis | Python, JS/TS, HTML, config, shell | Tool reports + exact SHA | UNASSESSED |
| Test discovery and execution | All test suites and governed commands | JUnit/coverage + exact SHA | UNASSESSED |
| Workflow health | Every workflow and recent run | Run IDs, conclusions, SHAs | Read-only paginated collector added; one-day run window; CI validation pending |
| Branch divergence | Every remote branch vs main | Ahead/behind + merge-base + head SHA | `tools/buddy_branch_recovery.py`; exact-head workflow evidence pending |
| PR reconciliation | Every open PR | Head/base SHA, checks, disposition | Read-only paginated open-PR collector added; CI validation pending |
| Issue reconciliation | All open issues | Pagination-complete issue snapshot | Read-only paginated issue collector added; CI validation pending |
| Dependency and supply chain | Manifests, lockfiles, advisories, provenance | Audit and SBOM evidence | UNASSESSED |
| Secrets and sensitive-data scan | Tracked source and history where authorized | Redacted findings only | UNASSESSED |
| API/security audit | Routes, auth, tenancy, permissions, rate limits | Route inventory + negative tests | UNASSESSED |
| Database integrity | Schemas, migrations, RLS, backups | Migration tests + restore proof | UNASSESSED |
| Integration probes | Every external provider and local adapter | Signed 2xx sandbox/live receipts | UNASSESSED |
| Model/fleet audit | 65 MasterBots + 55 domain models | Identity, architecture, training/eval receipts | UNASSESSED |
| Documentation drift | Requirements/docs vs implementation | Link and traceability reports | UNASSESSED |
| Accessibility/performance | User-facing pages and workflows | Automated + manual reports | UNASSESSED |
| Release/deployment | Build, package, Pages, backend, rollback | Artifact digest + deploy/rollback receipts | UNASSESSED |
| Operations/resilience | Logs, alerts, backups, DR, incident response | Recovery exercise evidence | UNASSESSED |
| Licensing/data rights | Dependencies, datasets, media, generated content | Provenance and license register | UNASSESSED |

## Recovery control plane

See `REPOSITORY_RECOVERY_CONTROL_PLANE.md` for the coordinated branch, PR, issue, CI-failure, repair, review, and post-merge lifecycle. `tools/github_recovery_inventory.py` writes a sanitized, paginated snapshot of branches, open PRs, open issues, and workflow runs from the most recent day. Branch ahead/behind calculations remain owned by `tools/buddy_branch_recovery.py`. The registry coordinates branch, PR, issue, CI-failure, and evidence collection. `tools/production_readiness_ledger.py` persists successful manual scan summaries and artifact SHA-256 digests to the dedicated `buddy-production-readiness-ledger` branch; this is history, not a readiness attestation.

## Run contract

- Run all applicable scans on every PR and the scheduled mainline cadence.
- Heavy scans may be scheduled or manually dispatched, but their skipped state must be visible.
- A scan failure must itself create a finding.
- Missing tools, permissions, credentials, or runners are BLOCKED_EXTERNAL, not success.
- Do not suppress a scan because a similar scan ran on another SHA.
- Never replace a comprehensive test command with a narrow generator or smoke test.
- Preserve raw machine-readable reports as CI artifacts with retention and digest metadata.
- Heuristic matches (TODO, FIXME, pass, NotImplemented, placeholder) are triage signals only; inspect context before classifying.

## Exit criteria

The catalog is fully covered only when every listed scan family has a defined command, scope, owner, cadence, failure policy, and evidence destination. A family may be marked not applicable only with a written rationale and reviewer.

## Expanded scan coverage discovered from repository recovery and prior Buddy work

The families below are mandatory catalog entries. They must be wired into the runner or explicitly reported as blocked/not applicable; listing them does not imply they have run or passed.

| Scan family | Minimum scope | Required evidence | Status |
|---|---|---|---|
| Import and dependency graph | Python/JS/TS imports, package manifests, lockfiles, optional/runtime dependencies | Resolved graph, missing/cyclic imports, version conflicts | UNASSESSED |
| Build and packaging | Every app, package, wheel, container, static bundle, generated distribution | Reproducible build logs, artifact digests, install/launch smoke tests | UNASSESSED |
| Change-impact and focused-test mapping | Every changed executable/source/workflow/config file | Policy mapping, selected tests, exact SHA and test results | UNASSESSED |
| Workflow security and permissions | All Actions workflows, reusable workflows, third-party actions, tokens, permissions, triggers | Permission inventory, pinning/provenance checks, trigger/fan-out audit | UNASSESSED |
| Configuration and environment contract | Env vars, secrets references, feature flags, service config, defaults | Required/optional matrix, validation tests, redacted missing-config report | UNASSESSED |
| Generated-artifact freshness | Generated JSON, registries, catalogs, code, docs, lockfiles | Deterministic regeneration and zero-diff check | UNASSESSED |
| Code-trust and executable-file audit | Executable paths, trust policy, focused tests, file modes, shebangs | Trust-policy report and focused-test receipts | UNASSESSED |
| Static quality and maintainability | Formatting, lint, types, complexity, dead code, TODO/pass/NotImplemented triage | Tool reports; reviewed false-positive dispositions | UNASSESSED |
| Test health and flakiness | Test discovery, retries, quarantine, runtime, nondeterminism | JUnit history, flake fingerprints, owner and expiry | UNASSESSED |
| API route and schema inventory | HTTP routes, request/response schemas, auth and error contracts | Route manifest, contract tests, negative tests | UNASSESSED |
| Frontend route and asset integrity | Pages, links, scripts, styles, static data, navigation targets | Crawl/link report, build and browser evidence | UNASSESSED |
| Accessibility and browser/device compatibility | Keyboard, screen readers, contrast, responsive layouts, supported browsers/devices | Automated and manual audit results | UNASSESSED |
| Performance, load and cost | API/UI latency, throughput, resource use, token/model/provider spend | Reproducible benchmark reports and budgets | UNASSESSED |
| Database and tenant isolation | Schema, migrations, constraints, RLS, roles, ownership boundaries | Non-superuser RLS tests, migration and restore receipts | UNASSESSED |
| Payments and financial integrity | Checkout, webhooks, idempotency, ledger, refunds, reconciliation | Sandbox transaction and reversal evidence; no live spend | UNASSESSED |
| OAuth and connector lifecycle | Gmail and other connectors, scopes, refresh/revocation, webhooks, retries | Read-only scope proof, token lifecycle tests, audit trail | UNASSESSED |
| Privacy, consent and data lifecycle | Camera/media, personal data, retention, deletion, export, sharing | Permission/consent tests, data-flow and retention evidence | UNASSESSED |
| Local/offline and device capability | Local models, LAN services, pairing, TV/electronics, offline fallbacks | Offline test matrix, permission checks, device compatibility | UNASSESSED |
| Dataset quality and provenance | Dataset manifests, schema, duplicates, leakage, licensing, lineage | Dataset fingerprints, quality reports, holdout separation | UNASSESSED |
| Model architecture and training truth | All 120 independent targets, parameter counts, tokenizer, optimizer, checkpoints | Per-target training receipts, nonzero loss/gradients, weight delta, eval | UNASSESSED |
| Model benchmark and routing quality | 500-model matrix, task coverage, route selection, safety, cost, latency | Reproducible task-level scores and confidence intervals | UNASSESSED |
| Knowledge and retrieval quality | Corpus coverage, indexing, retrieval, freshness, citations, access control | Retrieval evaluation, source provenance, access-boundary tests | UNASSESSED |
| Specialist repository and service integration | All named specialist repos, portals, package/API compatibility | Repository inventory, version matrix, integration tests | UNASSESSED |
| Resilience, backup and disaster recovery | Queues, schedulers, persistence, backups, restore, retries, failover | Failure-injection and restore exercise receipts | UNASSESSED |
| Incident and operational readiness | Alerts, SLOs, runbooks, escalation, audit log, incident response | Alert delivery and tabletop/drill evidence | UNASSESSED |
| Legal, licensing and creator-rights enforcement | Dependencies, datasets, media, likeness, commercial use and consent ledger | License/provenance scan and enforcement tests | UNASSESSED |
| Competitor parity and differentiation | Comparable capability tasks, privacy/offline/control, reliability, latency and cost | Dated source-backed matrix and reproducible benchmark results | UNASSESSED |

| Coding-style library coverage | All requested style IDs, examples, templates and routing rules | Catalog completeness, duplicate/missing IDs, provenance and policy checks | UNASSESSED |
| Generator library coverage | All requested generator types and their owning implementations | Generator registry, schema, deterministic output and error-path tests | UNASSESSED |
| Bootcamp/course lifecycle | Courses, lessons, rights, ingestion, summaries, sandbox, grading, learner accounts and certification | Content/rights provenance, learner isolation, grading integrity and completion receipts | UNASSESSED |
| System/division identity coverage | Every proposed system and division identity, including the 2,200-system / 220-division historical specification | Unique IDs, ownership, duplicate/missing mappings, implementation state and per-system evidence | UNASSESSED |
| 500-model benchmark matrix | Every registered model and task/combination in the current benchmark manifest | Manifest count, task coverage, execution receipts, per-lane failures and reproducible scores | UNASSESSED |
| Runtime telemetry and regression truth | All runtime targets, service probes, model/agent lanes and scheduler heartbeats | Timestamped runtime receipts, pass/fail totals, latency and regression fingerprints | UNASSESSED |

### Catalog completeness rule

This expansion consolidates scan needs found in the current recovery work and available prior-conversation context. It is not proof that every historical conversation has been individually reconciled. Keep a separate chat-to-requirement traceability register; add newly discovered scan families through reviewed catalog changes, and never mark the catalog complete while a known scan source or requirement remains unmapped.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_branch_recovery.py](tests/test_buddy_branch_recovery.py)
- [tests/test_buddy_branch_recovery_executor.py](tests/test_buddy_branch_recovery_executor.py)
- [tests/test_buddy_branch_recovery_ledger.py](tests/test_buddy_branch_recovery_ledger.py)
