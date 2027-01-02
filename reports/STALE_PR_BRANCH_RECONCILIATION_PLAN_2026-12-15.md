# DreamCo stale PR and branch reconciliation plan — first 100 branches

**Snapshot date:** 2026-12-15  
**Repository:** DreamCo-Technologies/Dreamcobots  
**Default branch SHA at snapshot:** `ef7c00255abc531d626d8ebe3fb0cb7e37b63f6e`  
**Scope:** first 100 branches from the repository's alphabetically ordered GitHub branches endpoint and all 64 open PRs returned by the open-PR search (64 at snapshot). This is an inventory and review plan, not authorization to merge or delete.

## Executive findings

- Open PR search returned **64 open PRs**.
- Branch snapshot covers **100 branches** only; the repository has more branches and the rest have not been classified in this report.
- **2 repeated-head SHA groups** appear in the first 100 branches. Repeated head commits are duplicate-review candidates, not proof that branches are redundant.
- No branch is classified as safe to delete by this report. Before any deletion, recheck current protection, open PRs, merged PR relationship, exact branch SHA, and compare against current main; retain every branch with unique commits or uncertain ownership.
- No PR should be merged solely because an older workflow run passed. Checks must match the current exact head SHA.

## Priority PRs

### #19443 — generated artifacts
- Head: `41a3e7be24cf4bf666ce04d2781435523fc39bcc`; base at PR creation: `344fdf110a5af0a9bb39ea3b66559f91f0b7535d`.
- Exact-head workflow snapshot: Code Trust Gate **failure**, Buddy Pages Link Check **failure**, Repository Test Matrix **failure**. Several generated-data and quality checks passed, but this does not clear the failures.
- Mergeability reported false.
- **Disposition:** repair each failing job at the current PR head; verify generated outputs are deterministic and least-privilege workflow classification matches actual token permissions; rerun all required checks on the final exact head. Do not merge until mergeability and all required checks are green.

### #19477 — Bootcamp directive and clean-room curriculum
- Head: `83590eabe54de2c1c6144fe4a688943038000665`; base at PR creation: `cf2928fc0363b9bbfe268cd129bc4faf9d8c5957`.
- 80 commits, 42 files; mergeability reported false. The queried head had no associated pull-request workflow runs.
- Depends on separately developed KMS/consent, five-prerequisite training gate, clean-room rights, 120-model registry and Foundry components. It includes curriculum generation, source-rights checks, 120-division validation, image-training vertical slice, docs catalog and Command Center integration.
- **Disposition:** do not merge as one 80-commit stack. Rebase/reconstruct on current main, compare each unique file against already-landed controls, split clean-room policy, curriculum generator, image training, docs catalog and UI integration into reviewable slices. Reuse existing canonical gates; do not duplicate them. Run exact-head tests and human review for ownership/legal claims.

### #19437 — 120 independent model targets
- Open PR titled “feat(foundry): enforce 120 independent 45M training targets”; mergeability reported false, 15 commits, 14 files.
- The canonical architecture is 65 MasterBots plus 55 separate domain models, each full-weight target at exactly 45,038,208 parameters. The approved 45/10/20 crosswalk is relationship metadata only.
- **Disposition:** inspect the exact changed files against both canonical registries and the training policy. Preserve unique 120-target recipe work, but do not accept adapter-only/shared-backbone implementations as satisfying model independence. Require exact-head checks and the five-prerequisite gate before any run.

## Reconciliation rules

1. **Inventory before action:** capture current main SHA, PR base/head SHA, branch protection, branch head, all open PRs per head branch, merge status, reviews, check suites, workflow runs and changed files.
2. **Group duplicates:** same head SHA, same patch, same changed-file set, or identical generated outputs are candidates for consolidation only after patch-level comparison.
3. **Preserve unique work:** branches with commits not reachable from main must be reviewed for unique commits, even if old, conflicted or associated with an obsolete PR.
4. **Rebuild stale work:** create a new branch from current main, cherry-pick only reviewed unique commits, resolve conflicts with tests, and reuse the existing PR where practical. Do not stack a stale branch onto another stale branch.
5. **Close only after proof:** close an obsolete PR only after its unique work is merged/recovered, no unique commits remain, the replacement PR is linked, and the owner approves closure.
6. **Delete only after proof:** branch deletion requires unprotected status, no open PR, evidence that its PR merged into main, zero commits ahead of current main, unchanged branch head on final recheck, and explicit per-branch approval. Orphan branches are manual review, never auto-delete.
7. **No bulk merge, close, or delete:** every candidate receives an individual evidence record and disposition.

## First-100 branch inventory

The following is the first 100 alphabetically returned branches, with abbreviated head SHA and protection status. This is not the full branch inventory.

| Branch | Head SHA | Protection |
|---|---|---|
| `actions-control-plane-batch-01` | `3580f52b38d4` | unprotected |
| `actions-control-plane-batch-02` | `a4bf183be9c3` | unprotected |
| `actions-control-plane-batch-03` | `a4bf183be9c3` | unprotected |
| `actions-control-plane-batch-04` | `a4bf183be9c3` | unprotected |
| `actions-control-plane-batch-05` | `a4bf183be9c3` | unprotected |
| `actions-control-plane-batch-06` | `a4bf183be9c3` | unprotected |
| `actions-control-plane-batch-07` | `a4bf183be9c3` | unprotected |
| `actions-control-plane-batch-08` | `a4bf183be9c3` | unprotected |
| `add-everything-chat` | `086a413bbd92` | unprotected |
| `add-index-html` | `708fee2fec6e` | unprotected |
| `agent/buddy-live-civic-realestate-education` | `34fa972533c9` | unprotected |
| `agent/buddy-live-civic-realestate-education-v2` | `34fa972533c9` | unprotected |
| `agent/buddy-live-civic-realestate-education-v3` | `34fa972533c9` | unprotected |
| `agent/dream-ai-company-library-intelligence` | `2f3d845df8c9` | unprotected |
| `agent/fix-actions-control-center` | `a3d4677fa650` | unprotected |
| `agent/github-pages-full-page-coverage` | `c9f1267ed18d` | unprotected |
| `agent/live-division-prospectus` | `2984fb8cf5ba` | unprotected |
| `agent/repository-scan-update-comments` | `19f80cbc2e86` | unprotected |
| `agent/universal-human-business-government-expansion` | `e81e8eba955e` | unprotected |
| `ai-rnd-pipeline` | `5421ad51e05b` | unprotected |
| `app-builder-instructions` | `5ad2ff2e19b7` | unprotected |
| `architecture/120-model-fleet-45038208-current-main` | `51a2d726e88e` | unprotected |
| `audit/buddy-teacher-coverage-20261023` | `ec21b7097c4d` | unprotected |
| `audit/daily-learning-ledgers-20261122-v2` | `3e0030b88d59` | unprotected |
| `audit/daily-learning-ledgers-20261122` | `0eec71ed5886` | unprotected |
| `audit/freecodecamp-division-video-coverage-20261126` | `e1c74372a68d` | unprotected |
| `audit/implementation-reconciliation-20261129` | `c981e80b804c` | unprotected |
| `automation/bootcamp-source-catalog-refresh` | `f49a75b7a001` | unprotected |
| `automation/bot-manifest-refresh` | `7bba1f1e985e` | unprotected |
| `automation/buddy-auto-ingest-47608562937` | `625eb5192dd2` | unprotected |
| `automation/buddy-auto-ingest-47642088741` | `5641c8f8cd94` | unprotected |
| `automation/buddy-auto-ingest-47714249840` | `086f6cd31fe0` | unprotected |
| `automation/buddy-auto-ingest-47735053881` | `145b62350742` | unprotected |
| `automation/buddy-auto-ingest-47740606868` | `332735df6037` | unprotected |
| `automation/buddy-auto-ingest-47819190152` | `8b34d7819f7a` | unprotected |
| `automation/buddy-auto-ingest-47992845194` | `f7ac98a28954` | unprotected |
| `automation/buddy-auto-ingest-48021387913` | `3dbf4ed5800a` | unprotected |
| `automation/buddy-auto-ingest-48073860003` | `4b4522fa3073` | unprotected |
| `automation/buddy-auto-ingest-48221860247` | `1af9bb50eece` | unprotected |
| `automation/buddy-auto-ingest-48226823885` | `a670bb61a8b9` | unprotected |
| `automation/buddy-auto-ingest-48226903281` | `43e32e995d5e` | unprotected |
| `automation/buddy-auto-ingest-48280699175` | `615fc4465735` | unprotected |
| `automation/buddy-auto-ingest-48286716260` | `70f9e9d05462` | unprotected |
| `automation/buddy-auto-ingest-48339665212` | `0fae46b5ca97` | unprotected |
| `automation/buddy-auto-ingest-48426188581` | `3a88a5a68e79` | unprotected |
| `automation/buddy-auto-ingest-48435533048` | `62a6e016e248` | unprotected |
| `automation/buddy-auto-ingest-48446217406` | `40db6552cc83` | unprotected |
| `automation/buddy-auto-ingest-48479997061` | `a867a4326f41` | unprotected |
| `automation/buddy-auto-ingest-48485427823` | `58f3852055d2` | unprotected |
| `automation/buddy-auto-ingest-48485567871` | `2894d51fca2e` | unprotected |
| `automation/buddy-auto-ingest-48592536770` | `a41fd9758446` | unprotected |
| `automation/buddy-auto-ingest-48604386988` | `06543f85417c` | unprotected |
| `automation/buddy-auto-ingest-48652822447` | `aaebabf3c8d2` | unprotected |
| `automation/buddy-auto-ingest-48657384475` | `7f8540479808` | unprotected |
| `automation/buddy-auto-ingest-48657475112` | `0ee99818a18c` | unprotected |
| `automation/buddy-auto-ingest-48767503444` | `b2b62cdeaa65` | unprotected |
| `automation/buddy-auto-ingest-48769356435` | `dee504e44c92` | unprotected |
| `automation/buddy-auto-ingest-48773382203` | `461b6f8b9e46` | unprotected |
| `automation/buddy-auto-ingest-48773461182` | `e603d5bf985d` | unprotected |
| `automation/buddy-auto-ingest-48773512103` | `08c46414a2f4` | unprotected |
| `automation/buddy-auto-ingest-48851809416` | `c94fff897b9c` | unprotected |
| `automation/buddy-auto-ingest-48868263174` | `bcf316212977` | unprotected |
| `automation/buddy-auto-ingest-48868376043` | `2e37b81f7ece` | unprotected |
| `automation/buddy-auto-ingest-48895693857` | `c8fe0e021e8a` | unprotected |
| `automation/buddy-auto-ingest-48896374674` | `856ee605951c` | unprotected |
| `automation/buddy-auto-ingest-48899996124` | `a0e749f2995b` | unprotected |
| `automation/buddy-auto-ingest-48901852940` | `0d56c39679b9` | unprotected |
| `automation/buddy-auto-ingest-48933714225` | `9f48a2f519b7` | unprotected |
| `automation/buddy-auto-ingest-48933790983` | `5b073ae20d72` | unprotected |
| `automation/buddy-auto-ingest-48983159536` | `d2543328c990` | unprotected |
| `automation/buddy-auto-ingest-48995741791` | `0bef0b0294c8` | unprotected |
| `automation/buddy-auto-ingest-49004158359` | `cbfd61bbeb64` | unprotected |
| `automation/buddy-auto-ingest-49041786253` | `eb42e5e8fbfb` | unprotected |
| `automation/buddy-auto-ingest-49041817350` | `5d6af2adb5bd` | unprotected |
| `automation/buddy-auto-ingest-49085916310` | `1544cf21ebb9` | unprotected |
| `automation/buddy-auto-ingest-49114827070` | `722d9be4a844` | unprotected |
| `automation/buddy-auto-ingest-49136640004` | `3bfdd137bf4a` | unprotected |
| `automation/buddy-auto-ingest-49144548639` | `baaeb896bda6` | unprotected |
| `automation/buddy-auto-ingest-49202401079` | `df066a90889e` | unprotected |
| `automation/buddy-auto-ingest-49356613237` | `d4c85d0fae31` | unprotected |
| `automation/buddy-auto-ingest-49367518663` | `2ca007f937d5` | unprotected |
| `automation/buddy-auto-ingest-49385507617` | `b01f1193e0e3` | unprotected |
| `automation/buddy-auto-ingest-49433380497` | `3dc474e8ca79` | unprotected |
| `automation/buddy-auto-ingest-49456873751` | `3ff268f5c3fa` | unprotected |
| `automation/buddy-bootcamp-curriculum` | `ffc29ffabbe4` | unprotected |
| `automation/buddy-fleet-generated` | `1a7bd6e1b6ef` | unprotected |
| `automation/buddy-onet-task-index-refresh` | `46c4a1f3dc50` | unprotected |
| `automation/buddy-technology-radar` | `ad00dd19595f` | unprotected |
| `automation/division-owner-review-queue` | `2e2941e720e2` | unprotected |
| `automation/division-superbot-manifests` | `b01b96371dd2` | unprotected |
| `automation/division-superbot-manifests-20261214` | `a5491f3fb459` | unprotected |
| `automation/fleet-catalog-refresh` | `bbd1ba39c1a0` | unprotected |
| `automation/freecodecamp-catalog` | `4fea5bad3587` | unprotected |
| `automation/freecodecamp-catalog-refresh` | `f3b652300c14` | unprotected |
| `automation/generated-artifact-refresh-20261213` | `b1654f28db71` | unprotected |
| `automation/markdown-gap-audit` | `ad0af56cb56e` | unprotected |
| `automation/refresh-generated-data-49363165572` | `41a3e7be24cf` | unprotected |
| `automation-setup` | `5dd3d33bb466` | unprotected |
| `autonomous-ci-upgrade` | `5941dd766077` | unprotected |
| `bootcamp/hf-ollama-training-curriculum` | `1107bd8567f0` | unprotected |

### Repeated head SHA groups in this sample

- `a4bf183be9c34b3c3007846cba6de9d58285c768`: `actions-control-plane-batch-02`, `actions-control-plane-batch-03`, `actions-control-plane-batch-04`, `actions-control-plane-batch-05`, `actions-control-plane-batch-06`, `actions-control-plane-batch-07`, `actions-control-plane-batch-08`
- `34fa972533c984bd013806985a11c3c42d51a9a1`: `agent/buddy-live-civic-realestate-education`, `agent/buddy-live-civic-realestate-education-v2`, `agent/buddy-live-civic-realestate-education-v3`

## Open PR inventory at snapshot

| PR | Title | Created | Updated | State |
|---|---|---|---|---|
| [#19477](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19477) | feat(bootcamp): add proprietary G0-G6 curriculum and evidence-backed Command Center | 2026-12-15 | 2026-12-15 | ready |
| [#19443](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19443) | chore(generated): refresh fleet, calculator, quality, and Buddy Success artifacts | 2026-12-14 | 2026-12-14 | ready |
| [#18920](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18920) | actions: bump github/codeql-action from 4.39.3 to 4.39.5 in the github-actions group across 1 directory | 2026-11-30 | 2026-12-14 | ready |
| [#19439](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19439) | fix(real-estate): accept opaque vault proof UUIDs | 2026-12-14 | 2026-12-14 | ready |
| [#19438](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19438) | feat(radar): add sanitized public telemetry preview and safe viewer | 2026-12-14 | 2026-12-14 | ready |
| [#19437](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19437) | feat(foundry): enforce 120 independent 45M training targets | 2026-12-14 | 2026-12-14 | ready |
| [#19418](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19418) | fix(dispatch): require pinned production-verified specialist targets | 2026-12-14 | 2026-12-14 | ready |
| [#18951](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18951) | feat(divisions): add shared runtime and non-overwriting 65-division bootstrapper | 2026-12-01 | 2026-12-14 | draft |
| [#18948](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18948) | feat(divisions): establish Golden Division Blueprint audit gate | 2026-12-01 | 2026-12-14 | draft |
| [#19100](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19100) | fix(training): block jobs without a separate holdout | 2026-12-03 | 2026-12-14 | draft |
| [#18887](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18887) | Add GPU scheduling, QLoRA and distillation control plane | 2026-11-29 | 2026-12-14 | draft |
| [#19005](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19005) | Enforce full-weight 45M training jobs for all 65 divisions | 2026-12-02 | 2026-12-14 | draft |
| [#19243](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19243) | Enforce 120 independent model targets and repair production closure gates | 2026-12-08 | 2026-12-14 | draft |
| [#19282](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19282) | feat: expand Buddy 211 and government services, funding and contract automation | 2026-12-09 | 2026-12-11 | draft |
| [#19102](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19102) | fix(foundry): repair training planner import on GitHub Actions | 2026-12-04 | 2026-12-11 | draft |
| [#19096](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19096) | security: add redacted fingerprinted Gitleaks triage | 2026-12-03 | 2026-12-11 | draft |
| [#19092](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19092) | docs: correct Buddy chat runtime audit after security merge | 2026-12-03 | 2026-12-11 | draft |
| [#18978](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18978) | Secure Media Studio consent API, browser console and CAP-11 gate | 2026-12-02 | 2026-12-11 | draft |
| [#18996](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18996) | Add repository-wide implementation quality gate on current main | 2026-12-02 | 2026-12-11 | draft |
| [#18997](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18997) | Add isolated network-disabled capability execution on current main | 2026-12-02 | 2026-12-11 | draft |
| [#18995](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18995) | Connect 65-lane benchmark readiness to mastery orchestrator on current main | 2026-12-02 | 2026-12-11 | draft |
| [#19099](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19099) | feat(bootcamp): add 20 platform profiles and robotics curriculum gates | 2026-12-03 | 2026-12-11 | draft |
| [#19098](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19098) | security(buddy): enforce PostgreSQL row-level isolation for conversations | 2026-12-03 | 2026-12-11 | draft |
| [#18943](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18943) | feat(ci): add PR Sentinel and controlled branch healer | 2026-12-01 | 2026-12-11 | draft |
| [#19097](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19097) | Buddy: add durable idempotent conversation turns | 2026-12-03 | 2026-12-11 | draft |
| [#18992](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18992) | Add hardened offline executor for generated capability candidates | 2026-12-02 | 2026-12-03 | draft |
| [#18975](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18975) | feat(media): build consent-gated local Voice Studio Phase 2 | 2026-12-02 | 2026-12-03 | draft |
| [#18981](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18981) | Expand Buddy world knowledge, permissioned research, named avatars & speech | 2026-12-02 | 2026-12-02 | ready |
| [#18993](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18993) | Integrate Markdown capability compiler with current builder and audit | 2026-12-02 | 2026-12-02 | draft |
| [#18917](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18917) | Add Buddy global programming language and execution intelligence bootcamp | 2026-11-29 | 2026-12-02 | ready |
| [#18938](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18938) | Add fail-closed universal model family router | 2026-12-01 | 2026-12-02 | ready |
| [#18937](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18937) | DreamCo Frontier v2: curriculum contracts and specialist registry | 2026-12-01 | 2026-12-02 | ready |
| [#18908](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18908) | Keep proposed curriculum files out of Buddy resource inventory | 2026-11-29 | 2026-12-01 | ready |
| [#18916](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18916) | Register the separate C competition repository | 2026-11-29 | 2026-11-29 | ready |
| [#18211](https://github.com/DreamCo-Technologies/Dreamcobots/pull/18211) | docs(audit): record 2026-11-24 DreamCo reconciliation | 2026-11-24 | 2026-11-29 | ready |
| [#12082](https://github.com/DreamCo-Technologies/Dreamcobots/pull/12082) | Add personal Buddy setup and learning evidence; fix full-fleet certification | 2026-09-27 | 2026-11-28 | ready |
| [#13901](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13901) | Add human-reviewed capability evaluation and approval console | 2026-10-09 | 2026-11-28 | draft |
| [#469](https://github.com/DreamCo-Technologies/Dreamcobots/pull/469) | Add DreamCo intelligence, continuous expansion, and 100-update research gate | 2026-08-09 | 2026-11-28 | ready |
| [#682](https://github.com/DreamCo-Technologies/Dreamcobots/pull/682) | Add evidence-based model benchmark scorecard | 2026-08-14 | 2026-11-28 | ready |
| [#830](https://github.com/DreamCo-Technologies/Dreamcobots/pull/830) | Buddy frontier growth + universal navigation platform | 2026-08-14 | 2026-11-28 | ready |
| [#1961](https://github.com/DreamCo-Technologies/Dreamcobots/pull/1961) | feat: standardize Buddy repository scan update reporting | 2026-08-16 | 2026-11-28 | ready |
| [#14397](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14397) | pages: link eight orphaned product pages in nav and sitemap | 2026-10-12 | 2026-11-28 | ready |
| [#476](https://github.com/DreamCo-Technologies/Dreamcobots/pull/476) | Publish every user-facing page on GitHub Pages and attach backend | 2026-08-11 | 2026-11-28 | ready |
| [#3684](https://github.com/DreamCo-Technologies/Dreamcobots/pull/3684) | feat: safely add 20 MasterBots to homepage architecture | 2026-08-23 | 2026-11-28 | ready |
| [#467](https://github.com/DreamCo-Technologies/Dreamcobots/pull/467) | Expand Buddy universal benchmarks, revenue, workforce, government and sandbox systems | 2026-08-09 | 2026-11-28 | ready |
| [#5123](https://github.com/DreamCo-Technologies/Dreamcobots/pull/5123) | feat: publish DreamCo AI research portal and control-plane updates | 2026-08-28 | 2026-11-28 | ready |
| [#8847](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8847) | Build the DreamCo inventions hub, specialist intakes and live Actions | 2026-09-20 | 2026-11-28 | ready |
| [#8702](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8702) | Build readiness + self-build/self-fix for every repository part | 2026-09-19 | 2026-11-28 | ready |
| [#8701](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8701) | Recovery systems: eight lanes, one incident bus | 2026-09-19 | 2026-11-28 | ready |
| [#474](https://github.com/DreamCo-Technologies/Dreamcobots/pull/474) | Repair Actions control center behavior and status truth | 2026-08-10 | 2026-11-28 | draft |
| [#7973](https://github.com/DreamCo-Technologies/Dreamcobots/pull/7973) | feat: Grok twin router + Build Updates Now pipeline | 2026-09-18 | 2026-11-28 | ready |
| [#8925](https://github.com/DreamCo-Technologies/Dreamcobots/pull/8925) | Pages mirrors: Goals, desks, sources, learn, devices, OS | 2026-09-20 | 2026-11-28 | ready |
| [#730](https://github.com/DreamCo-Technologies/Dreamcobots/pull/730) | DreamPayments + Buddy: merchant-first processing, O*NET bootcamp and evidence-driven agents | 2026-08-14 | 2026-11-28 | draft |
| [#13176](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13176) | Gate model routes on caller identity; make Buddy model selection allowlist-only (plan-model-access Path D) | 2026-10-03 | 2026-11-28 | draft |
| [#13195](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13195) | security(api): require auth on /api with small public allowlist (DRAFT for owner review) | 2026-10-03 | 2026-11-28 | draft |
| [#14014](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14014) | Consolidate Buddy runtime, training workbench and fail-closed evidence controls | 2026-10-11 | 2026-11-28 | draft |
| [#13889](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13889) | Connect existing bots to the proposal registry and add bounded fleet verification | 2026-10-08 | 2026-11-28 | draft |
| [#17173](https://github.com/DreamCo-Technologies/Dreamcobots/pull/17173) | docs: add independent DreamCo conversation checklists and master registry | 2026-11-09 | 2026-11-28 | draft |
| [#14668](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14668) | fix(ci): Evidence gate runs the existing Buddy OS unittest | 2026-10-13 | 2026-11-28 | draft |
| [#14849](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14849) | fix(ci): regenerate pages feature audit for 223 pages (was 205) | 2026-10-16 | 2026-11-28 | draft |
| [#16913](https://github.com/DreamCo-Technologies/Dreamcobots/pull/16913) | Add five-minute read-only repository health audit | 2026-11-07 | 2026-11-28 | ready |
| [#13278](https://github.com/DreamCo-Technologies/Dreamcobots/pull/13278) | Bundle safe unmerged work: bot slugs, control plane, F0, deps | 2026-10-03 | 2026-11-28 | ready |
| [#14603](https://github.com/DreamCo-Technologies/Dreamcobots/pull/14603) | evidence(hf): SST-2 Day-1 dual runs (acc 0.91055, claimable false) | 2026-10-13 | 2026-11-28 | ready |
| [#928](https://github.com/DreamCo-Technologies/Dreamcobots/pull/928) | feat: add DreamCo Money OS revenue integration | 2026-08-15 | 2026-11-28 | ready |

## Next review order

1. #19443: fix its three exact-head failures and resolve mergeability.
2. #19477 and #19437: recover unique changes and split into small, dependency-aware PRs.
3. Dependency/security updates and narrowly scoped bug fixes.
4. Feature PRs with clear ownership, tests and current-main base.
5. Older broad umbrella PRs: diff each against current main, recover unique commits, then close only with owner approval.
6. Automation-generated branches: consolidate identical-head groups after verifying their PR associations and unique patches.

## Truth and safety boundary

This report does not claim that the remaining branches have been inspected, that any PR is stale merely due to age, or that any branch is safe to delete. It does not merge, close, delete, deploy, change permissions, or start training. Re-run the inventory immediately before any action because the repository changes continuously.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/cleanup_stale_branches.py](tools/cleanup_stale_branches.py)
- [tools/build_dreamco_institute_resource_plan.py](tools/build_dreamco_institute_resource_plan.py)
- [tools/dreamco_global_reconciliation.py](tools/dreamco_global_reconciliation.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_cleanup_stale_branches.py](tests/test_cleanup_stale_branches.py)
- [tests/test_dreamco_global_reconciliation.py](tests/test_dreamco_global_reconciliation.py)
