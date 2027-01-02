# Twelve Parallel Engineering Workstreams — File Ownership Contract

**Applies to:** the DreamCo / Dreamcobots production-readiness program  
**Baseline:** `main` at `9c1edaef7551d3257d1e13006f20570114b9381c`  
**Rule:** one owner per path. Parallel contributors may read across the repository, but may edit only their assigned paths. Cross-workstream changes are submitted as an integration request to the owning workstream; ownership is never inferred from who discovered the defect.

## Ownership matrix

| ID | Workstream | Exclusive editable paths |
|---|---|---|
| A | Repository inventory, architecture and traceability | `REPOSITORY_INVENTORY.*`, `REPOSITORY_ARCHITECTURE.md`, `REPOSITORY_DEPENDENCY_MAP.md`, `REPOSITORY_FEATURE_MATRIX.md`, `REPOSITORY_BLOCKERS.md`, `REPOSITORY_REMEDIATION_PLAN.md`, `REPOSITORY_REMEDIATION_PLAN.json`, `REPOSITORY_TESTING_MATRIX.md`, `REPOSITORY_PRODUCTION_READINESS.md`, `REPOSITORY_EVIDENCE_INDEX.md`, `CANONICAL_APPROVAL_REGISTER.*`, `ARCHITECTURE.md`, `SYSTEM_ARCHITECTURE.md`, `tools/repository_inventory/**` |
| B | Buddy core, operation lifecycle and memory | `buddy/core/**`, `buddy/memory/**`, `buddy_os/core/**`, `buddy_os/memory/**`, `database/**`, `migrations/**`, `schemas/memory/**`, `tests/core/**`, `App_bots/CommandCore.json` |
| C | 120-target Model Foundry and independent training | `buddy/model_foundry/**`, `model_foundry/**`, `config/model-fleet-120-registry.json`, `config/domain-55-training-registry.json`, `config/generated/division-model-*/**`, `artifacts/models/**`, `eval/models/**`, `benchmarks/models/**`, `schemas/models/**`, `tests/models/**` |
| D | Buddy Bootcamp, curricula and continuous learning | `buddy/bootcamp/**`, `data/bootcamp/**`, `study_packs/**`, `config/buddy-bootcamp-curriculum-v1.json`, `buddy/learning/continuous_learning_policy.md`, `tests/bootcamp/**` |
| E | Shared test harness, CI/CD and workflow integration | `.github/workflows/**`, `pytest.ini`, `conftest.py`, `.vscode/settings.json`, `scripts/test_matrix/**`, `tests/harness/**` |
| F | Security, dependency hygiene, sandbox and certification | `security/**`, `scripts/security/**`, `scripts/sandbox/**`, `buddy/sandbox/**`, `config/security/**`, `schemas/security/**`, `sbom/**`, `SECURITY_AUDIT.md`, `REPOSITORY_SECURITY_REPORT.md`, `requirements*.txt`, `package.json`, `package-lock.json`, `pyproject.toml` |
| G | GameTitan, ECS, quad-tree and GIS | `buddy/gaming/**`, `gaming/**`, `App_bots/GameTitan.json`, `game-builder.html`, `gaming.html`, `vibe-game-builder.html`, `schemas/gametitan/**`, `benchmarks/gametitan/**`, `tests/gaming/**` |
| H | CAP-11 Media Studio and ConsentVault | `media_studio/**`, `buddy/media/**`, `schemas/media/**`, `benchmarks/media/**`, `tests/media/**`, `config/buddy-creator-release-gates.json`, `docs/engineering/BUDDY_CREATOR_RELEASE_GATES.md` |
| I | Command Center, operational UI and Gmail intake | `command-center/**`, `website/command-center*`, `website/data/command-center/**`, buddy/integrations/gmail_intake.py (planned — not in the repository yet), `tests/command_center/**`, `tests/gmail_intake/**` |
| J | Fourteen specialist integrations and App_bots fleet profiles | `specialists/**`, `buddy/specialists/**`, `config/specialist-fleet/**`, `tests/specialists/**`, `App_bots/*.json` except `App_bots/GameTitan.json`, `App_bots/CommandCore.json`, and `App_bots/DreamPayments.json` |
| K | DreamPayments, Money OS and Stripe test-mode billing | `DreamPayments/**`, `money_os/**`, `money/**`, `server/routes/billing/**`, `server/services/billing/**`, `schemas/billing/**`, `config/billing/**`, `tests/billing/**`, `App_bots/DreamPayments.json` |
| L | Observability, performance, deployment and disaster recovery | `observability/**`, `scripts/backup/**`, `scripts/deployment/**`, `scripts/benchmarks/platform/**`, `benchmarks/platform/**`, `config/observability/**`, `tests/observability/**`, `DEPLOYMENT_GUIDE.md`, `DISASTER_RECOVERY.md`, `BENCHMARK_RESULTS.json`, `MASTER_PRODUCTION_READINESS_REPORT.md` |

## Shared-file and boundary rules

1. **No overlapping writes.** If a proposed change touches a path owned by another workstream, stop and submit a small integration request with the exact diff and test need. Do not edit the file in parallel.
2. **CI integration is centralized.** Workstreams B, C, D, F, G, H, I, J, K and L add tests under their owned `tests/<area>/**` roots. Workstream E alone wires those tests into shared workflows and test matrices.
3. **Dependency manifests are centralized.** Workstream F alone edits shared dependency manifests and lockfiles. Other workstreams submit dependency requests with version, reason, license, CVE status, and compatibility evidence.
4. **Cross-cutting schemas are namespaced.** Each stream owns only its `schemas/<stream>/**` namespace. A new shared contract is proposed to A for architecture/traceability review, then implemented by its designated runtime owner.
5. **No wildcard exceptions by convenience.** The three App_bots exceptions above have exactly one owner each. Any newly added profile must be allocated before implementation.
6. **Generated files retain their generator owner.** Never hand-edit a generated catalog, report, registry projection, or dashboard snapshot. Change the owning generator and regenerate deterministically.
7. **Evidence is append-only and attributable.** Each stream records commit SHA, exact test command, exit code, artifact checksum, and lifecycle transition in its owned evidence area. A status change is not valid without evidence.
8. **No authority escalation.** Workstream assignments do not authorize production deployment, payment execution, credential rotation, destructive actions, model promotion, private-data training, or merging. Those remain explicit human/policy approval gates.

## Integration checkpoints

- **Checkpoint 1:** A + E + F — complete inventory, reproducible baseline, P0 build/security triage.
- **Checkpoint 2:** B + E — core runtime, memory migrations, operation-state contracts and regression suites.
- **Checkpoint 3:** C + D + F + E — 120 independent target records, rights-cleared data, training/evaluation evidence, sandbox certification.
- **Checkpoint 4:** G + H + I + J + K — product suites integrated through E-owned workflows and contracts.
- **Checkpoint 5:** L + A + E + F — cross-system E2E, reproducible benchmarks, recovery drills, final evidence and 16-PR release bundle.

## PR packaging rule

The 16 PR scopes remain the release packaging plan. Each PR must have one clear primary owner, may include only explicitly approved integration files owned by E or A, must list exact paths, and must be tested on its exact head SHA. No merge or production deployment is performed by this workstream plan.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/gametitan-studio-page.test.mjs](tests/gametitan-studio-page.test.mjs)
- [tests/test_commandcore_bootcamp_smoke.py](tests/test_commandcore_bootcamp_smoke.py)
- [tests/test_commandcore_masterbot_orchestration.py](tests/test_commandcore_masterbot_orchestration.py)
