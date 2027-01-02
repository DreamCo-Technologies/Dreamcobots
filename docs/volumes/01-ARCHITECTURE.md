# Volume 01 — DreamCo System Architecture

## Purpose and boundaries

This volume describes the system's intended composition, repository ownership, contracts, dependency boundaries, and architecture decision history. It is a source map and synthesis, not a substitute for live registries or verified implementation.

## Canonical architecture anchors

- [Root architecture overview](../../ARCHITECTURE.md) — concise current architecture narrative.
- [Architecture reconciliation register](../ARCHITECTURE_RECONCILIATION.md) — explicitly tracks claims that conflict with historical architecture.
- [120-model fleet architecture conflict](../architecture/CANONICAL_120_MODEL_FLEET_54342144.md) — 65 MasterBots plus 55 separate Domain Models; registered 54,342,144 target conflicts with the user-specified canonical topology formula (54,342,144); training is blocked.
- [Repository owner guide](../REPOSITORY_OWNER_GUIDE.md) — repository boundaries and operational caveats.
- [Repository status/testing guide](../REPOSITORY_STATUS_AND_TESTING_GUIDE.md) — lifecycle and evidence definitions.
- [Buddy engineering index](../../BUDDY_ENGINEERING_INDEX.md) — canonical system map and code entry points.
- [Root README](../../README.md) — project overview and navigation.

## Repository and system ownership map

The current documented fleet contains 19 canonical repositories. Treat the live repository registry and each repository manifest as authority; this list is not a substitute for a live inventory.

| Concern | Canonical owner / anchor | Boundary |
|---|---|---|
| Canonical identities, division/model registry, Command Center, evidence index | Dreamcobots (REPO-01) | Central control-plane and identity records |
| Objective DAG, orchestration, model selection/council | buddy-core (REPO-02) | Routes work; does not own external auth or canonical identity |
| Taxonomy | taxonomy (REPO-03) | Controlled vocabularies; distinct from curriculum graph |
| Curriculum construction | curriculum-forge (REPO-04) | Lesson authoring; not upstream scraping or weight training |
| Upstream source synchronization | upstream sync (REPO-05) | Read-only ingestion and provenance |
| Data transformation | data-foundry (REPO-06) | Operates under data-governance policy |
| Rights, consent, privacy, manifests, split assignment | data governance (REPO-07) | Sole policy owner for training-data eligibility |
| Model architecture and training orchestration | model-foundry (REPO-08) | Does not own independent holdout custody or hardware attestation |
| Independent evaluation and holdout custody | division-evaluator (REPO-09) | Separate from training |
| Hardware inventory/attestation | hardware registry (REPO-10) | Capacity evidence, not training evidence |
| Repository risk scanning | repo-sentinel (REPO-11) | Monitoring, not PR approval |
| CI diagnosis and patch proposal | ci-autofixer (REPO-12) | Proposals and test work; no merge authority |
| Exact-SHA PR audit | pr-auditor (REPO-13) | Evidence review, not implementation owner |
| Isolated job execution | sandbox-executor (REPO-14) | Executes constrained tasks and emits receipts |
| API auth, webhook verification, ingress | portal-gateway (REPO-15) | External ingress boundary |
| Legacy/historical repositories | REPO-16–19 | Preserve and reconcile; not competing current owners |

Verify the exact registry and manifests before changing ownership. The owner table is sourced from the 2026-12-16 consolidated inventory addendum and must be checked against current repository manifests.

## Architecture principles

- One canonical owner per capability; shared schemas are acceptable, duplicate engines are not.
- Use explicit interfaces, schemas, manifests, dependency declarations, and versioned events.
- Separate control plane, orchestration, execution, data policy, training, evaluation, and evidence.
- Model identity and evidence are independent: never collapse the 65+55 fleet.
- Static architecture graphs and live dependency/health graphs have different semantics.
- Preserve tenant isolation, least privilege, bounded execution, and human authorization for consequential side effects.
- Build the smallest end-to-end vertical slice, test it, then expand.
- Use repository registries and manifests as truth rather than copied totals.

## Source map

| Topic | Primary sources | Code/config/test evidence to inspect |
|---|---|---|
| System overview and dependency graph | [ARCHITECTURE.md](../../ARCHITECTURE.md), [Repository Owner Guide](../REPOSITORY_OWNER_GUIDE.md) | Repository manifests, package manifests, service entrypoints, dependency lockfiles |
| Conflicting architecture statements | [Architecture Reconciliation](../ARCHITECTURE_RECONCILIATION.md), [SYSTEM_ARCHITECTURE.md](../../SYSTEM_ARCHITECTURE.md) | Current registries, schemas, deployment configs, runtime receipts |
| Repository ownership | [Buddy Engineering Index](../../BUDDY_ENGINEERING_INDEX.md) | `REPO_MANIFEST.json`, ownership maps, contract tests |
| 120-target system boundary | [Canonical 120-model contract](../architecture/CANONICAL_120_MODEL_FLEET_54342144.md) | `config/model-fleet-120-registry.json`, `config/domain-55-training-registry.json`, generated crosswalk |
| API and service topology | [Repository Owner Guide](../REPOSITORY_OWNER_GUIDE.md) | `server/`, `client/`, `shared/`, schema and route tests |
| Architecture decision records | [ADR directory](../adr/) | Individual ADRs and implementation references |
| Build/test lifecycle | [Repository Status and Testing Guide](../REPOSITORY_STATUS_AND_TESTING_GUIDE.md) | CI workflows, test suites, sandbox receipts |

## Capital and advisory architecture supplement

| Capability | Canonical source | Boundary |
|---|---|---|
| Capital/resource/advisory topology | [Integration map](../architecture/BUDDY_CAPITAL_HUMAN_RESOURCE_ADVISORY_INTEGRATION.md) | Additive service contracts; no automatic production readiness |
| Proposal drafting | `buddy/finance/proposal_generator.py` | Caller-supplied facts and evidence refs; no eligibility or award claims |
| Document generation | `buddy/advisory/document_builder.py` | Markdown/DOCX drafts only; no signature, filing or submission |
| Candidate learning export | `scripts/export_funding_advisory_lessons.py` | Candidate-only records; no approval or model training |

## Duplicate/conflict register

| Cluster | Sources that must remain discoverable | Current handling / resolution needed |
|---|---|---|
| Current vs historical architecture | `ARCHITECTURE.md`; `SYSTEM_ARCHITECTURE.md`; `docs/ARCHITECTURE_RECONCILIATION.md` | Root architecture is concise current overview; SYSTEM_ARCHITECTURE remains historical snapshot pending claim-level proof. |
| Model/bot population | Historical counts 875+, 857, 1,051+; current 120-target contract | Historical counts are not comparable to 120 training identities. Use live registries for current counts; profile count is not runtime count. |
| Divisions | Historical 45-division descriptions; current division registry and 65 MasterBot + 55 Domain Model contract | Reconcile exact semantics and crosswalk; do not equate divisions, bots, and models. |
| Orchestration vs execution | buddy-core, sandbox-executor, portal-gateway | Shared event contracts only; do not duplicate execution or authentication authority. |
| Static architecture graph vs live health graph | data-foundry architecture extraction; repo-sentinel live monitoring | Preserve separate graph meanings and source timestamps. |
| Taxonomy vs learning graph | taxonomy vs curriculum-forge | Share graph-rendering contracts, not domain models or ownership. |
| REPO-01 vs REPO-16–19 | Canonical repository and historical source repos | Historical repos are evidence sources; unique capability extraction requires provenance and review. |

### Capital/advisory duplicate and conflict entries

- Funding taxonomy versus opportunity registry: the capital catalog describes mechanisms; Watchtower/211 registries provide source leads and freshness. Neither establishes current eligibility or availability.
- API factory versus mounted route: a router factory and unit test do not establish an authenticated live endpoint; trusted principal injection and host integration tests are required.

## Open evidence gaps

- Reconcile architecture claims against current manifests, dependency graphs, and deployed topology.
- Validate all 19 repository identities from the live registry.
- Verify route/service ownership with tests rather than documentation alone.
- Keep static Pages, backend APIs, authenticated integrations, background workers, and production deployments as separate readiness states.
- Resolve the architecture reconciliation register only after source/test/runtime evidence and owner review.
- Inject the trusted per-user AuthenticatedPrincipal dependency before mounting the new funding/advisory router factories; then run route-level tenant-isolation tests.
- Rebuild generated Markdown category and documentation catalogs after the new source documents merge.

## Provenance and status

- Repository: `DreamCo-Technologies/Dreamcobots`
- Source branch: `main`
- Source commit used for this synthesis: `0fd272d6ee9d08bebc2bc3f05945186566f76a31` (2026-12-16T23:10:38Z).
- Markdown preservation catalog: `docs/MARKDOWN_DOCUMENTATION_CATALOG.md`, blob `03e0962d44df20537e0028ab4d9a5b5a65b6d76a`; it inventories 2,004 `.md` blobs at baseline commit `e12c264373db2556657d5a24e0b2288d1a963a18`.
- Current generated category index: `docs/MARKDOWN_CATEGORY_INDEX.md`, blob `ad4780953d857da8f867a3b5179fa70ec544320c`; it reports 2,010 tracked `.md/.mdx` files in 51 top-level categories. These counts have different extensions/snapshot scopes and are not silently reconciled.
- Current docs index: `docs/README.md`, blob `1f075ee798055a20aff2b7e9b7d28285fa8f2e21`.
- Engineering index: `BUDDY_ENGINEERING_INDEX.md`, blob `c97af6b00a4e76b15036945649201009a6eb1eeb`.
- Next-chat handoff: `BUDDY_NEXT_CHAT_HANDOFF.md`, blob `b25a2984d97421273c6a163d74b53a96b0fcef9e`.
- Organization policy: `docs/NOTES_ORGANIZATION.md`, blob `297360fad502e48c1a106586c1cb273b5673475e`.
- Preservation rules: `docs/MARKDOWN_PRESERVATION_AND_STATUS_RULES.md`, blob `4a9c031a092b55befd324179c2e0bc31b6f96191`.
- Architecture conflict register: `docs/ARCHITECTURE_RECONCILIATION.md`, blob `95ebe338a68f5d5868f4e6afb818c6db6b76d671`.
- Root README: `README.md`, blob `b49cd21e70ec8de5975030824130423c79edff4c`.

The seven volumes are curated navigation and synthesis layers over the source corpus, not destructive concatenations. Original files, paths, Git blobs, and historical wording remain intact. A source path being listed does not mean its full contents have been audited or its claims verified. Each claim retains its source path and must be checked against current code, tests, runtime receipts, and exact tested SHA before being promoted to implementation truth.


## Supplemental provenance — capital/advisory implementation

- Funding/resource/advisory foundation: PR #19623, merged by the repository account at merge commit `89140946d6d6bc3a34469dd665b2d84fbb07051b`.
- Proposal/document/training-candidate follow-up: PR #19632, branch `feat/buddy-proposal-documents-training-export-20261216-v2`, source snapshot `c5b7756729d632359f09d87371562dcf1cbd0728`.
- The follow-up snapshot adds proposal and DOCX generation, candidate Q&A export, source-map updates and duplicate/conflict entries. It is a review snapshot, not a verified release.
- At this snapshot, exact-head CI, Ruff/Black, pytest and CodeQL checks were queued; no passing result or production-readiness claim is implied.
- The original volume synthesis provenance above remains unchanged; this is an additive source supplement.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_advisory_document_builder.py](tests/test_advisory_document_builder.py)
- [tests/test_funding_proposal_generator.py](tests/test_funding_proposal_generator.py)
