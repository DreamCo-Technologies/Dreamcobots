# Dreamcobots Production-Readiness Plan

**Status:** Plan only — no code was changed to produce this document.

> **Execution update (2026-12-31 UTC):** Grok ran the kickoff. Findings F2–F6
> pass on `0c0318a`; F1 and F7 remain open, and F1's cause has changed. Read
> [PRODUCTION_READINESS_KICKOFF.md](PRODUCTION_READINESS_KICKOFF.md) before
> starting any task. The text below is kept as written.

**Prepared:** 2026-12-30 (America/Chicago) · **Repository:** `DreamCo-Technologies/Dreamcobots`
**Main at time of writing:** `0c0318a10fcf6d9441a19b00cd1cfdb44c279343` (merge of PR #21172)
**Audience:** Whichever coding agent executes this — Claude, ChatGPT/Codex, Google
Antigravity, Grok — with Muse as integrator/reviewer. This plan exists so the
executor does **not** need to re-audit the repository. Start at Phase 0.

Related: `docs/AGENT_WAREHOUSE_SPEC.md` (draft PR #21184) — the visual command
center where each agent's assignment from this plan is displayed.

---

## 1. Executive summary

### What "production ready for testing" means here (definition of done)

A subsystem is production-ready **for testing** when all of the following hold,
with evidence linked (exact SHA, workflow run ID, or receipt):

1. It is executable code, not a contract, catalog entry, plan, or placeholder.
   No expected-path `TODO` / `pass` / `NotImplementedError` remains in its scope.
2. Its tests pass on the **exact head** being merged, including the repo gates:
   Code Trust Gate, Full System Certification, Repository Test Matrix, and the
   documentation/catalog tests. Pending, cancelled, skipped, or stale runs are
   not passes.
3. Tenant/owner isolation is proven where data is per-user (PostgreSQL RLS).
4. Dependencies are declared in one canonical place per runtime, pinned or
   locked, and installable from a clean environment.
5. It has climbed the verification ladder at least to *Integration-tested*
   (see §5, Phase 4), and its status label says exactly how far it got:
   `Planned → Documented → Implemented → Repository-tested → Sandbox-tested →
   Integration-tested → Live-verified → Production-ready`.
6. Rollback is a revert; no gate or test was weakened to obtain green CI.

Anything short of that is labeled honestly at its actual rung. Per program
issue #19640: **no workstream is currently certified `PRODUCTION_READY`.**

### Current state at a glance (2026-12-30 evening)

- **53 open PRs** (32 draft, 21 ready for review). Batch-merge PR #21172
  (23 older PRs) merged to main at `0c0318a`. Overlapping batch PRs **#21174**
  (17 PRs) and **#21175** (15 PRs) are still open and ready — see Phase 0.
- Canonical audit #20020 (2026-12-19, base `37da7cf`, 8,439 tree entries,
  323 workflow YAML files) found main failing certification, trust gate,
  tenant isolation, and docs catalog. Those findings are the backbone of
  Phase 1; re-verify each against current main before fixing (some may have
  been partially addressed by the December PR waves, e.g. #20125
  "repair baseline gates", #19648 RLS assertions, #19642 core-runtime smoke).
- Marker counts (GitHub code search, whole repo, 2026-12-30): `TODO` 1,154 ·
  `placeholder` 446 · `mock` 241 · `"not implemented"` 42 ·
  `NotImplementedError` 23 · `FIXME` 7 · `"coming soon"` 3. Most `TODO`/`mock`
  hits are in `bots/*.md` profiles and docs, **not** production code — treat
  counts as a triage queue, not a defect count (see §3).

### Subsystem status table

| Subsystem | Status | Evidence |
|---|---|---|
| Buddy core / router / runtime | Partial — runtime & workbench exist; certification open | #19640 W15, W18, W20; #20020 finding 1 |
| 120 specialists (65 MasterBot + 55 domain) | Contract-only — 120 IDs, all `SPECIFIED_NOT_TRAINED`, zero checkpoints/receipts | #19640 W09–W14; #19451 |
| Buddy Bootcamp / training college | Partial/blocked — curriculum & safeguards exist; task mapping pending, 260 empty task-tier buckets, no mastery receipt | #19640 W05–W08; #19451 |
| Reasoning engine (100 strategies) | Contract-only — all `implemented=false`, needs injected verified executors | #20020 finding 9; PR #20008 |
| Universal visual assistant | Contract-only — no production camera sessions/runtime | #20020 finding 8; draft PR #20019 |
| Learning / training pipeline | Planning-only | #20020 finding 10; PR #20007; #19451 |
| Personal Buddy / customization / community | Partial — staging ledger + signed-update contracts in draft; not a complete publisher/updater | #19449; draft PR #19448 |
| App & Data Center / connectors / portable vault | Partial — contracts & registries; live provider verification open | #19472; #19640 W21, W24 |
| Creator Studio / marketplace / dataset sales | Partial — CAP-11 boundary merged; KMS/HSM signing, rights, payments unverified; cert smoke recorded `stripeConfigured=false` | #19472; #19640 W27, W30; #20020 finding 1 |
| Website / UI surfaces | Partial — many static pages; phone-layout fixes in flight in #21174; `FIXME`s in `website/actions-code-review.js`, `website/buddy-desk.js` | #21174; code search |
| Data / DB tenant isolation | Failing (as of audit) — RLS `WITH CHECK` spoofed-owner assertion failed; fix PRs since (#19648) need exact-main CI proof | #20020 finding 2; #19640 W19 |
| CI / trust gates | Failing (as of audit) — Full System Certification, Code Trust Gate, Repository Test Matrix, Python Vibe/Reverse-Engineering CI, complaint-intake workflow | #20020 findings 1, 3, 5, 6 |
| Docs / catalogs / knowledge base | Stale (as of audit) — `tests.test_markdown_knowledge_base` 29 failures + 1 error; regeneration PRs since (#19644, #19645) need exact-head proof | #20020 finding 4; #19640 W22, W23 |
| Signed updates / security | Contract-only — Ed25519 manifest verification & key rotation still required work | #19449 workstream D |
| Workflow footprint | Risk — 323 workflow YAML files, `workflow_run`/comment fan-out queues many triage runs | #20020 finding 7 |
| Government/finance/deal/GameTitan domains | Partial — code exists; licensing, live data, sandbox/CI receipts unproven | #19640 W25–W29 |

---

## 2. How to use this plan (rules for the executing agent)

1. **One issue, one owner, one branch, one PR** per task unit below. Never two
   agents on one branch. Reviewer ≠ author (Muse reviews what others write).
2. **Do not create duplicate tracking issues.** Every gap below links the
   existing issue/PR that already covers it — work there.
3. **Never merge a draft as-is, and never merge overlapping batch PRs.**
   Drafts do not finish themselves: the owning agent finishes, or hands off
   explicitly in the PR thread.
4. **Generated files are regenerated, never hand-edited** (catalogs, registries,
   master maps, knowledge-base snapshots). If a test demands a catalog update,
   run the repo's generator.
5. **Exact-head evidence only.** Quote SHA + workflow run ID for every claim.
   A green intermediate step, queued job, or catalog entry closes nothing.
6. **Fail closed.** Preserve approval gates for external actions (merge,
   deploy, spend, sign, contact, transact). No secrets/PATs in logs or code.
7. Update the status label of each workstream only with a receipt, using the
   ladder in §1. Preserve failure history; do not relabel to look done.

Suggested owners used below: **Claude** = builder/merger · **Codex** =
ChatGPT/Codex lane · **Antigravity** = Google Antigravity lane · **Grok** =
Grok lane · **Muse** = integrator/reviewer (triage, merge order, gate
verification, spec/review — deliberately not the bulk builder, to conserve
the owner's Muse usage).

---

## 3. Gap inventory

Severity: **S0** blocks testing anything · **S1** blocks a subsystem ·
**S2** quality/debt. Confidence reflects how directly the evidence was checked.

### 3.1 Failures (known red on main, from audit #20020 — re-verify first)

| # | Gap | Sev | Evidence | Covered by |
|---|---|---|---|---|
| F1 | Full System Certification fails closed on main; runtime smoke `stripeConfigured=false` | S0 | #20020-1, run 50360846055 | #20020; partial: #19642 |
| F2 | PostgreSQL tenant/owner isolation: RLS `WITH CHECK` spoofed-owner test fails | S0 | #20020-2, run 50360845645, job `conversation-owner-isolation` | #20020; fix candidate #19648 |
| F3 | Code Trust Gate fails: "Verify changed executable code has test evidence" | S0 | #20020-3, run 50360845687 | #20020; partial: #20125 |
| F4 | Docs catalog stale: 29 failures + 1 error in `tests.test_markdown_knowledge_base` | S1 | #20020-4, run 50360845683 | #20020; regen #19644/#19645 |
| F5 | Python Vibe Coding / Reverse Engineering CI: Ruff import order, formatting, ClassVar, executable-markdown issues | S1 | #20020-5, run 50360845605 | #20020 |
| F6 | Complaint intake workflow not green: missing .github/workflows/buddy-complaint-repair.yml (planned — not in the repository yet) etc. | S1 | #20020-6, run 50526660264 | #20020 |
| F7 | 323 workflows; `workflow_run`/issue-comment fan-out floods Actions queue | S1 | #20020-7 | #20020; partial: #19643 |

### 3.2 Placeholders, stubs, plans-not-code

| # | Gap | Sev | Evidence | Covered by |
|---|---|---|---|---|
| P1 | 120 specialists `SPECIFIED_NOT_TRAINED`; zero checkpoints/training receipts; parameter-count conflict 54,342,144 vs 54,342,144 topology blocks canonical weight updates | S1 | #19640 W10, W11; #19647 | #19451, #19640 |
| P2 | Reasoning engine: 100 strategies `implemented=false`; needs verified executors + host authorization | S1 | #20020-9, PR #20008 | #20020 |
| P3 | Visual assistant contract, not runtime (camera sessions, general vision missing) | S1 | #20020-8, draft PR #20019 | #20020 |
| P4 | Learning/training PR planning-only; per-target datasets, optimizer steps, checkpoint save/reload, holdouts unproven at scale (tiny CPU proof only) | S1 | #20020-10, PR #20007; #19451 | #19451 |
| P5 | Bootcamp task assignment `TASK_MAPPING_PENDING`; 260 empty task-tier buckets; no 92/100 mastery receipt | S1 | #19640 W06, W08, W09 | #19451, #19640 |
| P6 | Signed updates: Ed25519 verification, key rotation/revocation not implemented; contribution publisher/device updater incomplete | S1 | #19449 D; draft PR #19448 | #19449 |
| P7 | Marker debt: `TODO` 1,154 / `placeholder` 446 / `mock` 241 / `"not implemented"` 42 / `NotImplementedError` 23 / `FIXME` 7 / `"coming soon"` 3 (repo-wide, 2026-12-30). Sampled hits are mostly `bots/*.md`, docs, tests — **confidence: counts exact, severity per-hit unverified**. Real-code examples: `runtime/compiled_bots/base.py` (`NotImplementedError` — check if abstract-base by design), `website/actions-code-review.js` + `website/buddy-desk.js` + `tools/audit_trusted_code_delivery.py` (`FIXME`) | S2 | Code search 2026-12-30 | #19640 acceptance rule (no expected-path placeholders) |
| P8 | Mission execution approval-gated/planning-only; routing exists, live provider evidence unverified | S1 | #19640 W15, W20 | #19640 |
| P9 | W05 sandbox risk: PR-controlled tests run without OS/container/network sandbox under a write-capable token — keep draft-only until sandboxed | S0 | #19640 W05 (#19578) | #19640 |

### 3.3 Missing / fragmented dependencies

Root listing at `0c0318a` (checked 2026-12-30) shows:

- **15 fragmented Python manifests**: `requirements-buddy-gpt.txt`,
  `-buddy-learning`, `-buddy-os`, `-cache-optional`, `-ci-tools`,
  `-foundry-training`, `-foundry`, `-hf-learning`, `-media`,
  `-pgvector-test`, `-reverse-engineer`, `-tools`, `-training-college`,
  `-vibe-studio`, `-world-hub`, plus a `requirements/` directory.
- **No root `requirements.txt`, `pyproject.toml`, `Pipfile`, or
  `poetry.lock`** in the root listing — there is no single canonical Python
  dependency declaration, so "install everything" and version-conflict
  detection have no obvious entry point. (Manifest *contents*/pinning were
  not sampled for this plan — first executor task in Phase 1 is to audit
  pins, duplicates, and conflicts across the 15 files; do not assume.)
- Node side has `package.json` + `package-lock.json` (good), plus
  `vite.config.ts`, `playwright.config.ts`, `drizzle.config.ts`,
  `tailwind.config.ts`, `tsconfig.json` — one JS toolchain, verify scripts
  map to CI jobs.
- Deploy/config sprawl to reconcile: `vercel.json`, `wrangler.jsonc`,
  `cloudbuild.yaml`, `app.yaml`, `docker/`, `dev-environment.nix`,
  `.env.example`, `.env.buddy-local.example` — one documented deploy path
  per surface, or explicitly label the rest experimental.
- Runtime config gaps already observed: `stripeConfigured=false` in
  certification smoke (F1) — payments cannot be tested end-to-end until
  test-mode Stripe config is wired through CI secrets (never committed).

### 3.4 Process gaps

| # | Gap | Sev | Evidence |
|---|---|---|---|
| R1 | Overlapping batch-merge PRs (#21172 merged 23; #21174 = 17 and #21175 = 15 still open/ready) — merging another as-is duplicates/conflicts with what #21172 already landed | S0 | PR state 2026-12-30 |
| R2 | 32 of 53 open PRs are drafts with no visible finish/hand-off owner | S1 | PR counts 2026-12-30 |
| R3 | 30 workstreams, none `PRODUCTION_READY`; status advancement needs receipts, not relabeling | S1 | #19640 |
| R4 | Agent Warehouse (who owns what, visually) is spec-only | S2 | Draft PR #21184 |


---

## 4. Sequenced execution plan

Phases are dependency-ordered: do not start a phase's merge work until the
previous phase's exit criteria are met (spec/design work may overlap).
Each task is sized as **one issue / one owner / one branch / one PR**.
Validation commands are quoted only where evidence named them; otherwise
marked *(confirm from repo)* — the executor must read the workflow/Makefile
and record the real command in the PR, not invent one.

### Phase 0 — Stop the bleeding (merge order & draft triage)

*Exit criteria: no overlapping batch PR can merge; every open draft has a
named owner and a finish-or-close decision; main is the single source of truth.*

| Task | Owner | Acceptance criteria |
|---|---|---|
| 0.1 Diff #21174 and #21175 against current main (`0c0318a`+): list which of their 17/15 constituent PRs already landed via #21172, which remain unique, which conflict | Muse (triage) → Claude (execute) | Written overlap table on both PRs; recommendation: close-and-reissue unique remainder as individual PRs, or rebase with duplicates removed. **Neither merges as a batch.** |
| 0.2 Re-issue surviving unique changes from 0.1 as individual PRs, one concern each, exact-head CI | Claude | Each PR links its original constituent PR; no batch titles |
| 0.3 Draft triage: for all 32 drafts, owner posts finish / hand-off / close decision with date; stale-base drafts rebase or close | Muse (list) + each owner | Zero drafts without an owner+decision; count reported on #19640 |
| 0.4 Adopt team rules (§2) into `AGENTS.md`/`CLAUDE.md` if not already present verbatim; link this plan + #21184 spec | Codex | Rules file diff reviewed by Muse; no other files touched |
| 0.5 Freeze rule until Phase 1 exit: merges only for gate fixes, security, and Phase 0 re-issues | Owner (Irean) decides; Muse enforces in review | Stated on #20020 and #19640 |

### Phase 1 — Gates green on main

*Depends on: Phase 0. Exit criteria: on one exact main SHA, Code Trust Gate,
Full System Certification, Repository Test Matrix, and docs-catalog tests all
pass in the same run set; run IDs recorded on #20020.*

| Task | Owner | Acceptance / validation |
|---|---|---|
| 1.1 Re-verify F1–F7 against current main; close or update each audit finding with run IDs (do not fix what is already fixed) | Muse | #20020 updated per-finding: still-failing / fixed-in-#PR / superseded |
| 1.2 RLS tenant isolation (F2): land/verify #19648-style assertions — owner context, cross-tenant read denied, spoofed-owner write denied, context reset after commit/rollback | Claude | Repository Test Matrix job `conversation-owner-isolation` green on exact head |
| 1.3 Code Trust Gate (F3): clear blocker inventory — every changed executable file has test evidence; add tests, never weaken the gate | Codex | Gate step "Verify changed executable code has test evidence" green |
| 1.4 Full System Certification (F1): separate core-runtime smoke from external-service readiness (pattern in #19642); wire test-mode Stripe via CI secrets so `stripeConfigured` is truthful; explicit-evidence-only exceptions, no silent skips | Claude | Certification green on exact main SHA; smoke output attached |
| 1.5 Docs catalog (F4): regenerate via repo generators (pattern #19644/#19645), fix stale provenance at the source | Antigravity | `tests.test_markdown_knowledge_base` green *(confirm exact invocation from workflow)* |
| 1.6 Ruff/format/ClassVar cleanup (F5) in Vibe/Reverse-Engineering scope only | Grok | That CI workflow green; no behavior changes in the diff |
| 1.7 Complaint intake (F6): restore missing workflow/files or remove the dead references — one or the other, with rationale | Codex | Workflow green or cleanly removed with docs updated |
| 1.8 Workflow fan-out (F7): audit 323 workflows for trigger overlap; add concurrency/cancellation to read-only triage (pattern #19643); delete dead workflows | Antigravity | Workflow count + queue behavior reported; no required check removed |
| 1.9 Dependency audit (§3.3): inventory pins/duplicates/conflicts across 15 `requirements-*.txt` + `requirements/`; propose canonical layout (e.g. one `pyproject.toml` or a documented manifest map); clean-env install proof per runtime | Codex | Audit table in PR; follow-up PR implements layout; installs succeed from clean env *(commands confirm from repo)* |
| 1.10 W05 sandbox (P9): PR-controlled tests run sandboxed (container, no network, least-privilege token) or stay draft-only | Claude | Sandbox evidence on #19640 W05; token scope documented |

### Phase 2 — Contracts → runtimes

*Depends on: Phase 1 exit (so new runtime code lands on green gates).
Exit criteria: each former contract has a running implementation with
repository tests, or is explicitly descoped by the owner.*

| Task | Owner | Acceptance / validation |
|---|---|---|
| 2.1 Reasoning engine executors (P2): implement verified executors for a first slice of the 100 strategies; flip `implemented` only per-strategy with tests; host-authorization boundary enforced | Claude | Per-strategy test evidence; registry truthfully reports implemented count |
| 2.2 Visual assistant runtime (P3): production camera session lifecycle + general vision path behind consent; contract PR #20019 becomes implementation PR(s) | Antigravity | Sandbox-tested session flow; privacy/consent tests |
| 2.3 Training pipeline proof (P4): one specialist end-to-end — dataset lineage, full-weight optimizer steps, checkpoint save/reload, private holdout, benchmark, model card (scale the existing tiny CPU proof) | Claude | Receipts attached to #19451; reproducible run |
| 2.4 Resolve parameter-count conflict (P1): owner decision 54,342,144 vs 54,342,144 topology (#19647), recorded as ADR | Owner decides; Muse records | Decision linked from #19451/#19640; guard updated |
| 2.5 Marker sweep, production paths only (P7): triage `NotImplementedError`/`FIXME`/`"not implemented"` hits outside `bots/*.md`, docs, tests; fix, ticket, or mark abstract-by-design with comment | Grok | Hit list with disposition per item; zero unexplained expected-path stubs in touched scope |

### Phase 3 — Buddy product surfaces

*Depends on: Phase 2 for training-dependent items; other items may parallelize
once Phase 1 is green. Exit criteria per surface: Integration-tested rung with
receipts on its tracking issue.*

| Task | Owner | Acceptance / validation |
|---|---|---|
| 3.1 Bootcamp (P5): source-backed task mapping fills 260 buckets or rescopes them; graduation/mastery evidence defined and produced for first cohort | Claude | #19451 sections A–B evidence; no `TASK_MAPPING_PENDING` |
| 3.2 120 specialists activation: per-target curriculum/dataset/tokenizer/weights/optimizer/checkpoint/holdout/benchmark, router composition with policy, health, cost, fallback — in waves, not all at once | Claude + Codex (parallel lanes, disjoint targets) | Wave receipts on #19451; router tests; honest per-target status |
| 3.3 Personal Buddy data plane + capability-gap builder (#19449 A–B): private customization, extension building with consent boundaries | Codex | Privacy/isolation tests; #19449 evidence |
| 3.4 Community contributions (#19449 C): staging ledger → reviewed, versioned publisher | Antigravity | End-to-end contribution flow sandbox-tested |
| 3.5 Signed updates (P6, #19449 D): Ed25519 manifest verification, key rotation/revocation, device updater | Claude | Tamper/rotation tests; fail-closed on bad signature |
| 3.6 App & Data Center (#19472): connector directory, opt-in workflow memory, portable vault export, consent invariants | Codex | Export/restore proof; per-app opt-in tests |
| 3.7 Creator Studio + marketplace (#19472, W27/W30): rights-cleared publishing, dataset sales, KMS/HSM signing, test-mode payments end-to-end | Antigravity | Test-mode purchase + payout-ledger proof; rights checks enforced |
| 3.8 Agent Warehouse build from draft PR #21184 spec; assignments mirror this plan's owners | Claude (build), Muse (review vs spec) | Spec acceptance criteria; live GitHub data, no fabricated status |
| 3.9 Domain lanes W25–W29 (gov/finance/deal/GameTitan): licensing + live-data verification per lane, or explicit experimental label | Grok | Per-lane evidence or label on #19640 |

### Phase 4 — Testing readiness

*Depends on: Phases 1–3 per subsystem. Exit criteria: every subsystem claimed
ready sits at Integration-tested or above with linked receipts; the rest are
labeled at their true rung.*

| Task | Owner | Acceptance / validation |
|---|---|---|
| 4.1 Test-matrix completeness: success/invalid/failure/permissions/isolation/idempotency/rollback/boundary coverage per workstream (per #19640 acceptance) | Codex | Matrix report; gaps ticketed individually |
| 4.2 Specialist holdouts/benchmarks: private holdout per trained target, benchmark suite, regression thresholds in CI | Claude | Benchmark receipts; no training on holdout (lineage proof) |
| 4.3 Verification-ladder audit: assign every subsystem/workstream its rung with evidence links; publish table (update §1) | Muse | Table on #19640; no rung claimed without receipt |
| 4.4 Sandbox → integration → live drills: provider adapters, webhooks, storage, media renderers, deployment wiring (#20020-11) | Antigravity | Drill reports with run IDs; fail-closed flags preserved |
| 4.5 Load/queue behavior: Actions fan-out (F7) and runtime queues under realistic PR volume | Grok | Measurements before/after; concurrency limits set |

### Phase 5 — Release hardening

*Depends on: Phase 4. Exit criteria: a release candidate can be deployed,
observed, and rolled back by someone other than its author, from docs alone.*

| Task | Owner | Acceptance / validation |
|---|---|---|
| 5.1 Security pass: secret scanning (`.gitleaks.toml` exists — verify CI enforcement), CodeQL/supply-chain checks, token scopes, RLS re-test | Claude | Scan reports clean or waivers documented with expiry |
| 5.2 Observability: health endpoints, structured logs, alerting on certification/gate failures | Codex | Dashboard/alert proof in sandbox |
| 5.3 Rollback & recovery drills: revert path, DB migration rollback, signed-update revocation drill | Antigravity | Drill receipts; runbook in `docs/` |
| 5.4 One documented deploy path per surface (§3.3 config sprawl); experimental paths labeled | Grok | Deploy docs match CI; stale configs removed or labeled |
| 5.5 Release checklist + versioning: changelog, model cards, dataset licenses, third-party notices current | Muse (review) + Claude | Checklist signed per release; notices regenerated |

---

## 5. Risks & anti-patterns (learned from this repo's own history)

- **Overlapping batch merges** (#21172 vs #21174/#21175): duplicate/conflicting
  landings, unreviewable diffs. Batch PRs are banned by §2; re-issue singly.
- **Merging drafts** or treating drafts as self-finishing: half-done work
  reaches main with no owner. Finish, hand off explicitly, or close.
- **Hand-editing generated catalogs/registries** to make tests pass: the next
  regeneration reverts you and re-stales the catalog (F4). Fix the generator
  or the source, then regenerate.
- **Claiming production-ready without live evidence**: catalog entry, plan,
  queued job, or green intermediate step ≠ done (#20020 protocol). Receipts
  or it didn't happen; label the true ladder rung.
- **Weakening gates to get green**: deleting tests, adding skip markers, or
  loosening trust/certification checks converts S0 failures into silent risk.
  Reviewer must diff-check for this explicitly.
- **Two agents, one branch** / stale-base mega-PRs (cf. #19610, 75-file
  mixed-domain bundle): split by concern, rebase on current main.
- **Training claims without lineage**: no trained-weights/mastery claims
  without dataset rights, holdout separation, and checkpoint receipts.
- **Unsandboxed PR-controlled code with write tokens** (W05): draft-only
  until sandboxed.
- **Usage burn**: re-auditing 8,439 files per agent. This plan + #20020 +
  #19640 are the audit; executors verify only their task's slice.

---

## 6. Kickoff prompt (paste to the agent picking up Phase 0/1)

```text
You are executing Phase 0 and Phase 1 of docs/PRODUCTION_READINESS_PLAN.md in
DreamCo-Technologies/Dreamcobots. Read that plan, audit issue #20020, and
program issue #19640 first — do not re-audit the whole repository.

Rules: one issue / one owner / one branch / one PR per task. No batch-merge
PRs. Never merge a draft. Generated files are regenerated, never hand-edited.
Exact-head evidence only: quote SHA + workflow run ID for every claim. Never
weaken a gate or test to get green. External actions stay approval-gated.

Start with task 0.1: diff PRs #21174 and #21175 against current main, post the
overlap table (already landed via #21172 / unique / conflicting) on both PRs,
and recommend close-and-reissue for the unique remainder. Do not merge either
batch PR. Then task 1.1: re-verify audit findings F1–F7 against current main
and update #20020 per finding with run IDs. Report back with links before
starting any fix PR.
```

---

## 7. Scope & honesty note

- **Sampled, not exhaustive.** This plan was compiled 2026-12-30 from:
  canonical issues #20020, #19640, #19451, #19449, #19472 (read in full);
  open-PR counts and titles (53 open / 32 draft / 21 ready; titles scanned
  for batch/placeholder signals); 8 bounded code searches (counts + top
  example paths in §3.2 — individual hits were not all inspected, so
  per-hit severity is unverified); root directory listing at main
  `0c0318a` (manifest *presence* verified; manifest *contents*/pinning not
  sampled — see task 1.9).
- Audit findings F1–F7 are as of 2026-12-19 (base `37da7cf`) unless a later
  PR is cited; December PR waves may have partially addressed some — task
  1.1 re-verifies before anyone fixes anything.
- No workflows were rerun, nothing was installed, and no code was changed to
  produce this plan. Validation commands are quoted only where evidence
  named them; the rest are marked *(confirm from repo)*.
- If reality disagrees with this plan, reality wins: update this file in the
  same PR that proves it wrong, with the receipt linked.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-desk-claim-review.test.mjs](tests/buddy-desk-claim-review.test.mjs)
