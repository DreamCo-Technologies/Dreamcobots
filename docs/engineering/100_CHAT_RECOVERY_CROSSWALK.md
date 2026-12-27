# 100-Chat DreamCo/Buddy Recovery Crosswalk

**Purpose:** Preserve requirements recovered from prior DreamCo/Buddy conversations and route each requirement to the existing owning pull request. This is an integration index, not proof that a feature is implemented, tested, trained, deployed, or production-ready.

**Primary source of truth:** `DreamCo-Technologies/Dreamcobots`. Related repositories are listed separately. Keep work on isolated review branches. Do not merge, deploy, dispatch production work, rotate secrets, spend money, or mutate live customer data as part of recovery.

## Ownership rules

1. Extend the existing PR that owns a capability; do not create a second engine or duplicate registry.
2. A PR may consume shared contracts, but one PR owns each canonical implementation and file set.
3. Split unrelated fixes into the smallest reviewable PRs. In particular, keep the Gmail message-limit repair separate from broad CI/catalog recovery.
4. Preserve exact failure labels and historical evidence. A passing plan/configuration check is not a trained model or a production receipt.
5. Record the repository, exact head SHA, workflow run, failed job/step, test evidence, and status for every repair.
6. Use the lifecycle labels Catalogued -> Designed -> Implemented -> Repository-tested -> Sandbox-tested -> Integration-tested -> Live-verified -> Production-ready. Never skip a stage.
7. Keep the 120 targets independent: 65 MasterBots and 55 Domain Models. MasterBot architecture is 54,342,144 parameters; Domain Models remain a separate 45,038,208-parameter family. No shared trainable backbone or adapter may collapse the targets.
8. No automated action may send messages, spend funds, change credentials, deploy, merge, or dispatch production work without the required explicit approval and policy gates.

## Primary repository: DreamCo-Technologies/Dreamcobots

| Prior-chat requirement / workstream | Owning PR | Integration and acceptance boundary |
|---|---:|---|
| Tenant-isolated exact + semantic cache; local ONNX/Sentence-Transformers embeddings; FastAPI cache wrapper; per-user/per-division token and dollar savings; Redis + pgvector scaling | [#20784](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20784) | Keep SQLite as zero-cost local default; local model snapshots only; immutable model/prompt/policy revisions; verified tenant/principal/role/division identity; sensitive/live/secret/side-effecting requests bypass; non-public entries require authenticated encryption; pgvector requires explicit migration and forced actor-scoped RLS. Canonical Express chat/provider integration remains a separately tracked blocker; savings are estimates, not provider invoices. |
| Gmail productivity thread-size regression | [#20780](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20780) | Owns the `MAX_MESSAGES_PER_THREAD` NameError and newest-message-window regression. Preserve read-only intake, draft-only output, owner approval, and no send/delete behavior. Do not duplicate this engine fix in #20774. |
| Shared CI, reverse-engineering parsers, complaint-repair workflow, generated scan catalog outputs | [#20774](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20774) | Keep review-branch-only repair, exact allowlists, no execution of untrusted PR code, deterministic catalog generation, OpenAPI/HAR detection, and regression tests. Reconcile overlapping Gmail changes with #20780 before merge. |
| Dependabot manual-review and manifest coverage | [#20768](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20768) | Preserve strict branch-protection checks and approving-review requirements; major updates stay excluded; never auto-approve or bypass required review. Its failed checks must be classified between actual changed-file regressions and shared-main/API-rate-limit failures. |
| Daily scan inventory, scan source register, regression tracker, coverage matrix, false-readiness audit, 100-chat recovery traceability | [#20132](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20132) | Owns the central evidence and crosswalk records. Reuse canonical scan engines/configuration; do not create duplicate scanner registries. Preserve redacted findings and exact-SHA provenance. |
| Buddy recovery control plane and Command Center metrics | [#20128](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20128) | Owns the operator-facing recovery state and metrics; statuses must be backed by the evidence ledger and never show vanity-green readiness. |
| Approved MasterBot architecture, 120 independent model targets, offline Foundry, Bootcamp, dataset rights, checkpoint/evaluation receipts | [#20134](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20134) | 65 MasterBots use 54,342,144 parameters, vocab 32,000, hidden 512, 12 layers, 8 heads, FFN 1,376. 55 Domain Models retain their separate 45,038,208 target pending their own architecture approval. Recipes are specifications only; training requires signed tickets, rights-cleared datasets, private holdouts, nonzero loss/gradients, pre/post weight hashes, and evaluation receipts. |
| Local-first nationwide opportunity catalog and Google discovery hardening | [#20114](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20114) | Owns opportunity discovery/catalog work. Preserve provenance, safe discovery, offline/local-first behavior where data is already available, and human approval for outreach or financial commitments. |
| Cross-device Buddy OS readiness gates | [#20115](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20115) | Owns phone/desktop/device capability readiness contracts. Separate offline, local-network, and cloud-only capabilities; require permissions and explicit confirmation for device actions. |
| Failure-signature clustering and learning from recurring CI failures | [#20116](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20116) | Owns deduplicated failure signatures and task-to-repair learning. Learn from verified outcomes; do not infer a successful repair from a rerun or a green unrelated job. |
| Stale branch inventory and safe branch recovery | [#20126](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20126) | Owns branch provenance, overlap detection, stale branch isolation, and recovery evidence. Do not merge broad staging branches simply to reduce PR count. |
| Xbox game companion and authorized Actions console | [#20137](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20137) | Keep game companion functionality separate from general Buddy runtime; Actions access remains explicitly authorized and bounded. |
| Reverse-engineering parser contracts and CI dependency coverage | [#20138](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20138) | Owns parser/API contracts not already consolidated into #20774. Resolve overlap before merging either branch. |
| Markdown knowledge-base fail-closed metadata | [#20139](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20139) | New evidence must carry complete metadata; missing provenance fails closed rather than creating implied readiness. |
| Governed UI/model-policy test contracts | [#20140](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20140) | Keep tests aligned with implementation without weakening policy, auth, approval, or fail-closed behavior. |
| Bounded, redacted benchmark failure diagnostics | [#20141](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20141) | Preserve diagnostic context while redacting secrets and bounding output. No fabricated benchmark success. |
| Idempotent Buddy platform profile and alert migrations | [#20142](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20142) | Migration code and tests only until explicitly approved; prove idempotency, rollback/recovery behavior, and owner isolation. |
| Markdown audit refresh preserving review history | [#20143](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20143) | Preserve prior evidence and mark stale evidence when blobs change; never silently erase review history. |
| Secret-scanner-safe synthetic fixtures | [#20144](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20144) | Remove scanner-like test literals without excluding real secret patterns or weakening Gitleaks/CodeQL. Manual review remains required for genuine findings. |
| Buddy-owned default IDE co-pilot branding | [#20145](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20145) | Owns the Buddy brand presentation cleanup; do not imply third-party ownership or functional capabilities not implemented. |
| Engineering scan catalog newline fixture | [#20146](https://github.com/DreamCo-Technologies/Dreamcobots/pull/20146) | Owns the isolated malformed-newline fixture regression. Keep it small and avoid bundling unrelated catalog implementation. |

## Related repositories

| Repository | PR | Ownership |
|---|---:|---|
| `ireanjordan24/Dreamcobots-frontier-trust` | [#15](https://github.com/ireanjordan24/Dreamcobots-frontier-trust/pull/15) | Frontier Trust learning-proof imports and dynamic fleet counts. Require signed, exact-SHA evidence and real fleet counts. |
| `ireanjordan24/Dreamcobots-frontier-trust` | [#14](https://github.com/ireanjordan24/Dreamcobots-frontier-trust/pull/14) | Frontier Trust benchmark/failure-watch guards. Preserve security and benchmark permission boundaries. |
| `DreamCo-Technologies/dreamco-swift-platform` | [#25](https://github.com/DreamCo-Technologies/dreamco-swift-platform/pull/25) | Swift SIL inspection artifact output path. Keep Swift platform tooling isolated from Buddy Python/TypeScript work. |

## Previously identified work that must not be revived as duplicate PRs

- #20008 (100-strategy reasoning engine), #20021 (reasoning/architecture curriculum), #19179 (durable chat turns), and #19038 (freeCodeCamp ingestion) are currently closed. Do not treat their historical branches as active merge candidates or recreate duplicate PRs without checking what landed on the current base.
- Reconcile the strategy catalog, controlled tactic evaluation, and reasoning/architecture curriculum with the active reasoning/Foundry owner before implementation. Preserve the 100 strategy records and lifecycle statuses CATALOGUED -> IMPLEMENTED -> BENCHMARKED -> VERIFIED -> RECOMMENDED; evidence must identify repository and commit SHA.
- The prior 45,038,208-parameter MasterBot target is superseded by the 54,342,144 MasterBot decision. Keep 45,038,208 only for the distinct Domain Model family.
- The 24/7 Foundry is not continuously learning unless heartbeat, learning receipt, weight mutation, and evaluation receipt all exist. GitHub Actions may schedule/validate; it is not evidence of paid training compute.

## Batch discipline

Each recovery request targets up to 20 distinct root-cause groups and 10 priority PRs. For every PR: inventory changed files; identify overlapping owners and dependencies; inspect exact-head runs and failed job logs; make the smallest safe repair on its isolated branch; add regression coverage; retest against the exact current head and base; update the register; merge only after required checks, reviews, and safety gates pass. If evidence is unavailable, label it pending rather than successful.

**Current observation (2026-12-27):** PR #20784, #20780, and #20774 have fresh workflow runs queued/pending at their inspected heads. PR #20768 has an earlier run with failures including CodeQL configuration/rate-limit reporting, repository test/formatter findings, and a Dependabot audit API-rate-limit failure. These observations are not a complete current-head merge assessment. No PR is declared merge-ready by this crosswalk.
