# DreamCo Master Engineering Tracker

**Baseline:** main at 9c1edaef7551d3257d1e13006f20570114b9381c
**Canonical model target:** 120 independent full-weight models (65 MasterBots + 55 separate domain models), exactly 45,038,208 parameters each.
**Ownership contract:** docs/engineering/12_WORKSTREAM_FILE_OWNERSHIP.md.
**Machine-readable source of truth:** REPOSITORY_REMEDIATION_PLAN.json.

> This is an execution ledger, not a completion claim. Update statuses only with exact commit SHAs, executed commands, exit codes, sandbox receipts and artifact hashes.

## Verified live repository baseline

| Measure | Value |
|---|---:|
| Recursive Git tree | 8,209 entries (7,597 files + 612 directories) |
| Tracked blob bytes | 226,171,201 |
| Workflow YAML files | 309 |
| App_bots JSON specs | 57 |
| Tests / docs | 896 / 541 files |
| Model targets | 120 (65 MasterBots + 55 distinct domains) |
| Crosswalk | 45 primary + 10 collaborator + 20 shared-platform; zero unresolved |
| Model training | 0 verified trained-weight artifacts in tracked tree |
| Rust / C / Swift | No Rust/C sources or manifests; one Swift source, no Package.swift |
| ZIP verification | Blocked; archive bytes unavailable |

The reported ZIP metadata is 8,210 entries, 38,015,066 compressed bytes and 226,171,201 uncompressed bytes. The live tree has 8,209 entries; the extra entry is consistent with a ZIP root directory. Matching uncompressed bytes is a consistency check, not proof of ZIP identity.

## Twelve parallel workstreams

| ID | Workstream | Priority | Tasks |
|---|---|---:|---:|
| A | Repository inventory, architecture and traceability | P0 | 2 |
| B | Buddy core, operation lifecycle and memory | P1 | 2 |
| C | 120-target Model Foundry and independent training | P2 | 2 |
| D | Bootcamp, curricula and continuous learning | P2 | 2 |
| E | Shared test harness, CI/CD and workflow integration | P0 | 2 |
| F | Security, dependency hygiene, sandbox and certification | P0 | 2 |
| G | GameTitan, ECS, quad-tree and GIS | P4 | 2 |
| H | CAP-11 Media Studio and ConsentVault | P4 | 2 |
| I | Command Center, operational UI and Gmail intake | P4 | 2 |
| J | Fourteen specialist integrations and App_bots fleet | P4 | 2 |
| K | DreamPayments, Money OS and Stripe test-mode billing | P4 | 2 |
| L | Observability, performance, deployment and disaster recovery | P5 | 2 |

Each task in the JSON has a unique ID, description, priority, workstream, affected files, dependencies, implementation/test/sandbox status, evidence, blockers and acceptance criteria.

## Highest-priority blockers

1. ZIP archive hash, CRC and path safety cannot be verified until the ZIP bytes are accessible.
2. Daily distillation run 49819696197 failed: the portfolio scan did not create reports/dreamco-portfolio-scan.json; daily cycle then failed with FileNotFoundError. The final fail-closed gate correctly rejected the run.
3. PRs #19567, #19571 and #19572 overlap the same daily workflow. Consolidate into one current-main implementation; do not merge overlapping branches independently.
4. The 120 registries are specifications, not trained models. Per-target data rights, private holdouts, signed run tickets, compute authorization, optimizer steps, measured tensor deltas, checkpoint reload and independent evaluation remain required.
5. Rust/C suites cannot be claimed without source/manifests; Swift package tests cannot run without Package.swift.
6. Main exact-head status was pending and Master Preflight run 49841076211 was queued at the inventory refresh.

## Sixteen-PR merge plan

| PR | Scope | Owner | Current reference |
|---|---|---|---|
| PR-01 | Repository integrity, inventory and architecture | A | #19573 draft |
| PR-02 | Core CI/CD, test discovery and automated test matrix | E | #19567/#19571/#19572 overlap; consolidate |
| PR-03 | Security, secret hygiene, SBOM and dependency upgrades | F | Not yet reconciled |
| PR-04 | Buddy core, operation state machine and memory migrations | B | Not yet reconciled |
| PR-05 | Model Foundry and exact 45,038,208-parameter runtime | C | #19437 stale; do not merge as-is |
| PR-06 | 120-target registry, graph integrity and curricula | C/D | #19518 follow-up tests; reconcile on current main |
| PR-07 | Bootcamp, license policy and continuous learning | D | #19477 stale; reconcile #19519/#19515 |
| PR-08 | Held-out evaluation, contamination and 100-task benchmark | C | Not yet reconciled |
| PR-09 | Isolated sandbox and certification gate | F | #18997 stale/rebase required |
| PR-10 | Fourteen specialist health contracts and integrations | J | Not yet reconciled |
| PR-11 | Command Center live dashboards and telemetry | I | #19519 related projection |
| PR-12 | GameTitan ECS, quad-tree, GIS/OSM and CAD | G | #19566 open; #19555 merged foundation |
| PR-13 | CAP-11 Media Studio and ConsentVault | H/F | #19473 merged; #19568 open |
| PR-14 | Python/C/Rust/Swift language arena | E/L | Not yet reconciled |
| PR-15 | DreamPayments and Stripe test-mode billing | K | Not yet reconciled |
| PR-16 | Observability, performance and disaster recovery | L | Not yet reconciled |

## Integration checkpoints

1. A + E + F: inventory, traceability, CI baseline, P0 security/build triage.
2. B + E: Buddy lifecycle, memory, migrations and regression suites.
3. C + D + F + E: 120 targets, curricula, rights, training runtime and sandbox gates.
4. G + H + I + J + K: GameTitan, Media, Command Center, specialists and billing.
5. L + A + E + F: cross-system E2E, benchmarks, recovery drills and certification.

## Operating rules

- One workstream edits each owned path; cross-owner changes require an integration request.
- Workstream E alone edits shared CI workflows and test-matrix integration.
- Workstream F alone edits shared dependency manifests and lockfiles.
- Generated files are changed through their canonical generators.
- Human approval remains required for merges, production deployment, payment execution, credential rotation, paid compute, destructive actions, model promotion and private-data training.
- The canonical APR-020 blueprint is vocab 512 / hidden 384 / 19 layers / 8 heads / FFN 1,536; older 512-hidden / 12-layer notes are superseded.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_dreamco_repository_master_map.py](tools/generate_dreamco_repository_master_map.py)
- [tools/build_engineering_gap_closure_plan.py](tools/build_engineering_gap_closure_plan.py)
- [tools/build_dreamco_institute_resource_plan.py](tools/build_dreamco_institute_resource_plan.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
