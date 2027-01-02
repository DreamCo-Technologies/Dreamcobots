# Failure Triage: the "~1,800 failures" — root causes & parallel-lane fix plan

**Date:** 2026-12-30 (evening, America/Chicago) · **Repo:** DreamCo-Technologies/Dreamcobots
**Main at triage:** `8228639d310a80cea8b24fffa4a32e653b0b2f59` (merge of #21185)
**Status:** DRAFT plan. No code was fixed by this document. Executor: start at Step 0.

> **Owner constraint (read first):** Claude Code estimated **six hours** for one agent to fix
> these failures alone. The owner does **not** want any single agent doing that much work and is
> usage-conscious across **all** agents (Claude, ChatGPT/Codex, Google Antigravity, Grok, Muse).
> This plan is therefore efficiency-first: root-cause grouping, small parallel lanes, scripts/CI
> doing the heavy lifting, and hard stop conditions. No lane is a multi-hour monolith.

---

## 1. What the "1,800 failures" actually was — honest answer

**The exact figure could not be verified from GitHub evidence.** Searches for `1800 failures` and
`1,800` in issues/PRs returned zero results, and neither #21186 nor #21187 mentions it in body or
comments. The most plausible source is a **local full test-suite run by Claude Code** while building
#21186/#21187 — i.e. ~1,800 failing *tests/assertions*, not 1,800 CI checks and not 1,800 bugs.

What GitHub CI actually showed at triage time (exact heads `2923ac88` for #21186, `9af6365c` for #21187):

| PR | Check-runs | Success | Skipped | Queued/in-progress | Failed |
|---|---|---|---|---|---|
| [#21186](https://github.com/DreamCo-Technologies/Dreamcobots/pull/21186) merge 17 PRs (295 files, +26,539/−214,720) | 98 | 48 | 13 | 35 | **2** |
| [#21187](https://github.com/DreamCo-Technologies/Dreamcobots/pull/21187) offline reasoning + signed updates (40 files) | 53 | 12 | 5 | 34 | **2** |

Confirmed CI failures at triage time:

- **Workers Builds: dreamcobots** — failed on *both* PRs; Cloudflare bot comments say
  "Deployment skipped" on both. (#21186 run 163796791464, #21187 run 163797234055)
- **CPU contract and integrity audit** — failed on #21186
  ([job](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52907526065/job/163796804925)).
- **trusted-code** — failed on #21187
  ([job](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52907646059/job/163797215212)).

Both PRs were `mergeable_state: unstable` with most checks still queued — the repo fans out to
~50–100 check-runs per PR, so "CI is red" and "1,800 tests failed locally" are different signals.
**Do not treat 1,800 as a bug count.** In a repo this size (8,439 tree entries at last audit,
#20020), one broken generated catalog, one missing dependency, or one date/clock assumption
cascades into hundreds of test failures. Step 0 below gets the real per-root counts cheaply.

---

## 2. Root-cause groups

Counts are **not allocated** where evidence doesn't support it — inventing a breakdown of 1,800
would waste every agent's usage chasing fiction. Step 0 produces the real counts in one scripted run.

| # | Root-cause group | Est. share of 1,800 | Evidence | Severity | Suggested owner |
|---|---|---|---|---|---|
| R1 | **Generated-catalog drift** — catalogs/registries/master-map out of sync with source; every test asserting catalog freshness fails together | Likely largest cascade; unquantified | #21187 adds `tools/settle_generated_catalogs.sh` "rebuilds the generated catalogs in the one order that settles"; #21186 diff is "mostly rebuilt catalogs"; #20020 docs catalog stale (29 failures + 1 error) | High — blocks gates | Script, not an LLM (Lane F) |
| R2 | **Date/clock assumptions** — tests comparing deadlines to the real clock start failing as dates pass | Small count, repo-wide blast radius | #21187 body: grant discovery "compared deadlines with the real clock. A test with a December 30 deadline therefore began failing on every pull request that runs it" (fixed in #21187; same pattern may exist elsewhere) | High | Codex (Lane B) |
| R3 | **Missing/fragmented dependencies** — 15 `requirements-*.txt`, no root manifest; tests error on import rather than fail on logic | Potentially hundreds of collection errors if env is incomplete | Production plan #21185; #21187: "3 skipped because FastAPI is not installed locally" | High | Antigravity (Lane C) |
| R4 | **Site-size limit** — 51.71 MiB of 52 MiB cap; Workers Builds failing/skipped on both PRs | 2 CI failures confirmed; may also fail size-asserting tests | #21187 verification notes; Workers Builds failures above | High — deployment blocked | Grok (Lane D) |
| R5 | **Trust/certification gates** — Code Trust Gate, Full System Certification, trusted-code | Few checks, but they gate merging | trusted-code failed on #21187; #20020: certification + trust gate failing on main (re-verify — Dec PR waves may have partially fixed) | Critical | Claude (Lane A) |
| R6 | **PostgreSQL RLS tenant isolation** — spoofed-owner assertion rejected by policy | 1 known test area | #20020 audit finding 2 (re-verify on current main) | Critical (security) | Claude (Lane A, sub-lane) |
| R7 | **CPU contract / integrity audit** | 1 CI failure confirmed | #21186 failed job above | Medium | Codex (Lane B, sub-lane) |
| R8 | **Workflow fan-out / queue saturation** — 323 workflow YAMLs, ~50–100 check-runs per PR, most queued | Not failures, but makes every signal slow and expensive | Check-run counts in §1; #20020 | Medium | Muse (integrator, Lane G) |
| R9 | **Batch-PR reviewability** — 295-file PR exceeds CodeRabbit's 100-file limit; review skipped | Process failure, not test failure | CodeRabbit comment on #21186 | Medium | Owner + Muse |
| R10 | **Placeholder/contract-only surface** — TODO 1,154 · placeholder 446 · mock 241 · "not implemented" 42 (mostly docs/bot profiles/tests) | Triage queue, **not** part of the 1,800 unless tests assert on them | #21185 production plan marker counts | Low for this fix | Nobody yet — Phase 2+ of #21185 |

**Confirmed from evidence:** R1 (mechanism), R2 (one instance, fixed in #21187), R4, R5 (trusted-code),
R7, R8, R9. **Inferred, needs Step 0 counts:** R1/R3 share of the 1,800, R6 current state, R2 recurrence.

---

## 3. Why this collapses the 6-hour estimate (no time guarantee)

The 6-hour figure assumes one agent serially reading failures, fixing, and re-running suites.
This plan removes the three multipliers:

1. **Grouping before fixing.** 1,800 failures sharing ~6–8 roots means fixing a root deletes
   hundreds of failures at once. Nobody fixes failures one at a time.
2. **Scripts over tokens.** Catalog regeneration, codemods, and targeted test runs are shell
   commands, not LLM reasoning. Agents write/run one command and read a count, instead of
   reading thousands of lines.
3. **Parallel lanes with disjoint file ownership.** Five agents work simultaneously without
   merge conflicts, and CI — not an agent — is the verifier.

No specific completion time is promised: Step 0 counts decide. If Step 0 shows the failures are
*not* concentrated in a few roots, stop and re-plan with the owner instead of grinding.

---

## 4. Step 0 — get real counts (one scripted run, ~zero LLM usage)

Whoever runs this first (any agent, or the owner locally) does **exactly** this and reports the
table back before any fixing starts:

```bash
# On the branch that produced the 1,800 (ask Claude which head it ran), clean env:
python -m pytest -q --tb=no -rf 2>&1 | tee /tmp/failures.txt
# Group by error type and by top-level test module — counts, not full tracebacks:
grep -E '^(FAILED|ERROR)' /tmp/failures.txt | awk '{print $2}' | cut -d: -f1 | sort | uniq -c | sort -rn | head -40
grep -oE '(ModuleNotFoundError|ImportError|AssertionError|FileNotFoundError|KeyError|TypeError|ValueError)[^ ]*' /tmp/failures.txt | sort | uniq -c | sort -rn
```

Report: total failed/error, top 20 files by failure count, error-type counts, exact head SHA,
exact command, Python version, which requirements files were installed. **If the total is not
~1,800, say what it is** — the plan re-sizes from real numbers. Attach counts to this PR/issue;
do not paste 1,800 lines of traceback anywhere (that burns every reader's usage).

---

## 5. Parallel lanes (file ownership = no conflicts)

Rules for every lane: one issue / one owner / one branch / one PR · reviewer ≠ author ·
never merge a draft · never hand-edit generated catalogs (use `tools/settle_generated_catalogs.sh`) ·
run **only your lane's targeted tests**, never the full suite per fix · report failure count
before/after · **stop condition:** if your root cause is bigger than estimated (touches files
outside your ownership, or >~2× expected scope), stop, report counts + evidence, and wait —
do not grind, do not expand scope silently.

### Lane assignment table (copy into the Agent Warehouse)

| Lane | Agent | Files owned (only these) | Job | Done when |
|---|---|---|---|---|
| A | **Claude** | Gate/trust/certification code + RLS policy/tests (paths from #20020) | Re-verify R5+R6 on current main; fix trusted-code failure on #21187; RLS spoofed-owner test | Exact-head Code Trust Gate + Full System Certification green; RLS test passes |
| B | **ChatGPT/Codex** | Date/clock-sensitive tests + CPU contract audit code | Grep for real-clock comparisons in tests (`date.today`, `datetime.now` vs fixed deadlines), fix pattern-wide via codemod where mechanical; fix R7 | Targeted tests pass with system date faked ±30 days; CPU audit job green |
| C | **Google Antigravity** | `requirements*.txt`, `requirements/`, CI install steps | Dependency audit: one install command that makes collection errors = 0; pin/fragmentation fix per #21185 task 1.9 | Fresh-env `pytest --collect-only` has 0 import errors |
| D | **Grok** | `website/` assets, Workers config | Get site under size cap with headroom (target ≤50 MiB); fix Workers Builds on #21186/#21187 | Workers Builds green on both PRs; size reported |
| E | **Muse** | Docs only: this plan, #21185 plan, warehouse spec | Integrator/reviewer: Step 0 counts, lane coordination, review other lanes' PRs, merge order | All lanes reviewed; single integration PR/merge sequence executed |
| F | **Script (any agent runs it)** | Generated catalogs/registries | `tools/settle_generated_catalogs.sh` — **runs last**, after code lanes merge | Catalog freshness tests pass; no hand edits |
| G | **Muse + owner** | Workflow YAML (later, separate PR) | Reduce check fan-out/queue time (R8) — not on the critical path | Median PR check count/time reported before/after |

**Sequencing:** Lanes A–D run **simultaneously** (disjoint files). Lane F runs **after** A–D merge
(catalogs settle once, not per lane — this alone removes most rebuild churn). #21186 merges before
#21187 per #21187's own instructions; then merge `main` into #21187 and run Lane F there.
Integration is one step at the end, owned by Muse: verify exact-head gates, then merge order.

**Splitting rule:** if Step 0 shows any lane's group is >~300 failures or touches >~20 files,
split it into sub-lanes by test module before assigning. No agent takes a multi-hour monolith.

---

## 6. Paste-ready lane prompts (usage-saving)

Each prompt forbids re-auditing. Replace bracketed parts; paste as-is.

```text
You are Lane [X] in docs/FAILURE_TRIAGE_1800.md. Read ONLY that file's §2 row [R#] and §5 Lane [X].
Do NOT re-audit the repo, do NOT read unrelated files, do NOT run the full test suite.
Your files: [ownership list]. Your job: [job]. Done when: [done-when].
Run only targeted tests for your lane. Use scripts/codemods for mechanical changes.
Report: failure count before/after, files changed, exact commands run.
STOP and report instead of continuing if: the root cause touches files outside your ownership,
scope looks >2x the estimate, or a gate fails for a reason outside your lane.
One branch, one PR, draft until exact-head Code Trust Gate + Full System Certification pass.
Never hand-edit generated catalogs. Never merge your own PR.
```

**Kickoff prompt (Step 0 + Lane A, for Claude):**

```text
Read docs/FAILURE_TRIAGE_1800.md. First run Step 0 exactly as written on the head where you
saw ~1,800 failures and report the counts table — do not fix anything yet, do not paste
tracebacks. Then take Lane A only. The other lanes belong to other agents; do not do their
work even if you see how. Six hours solo is what we're avoiding: grouping + parallel lanes +
scripts, not grinding.
```

---

## 7. Acceptance criteria

- [ ] Step 0 counts published (total, top files, error types, head SHA, command, env)
- [ ] Each lane PR: targeted tests green, before/after counts in PR body, files within ownership
- [ ] Workers Builds green; site size ≤50 MiB reported
- [ ] Lane F catalog settle run once after code lanes; catalog freshness tests pass
- [ ] Exact-head **Code Trust Gate** and **Full System Certification** green on the integration head
- [ ] Full suite run **once** at integration (by CI), failure total reported vs the original ~1,800
- [ ] No batch merges, no draft merges, reviewer ≠ author on every lane PR
- [ ] Rollback per lane = revert that lane's merge commit

## 8. Anti-patterns (each one has already cost this repo time/usage)

- Fixing failures one at a time / full-suite re-run per fix
- Overlapping batch-merge PRs (#21172/#21174/#21175 pattern; #21186 is 295 files — review was skipped)
- Hand-editing generated catalogs instead of running the settle script
- Merging drafts, or merging on "tests passed locally" instead of exact-head CI
- One agent silently absorbing another lane's work (usage blow-up + conflicts)
- Pasting huge logs/tracebacks into issues/PRs/prompts (counts and top-20 only)

---

## 9. Update 2026-12-31 ~00:11 CST — final GitHub tallies & deduped roots

Re-verified after the owner approved executing this lane plan. #21186 **merged**;
open PRs fell 54 → **37 (18 draft)**.

| PR | State | Checks | Success | Skipped | Failed | Pending |
|---|---|---|---|---|---|---|
| #21186 merge 17 PRs | **merged** | 175 | 150 | 20 | **4** | 1 (supply-chain) |
| #21187 offline reasoning + signed updates | open, ready | 68 | 49 | 13 | **5** | 1 (supply-chain) |
| #21188 this triage (draft) | open, draft | 42 | 28 | 10 | **3** | 1 (supply-chain) |

**GitHub's final verdict vs Claude's local ~1,800:** GitHub shows **12 failing check jobs
across 3 PRs, deduping to 7 distinct checks** — not 1,800 failures. The 1,800 was a local
full-suite test count; it never appeared in GitHub evidence. Do not budget six hours against it.

### Deduped failing checks → root causes

| Failing check | Where | Root cause (evidence) | Lane |
|---|---|---|---|
| Workers Builds: dreamcobots | #21186, #21187, #21188 | Cloudflare "Deployment skipped" on every PR incl. a 1-file docs PR → account/site-level, not PR code. Site 51.71/52 MiB per #21187 notes (R4) | Grok (D) |
| CPU contract and integrity audit | #21186, #21187, #21188 | `buddy-daily-audit.yml` job running `scripts/buddy_daily_audit.py` (Python 3.11 + media_studio deps); fails identically on a docs-only PR → pre-existing on main, not caused by these PRs (R7) | Codex (B) |
| certify | #21186, #21187 | Full System Certification regenerates catalogs/registries then certifies; drift breaks it (R1+R5) | Claude (A), after Lane F settle |
| trusted-code | #21187 only | Code Trust Gate: change-coverage audit + generated-registry refresh; #21187's 40 files need test evidence / settled registries (R1+R5) | Claude (A) |
| Claim surfaces require all four gates | #21186 (merged) | `frontier-claim-trust-gate.yml`; gates not all green at merge → now a main-branch debt (R5) | Claude (A) |
| format-check | #21187 only | `dreamco-safe-formatter.yml`: ruff 0.17.8 + black 25.11.0 `--check` on changed `.py` only. **Mechanical:** dispatch that workflow (`workflow_dispatch`, pr_number=21187, from main) — its `format-fix` job formats the PR branch itself. Zero agent tokens | Owner/Claude dispatch |
| documentation-catalog | #21188 only | Adding any `.md` triggers it; committed catalog snapshots don't include the new file until generators run (R1). Fix = run `scripts/build_markdown_knowledge_base.py`, `tools/refresh_markdown_requirements_audit.py`, `tools/build_documentation_catalog.py`, commit generated snapshots — Lane F, never hand-edit | Script (F) |

Key pattern: **3 of 7 distinct failures (Workers, CPU audit, certify) fail on a docs-only
PR too** — they are main-branch debts, not defects in Claude's build. Fixing them once on
main clears them everywhere; no agent should chase them per-PR.

### What Muse did / did not do in this pass

- Did: re-verified tallies, deduped roots from workflow definitions + bot comments,
  updated this plan. Check-run **logs/output summaries are not exposed** via the connector,
  so per-job error text is unverified — lane owners read their own job log first (one log each).
- Did not: run repo formatters/generators locally (repo content failed an execution-risk
  check in Muse's environment; also generated-catalog commits conflict across open PRs —
  Lane F runs once, last, per §5), touch #21187's branch, merge anything, or weaken any gate.

### Final paste-ready lane prompts

```text
LANE A — Claude (gates/certify/RLS): Read docs/FAILURE_TRIAGE_1800.md §9 only. Own:
code-trust-gate, full-system-certification, frontier-claim-trust-gate failures + RLS test
from #20020. First dispatch DreamCo Safe Formatter (workflow_dispatch, pr_number=21187)
to clear format-check mechanically. Then merge main into #21187 (post-#21186), run
tools/settle_generated_catalogs.sh ONCE, push, and read only the trusted-code + certify
job logs. Fix roots, never weaken gates. STOP if a failure is outside gates/catalogs.
Done when: trusted-code + certify green on #21187 exact head; claim-gates debt on main
has its own PR. Report counts before/after. Do not do other lanes' work.
```

```text
LANE B — Codex (CPU audit + clock pattern): Read docs/FAILURE_TRIAGE_1800.md §9 only.
Own: buddy-daily-audit.yml "CPU contract and integrity audit" (scripts/buddy_daily_audit.py)
— it fails on docs-only PRs, so fix on main, not per-PR. Read that one job log, fix the
root, targeted tests only. Then grep tests for real-clock vs fixed-deadline comparisons
(R2) and codemod the pattern. STOP if scope exceeds audit script + clock tests.
Done when: CPU audit job green on your PR; clock tests pass with date faked ±30 days.
```

```text
LANE C — Antigravity (dependencies): Read docs/FAILURE_TRIAGE_1800.md §9 + #21185 task 1.9.
Own: requirements*.txt, requirements/, CI install steps. One documented install command
that makes fresh-env `pytest --collect-only` report 0 import errors (FastAPI etc.).
Do not fix test logic. STOP if a dependency needs a version decision from the owner.
Done when: collect-only clean in fresh env, command documented in PR body.
```

```text
LANE D — Grok (Workers Builds / site size): Read docs/FAILURE_TRIAGE_1800.md §9 only.
Own: website/ assets + Workers config. Workers Builds fails/skips on every PR incl.
docs-only; site was 51.71/52 MiB. Get site ≤50 MiB with headroom, confirm Cloudflare
build settings, report size before/after. STOP if the block is account/billing-side —
report evidence instead of changing code. Done when: Workers Builds green on a PR.
```

```text
LANE E — Muse (integration/review): Own docs/plans + merge order only. Verify each
lane PR's exact-head gates, reviewer ≠ author, no batch/draft merges. Lane F catalog
settle runs once after A–D merge. Full suite once at integration via CI; report final
failure total vs the local ~1,800. STOP and re-plan with owner if Step 0 counts show
failures are not concentrated in the §9 roots.
```

> **Update, 2026-12-31 02:00 CST:** #21191 has merged and carries the CPU audit, site size and trusted-code
> fixes. The table below is the state before that merge. The failing `certify` unit test came from
> database connections that `buddy/datasets/hub.py` never closed.

## 10. Lane execution results — 2026-12-31 ~01:51 CST

Owner approved fixing all remaining failures in parallel lanes. Open PRs: **28 (16 draft)**.
A new mega-PR **#21191** ("merge 12 open pull requests with fixes", 1,138 files) appeared
mid-execution and already rebuilt generated artifacts; several roots are stale-base drift
that clears when it lands. Nothing below was merged by Muse; no gates weakened.

| Root | Outcome | Evidence / next step |
|---|---|---|
| format-check (#21187) | **Fix PR #21192** → `claude/metamuse-runtime-build` | Root was ruff lint (UP017/I001/FURB162), not formatting; formatter workflow dispatch would have failed on the unsafe-fix error. Pinned ruff/black clean locally on all 9 changed .py files. Exact-head format-check queued at report time; Workers failure there is pre-existing. |
| CPU contract audit | **Fix written + tested, push blocked** | Root: workflow installs `./media_studio[media,api]` but tests import `jwt` (only in `server` extra) → collection `ModuleNotFoundError` on every PR. Patch + regression test pass sandboxed. Push denied: Muse GitHub App lacks **Workflows** permission (403). Owner: grant Workflows read/write, or have Claude/Codex apply the patch to branch `fix/cpu-contract-audit`. |
| Workers Builds | **Owner/Cloudflare-dashboard action** | Build never runs: identical start/finish second on #21186/#21187/#21188 and since 2026-11-26 (#18629); bot says "Deployment skipped". Site size is under the internal cap — not the cause. Owner: read Cloudflare build log, check preview-build branch control, build API token, billing/minutes. |
| supply-chain | **Owner decision/credential action** | Gitleaks full-history gate: 283 historical findings (#19035), incl. never-reviewable credential rules (private-key/AWS). No code fix can clear history without weakening the gate. Owner: rotate/revoke live credentials, history remediation, provision Ed25519 owner key (`DREAMCO_GITLEAKS_OWNER_PUBLIC_KEYS`), sign reviews for non-secret findings. Fails closed on every PR until then. |
| trusted-code | **Fixed in #21191** (success on its exact head) | #21187 failure is stale-base drift; merge main into #21187 after #21191 lands, settle once. |
| documentation-catalog (#21188) | **Settle after #21191** | Settle script arrives via #21187 and needs full tree + per-layer commits; running it now conflicts with #21191. After #21191 merges: merge main into #21188, run settle once. |
| certify | **Still failing, incl. on #21191** | Not pure catalog drift — large operational-certification suite; job log not exposed via connector. #21191 author lane must read that one log. |
| Claim surfaces four gates | **Downstream** | Hard-fails until all four gates green; clears last, no config fix without weakening. |

Also failing on #21191 exact head at last read: CodeQL, triage, audit, Workers Builds;
supply-chain pending. #21187 is `dirty` (conflicts with current main) with 6 failing
checks; #21188 remains draft with 4 failing checks, all proven main-debt or
settle-after-#21191, so it stays draft until the settle re-run.

Sequence from here: (1) merge #21192 into #21187; (2) owner grants Workflows permission
or Claude applies CPU-audit patch; (3) #21191 author fixes certify/CodeQL/triage/audit
from job logs; (4) after #21191 merges, merge main into #21187/#21188 + settle once;
(5) owner Cloudflare + gitleaks actions in parallel — those two checks cannot go green
from code alone.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
