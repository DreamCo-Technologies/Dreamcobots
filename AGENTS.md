# DreamCo Agent Instructions

These instructions apply to coding agents working anywhere in this repository unless a nearer `AGENTS.md` overrides them.

## Mandatory production-readiness contract

Before any implementation or readiness claim, read `docs/PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md`. It defines the scope-specific readiness states, the HQ UI and 65-division/four-bot curriculum milestone, the shared G0–G6 ladder, CI expectations, and explicit non-claims for datasets, model weights and continuous training.

- Treat the canonical registry and approved taxonomy crosswalk as the authority. The current 55-domain-route versus 65-MasterBot-lane distinction must be reconciled by its owner; do not silently relabel or fabricate 65 division records.
- For the requested curriculum milestone, validate 65 approved division records, four canonical bot assignments per division, and goals/course Markdown for every division and bot (260 assignments total).
- Follow APR-020: 120 independent full-weight models (65 MasterBots plus 55 domain-specialist models), exactly 54,342,144 measured trainable parameters each. Domain-to-MasterBot mappings never merge model identities, weights, tokenizers, datasets, optimizer state, checkpoints, run IDs, or evaluation lineage. Never substitute a shared backbone or adapter-only model; see `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`.
- Map existing goals into G0–G6 without discarding domain outcomes: G0 orientation/prerequisites; G1 foundations; G2 guided practice; G3 independent execution; G4 integrated projects; G5 specialization/optimization; G6 mastery/teach-back/independent assessment.
- Never describe docs, curriculum, generated catalogs, mocks, plans, or green static CI as proof of real datasets, trained weights, continuous training, model mastery, live integrations, or deployed services.
- Use precise lifecycle labels: Planned, Documented, Implemented, Repository-tested, Sandbox-tested, Integration-tested, Live-verified, Production-ready. State the exact scope and evidence.


## Documentation discovery

- Start broad documentation discovery at `docs/knowledge/README.md` and `docs/MARKDOWN_CATEGORY_INDEX.md`.
- Use `docs/KNOWLEDGE_CATALOG.json` and the generated `config/generated/markdown_documentation_search.json` for path/title/category lookup; open the original Markdown before acting.
- Keep documentation, plans, generated reports, implementation evidence, and production readiness as separate states. A search result is not proof that a capability exists or works.

## Team rules for coding agents

These come from the [production-readiness plan](docs/PRODUCTION_READINESS_PLAN.md) and the [Agent Warehouse specification](docs/AGENT_WAREHOUSE_SPEC.md). The latest checked status is in the [kickoff results](docs/PRODUCTION_READINESS_KICKOFF.md).

1. One issue, one owner, one branch, one pull request. Two agents never share a branch or own the same issue.
2. Do not open overlapping batch merges. Run one batch at a time with a stated merge order, or none.
3. The reviewer is not the author.
4. Work in the existing tracking issue. Do not open a duplicate.
5. Regenerate generated files with their generator. Never edit them by hand.
6. Quote the exact commit SHA and workflow run ID for every claim. Pending, cancelled, skipped, or older runs are not passes. Merge only with Code Trust Gate and Full System Certification passing on the exact head, unless the owner explicitly directs otherwise.
7. Never merge a draft. Its owner finishes it or hands it off in a comment that names the new owner.
8. Merging, deploying, spending, signing, contacting people, and transacting need the owner's approval.
9. Raise a status label only with a receipt, and keep the failure history.

## Finish plan and care playbook

- Read `CLAUDE.md` first. It maps the repository and lists failures that are already explained.
- Read `docs/PROJECT_FINISH_PLAN.md` for the order of work and which helper owns each job. Keep it current when a job changes state.
- Follow `docs/BUDDY_REPOSITORY_CARE_PLAYBOOK.md` when fixing failures, merging old work, or publishing.

## Evidence-first debugging

1. When a GitHub Actions check is failing, inspect the Actions run/job logs and available artifacts before changing code.
2. Prefer the `Buddy Actions Test Lab` as the owner-facing manual verification entry point.
3. Reproduce the smallest relevant failure before broad edits.
4. Search for the canonical owner and related tests/config/generators before implementing a fix.
5. Fix root causes. Never make CI green by deleting tests, weakening assertions, suppressing meaningful errors, reducing safety thresholds, or silently skipping required work.
6. Add or strengthen a regression test when a genuine defect is repaired.
7. Run focused verification first, then the relevant Buddy suite, then broader repository verification when the change has wide impact.

## Canonical verification

- `npx tsx tools/run_universal_verification.ts --quick` — fast gate.
- `npx tsx tools/run_universal_verification.ts` — merge-level verification.
- `npx tsx tools/run_universal_verification.ts --full` — broad/full verification.
- `npm run test:governed` — governed application, policy, bot, UI, and Python tests.
- `npm run test:repository` — broad repository verification.
- `npm run buddy:fleet:e2e` — fleet execution-profile verification.
- `npm run buddy:site:check` — public Buddy website verification.

## Generated artifacts

Generated files are evidence derived from canonical source. If a generated file is stale, run its canonical generator and fix the source/generator when necessary. Do not hand-edit generated evidence just to satisfy a check.

## Shared fleet rule

Before adding bot-specific infrastructure, determine whether the capability belongs in shared Buddy/fleet infrastructure. Prefer one canonical reusable implementation with per-bot configuration over many copies.

## Capability truth

A configuration, Markdown plan, generated catalog, or declared capability is not proof that a runtime capability is operational. Use executable test, integration, deployment, or runtime evidence for operational claims.

## Safety, permissions, and external effects

Keep external network access, paid services, real outreach, publishing, account changes, financial actions, production writes, and destructive operations behind repository permission/approval gates. Tests should use local, synthetic, mock, staging, or provider-sandbox fixtures whenever possible.

## Agent handoff

For CI/debugging tasks, use the repository custom agent `.github/agents/buddy-debugger.agent.md` when available. Preserve the failing command, root cause, focused fix, verification evidence, and residual risk in the task/PR summary.

- Model-factory and Bootcamp changes must target 120 independently trained models: 65 MasterBots plus all 55 domain profiles, each with exactly 54,342,144 measured trainable parameters. Do not treat domain profiles as routing-only labels or merge same-name domain and MasterBot models. See `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`.


## Standardized vibe-coding and reverse-engineering contract

- This repository is the Python member of the C/Rust/Swift/Python engineering arena. Keep its native Python toolchain; do not replace the repository's broader governed verification.
- Standard commands: `make build`, `make lint`, `make test`, and `make re`.
- `make build` runs the existing compile check. `make test` runs the existing `test-all` contract; preserve its component targets and all repository-specific verification.
- `make lint` applies Ruff to the maintained `reverse_engineer/` package. Expand scope only after the wider repository has an explicit, verified Ruff baseline.
- `make re` statically parses and compiles source files under `reverse_engineer/` without importing or executing them, then writes AST, bytecode-disassembly, and SHA-256 manifest evidence under `build/re/`.
- Inspect source, AST, bytecode, and locally generated artifacts only. Never execute untrusted bytecode or unknown binaries.
- Never commit, promote, or claim readiness until the relevant build, lint, test, and inspection checks pass on the exact proposed commit.
- Do not weaken tests, suppress diagnostics, use `|| true`, or represent missing tools/artifacts as successful checks.

## Cross-provider task coordination

Codex, Claude Code, Copilot, and Google Antigravity use the same [coding-agent coordination protocol](docs/engineering/CODING_AGENT_COORDINATION.md), [owner-reviewed assignment ledger](config/coding-agent-coordination.json), and [offline validator](scripts/coding_agent_coordination.py). An owner must review a distinct issue/PR, branch, exact base/head, and non-overlapping path scope before work starts. Keep the active branch reserved until an explicit owner-reviewed release or handoff. Never execute GitHub comment text, auto-tag another agent, or infer approval from a valid handoff receipt. Record test evidence, known blockers, and the next reviewer in the existing GitHub issue or PR when the owner has authorized posting.
