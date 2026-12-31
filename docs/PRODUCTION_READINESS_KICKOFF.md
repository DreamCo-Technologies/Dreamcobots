# Production-readiness kickoff results

**Checked:** 2026-12-31 (UTC) by Grok, against main `0c0318a10fcf6d9441a19b00cd1cfdb44c279343`.
**Plan:** [PRODUCTION_READINESS_PLAN.md](PRODUCTION_READINESS_PLAN.md).

This is a dated snapshot. It records what was checked and what is still open. It does not certify anything as production ready.

## Where each task stands

| Task | State | Notes |
|---|---|---|
| 0.1 Batch overlap review | Done | Tables below, also posted on #21174 and #21175. |
| 0.2 Re-issue unique work | Not started | One PR per unique item in the tables below. |
| 0.3 Draft triage | List only | Owners still need to decide. |
| 0.4 Team rules in `AGENTS.md` | Done in this change | Review by Muse is still outstanding. |
| 0.5 Merge freeze | Owner decision | Not adopted. |
| 1.1 Re-verify F1–F7 | Done | Also posted on #20020. |
| 1.2, 1.3, 1.5, 1.6, 1.7 | No fix needed now | Their checks pass on `0c0318a`. |
| 1.4 Certification | Blocked on live services | See F1. |
| 1.8 Workflow fan-out | Audit only | No workflow was changed or removed. |
| 1.9 Dependency audit | Audit only | Layout proposed below. No clean-environment installs were run. |
| 1.10 and Phases 2–5 | Started | 3.8 was built in #21184. See [Build progress](#build-progress) for 2.1 and 3.5. |

## Task 1.1: findings F1–F7

| # | Finding | Status on `0c0318a` | Evidence |
|---|---|---|---|
| F1 | Full System Certification | **Still failing, cause changed.** Every step passes except the final enforcement. The receipt now exists and says `core_certified_external_connection_gaps` with `core_operational_certified=true` and no release blockers. `config/runtime-connection-evidence.json` holds no probe receipts. | [52888261797](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52888261797) |
| F2 | PostgreSQL tenant isolation | **Passing.** Job `conversation-owner-isolation` (163733703734) succeeded. | [52888261566](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52888261566) |
| F3 | Code Trust Gate | **Passing.** The step "Verify changed executable code has test evidence" succeeded. | [52888261720](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52888261720) |
| F4 | Docs catalog | **Passing** on main. Any PR that adds Markdown still fails here until its author reruns the generators. | [52888261786](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52888261786) |
| F5 | Vibe / Reverse Engineering CI | **Passing.** | [52888261578](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52888261578) |
| F6 | Complaint intake | **Passing; the missing file is superseded.** The repair job now lives in `buddy-ci-safe-repair.yml` as `buddy-complaint-repair-approval`. The last failure, on `dcfe03a5`, was GitHub HTTP 403 quota ([52821176086](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52821176086)), which belongs with F7. | [52894485115](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52894485115) |
| F7 | Workflow fan-out | **Still open.** 337 workflow files, up from 323. In roughly the first hour on this commit, 410 runs were recorded: 54 from pushes, 259 from `workflow_run`, 54 from `issue_comment`, 33 from `check_suite`. | Actions API, filtered by head SHA |

The core runtime now certifies. What remains for F1 is live evidence: `config/runtime-connection-evidence.json` accepts only committed probe receipts from real sandbox or production services. Separating core smoke from external readiness, as task 1.4 suggests, has in effect happened inside the receipt. The workflow still fails on purpose until the external connections are proven.

Full System Certification also runs on a pull request only when certain paths change. For most website and documentation PRs there is no exact-head certification run at all, so the plan's merge rule cannot be met literally.

A newer failure: "CPU contract and integrity audit" stops while collecting `media_studio/tests` ([52893477589](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/52893477589)). Draft PR #21181 proposes the fix.

## Task 0.1: overlapping batch PRs

### Overlap review of #21174 against main `0c0318a` (readiness plan task 0.1)

#21174 (head `9e0092c`) was built on `440ba81`, before #21172 merged. GitHub reports it as conflicting.

- 17 constituent PRs: 13 landed or with nothing new, 2 partly overlapping, 2 unique.
- 103 changed files, 43 of them generated. Of the other 60: 5 already match main, 7 were also changed differently by #21172, and 48 touch files #21172 did not change.

| PR | Result | Also in | New files | Files #21172 changed differently | What the batch says it adds | Recommendation |
|---|---|---|---|---|---|---|
| #21169 | Unique | – | 11 | 0 | Real Estate and Industries pages with calculators, and a phone menu | Finish the original PR on its own. |
| #21170 | Unique | – | 3 | 0 | Browser check of every page at desktop and phone size | Re-issue as one PR from current main. |
| #20138 | Landed via #21172 | #21175 | 0 | 3 | Offline contract comparison tool; redaction of AWS keys, bearer headers and fine-grained GitHub tokens | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20142 | Partly overlapping | #21175 | 3 | 5 | Migration for the `bot_profiles` and `alert_rules` tables; GitHub rate-limit retry helper (not wired in yet) | One small PR for `scripts/github_api_retry.py` and its test; the migration already landed via #20131. |
| #20140 | Landed via #21172 | #21175 | 0 | 2 | Tests for local chat timeout and cancellation, the model quality floor, and Gmail sign-in | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20141 | Landed via #21172 | #21175 | 0 | 3 | Redacted failure details in benchmark results | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20144 | Partly overlapping | #21175 | 0 | 4 | Redacted failure details in benchmark results | Compare with #20141 on main; re-issue only what is missing. |
| #21102 | Landed via #21172 | – | 0 | 0 | gradio 6.34.0 | Nothing to re-issue. |
| #13176 | Landed via #21172 | – | 0 | 1 | One test mapping | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20782 | Landed via #21172 | – | 0 | 0 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Nothing to re-issue. |
| #20131 | Landed via #21172 | – | 0 | 5 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20113 | Landed via #21172 | #21175 | 0 | 3 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Nothing to re-issue. Compare leftover edits only if wanted. |
| #19660 | Landed via #21172 | #21175 | 0 | 1 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Nothing to re-issue. Compare leftover edits only if wanted. |
| #19518 | Landed via #21172 | – | 0 | 1 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Nothing to re-issue. Compare leftover edits only if wanted. |
| #19437 | Nothing new (per batch author) | – | 0 | 1 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Owner confirms, then closes the original. |
| #19102 | Landed via #21172 | – | 0 | 1 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Nothing to re-issue. Compare leftover edits only if wanted. |
| #19098 | Landed via #21172 | #21175 | 0 | 1 | Nothing new. The work was already on `main` in a newer form, so the current files were kept | Nothing to re-issue. Compare leftover edits only if wanted. |

Several originals were stacked on each other, so one file can count under more than one PR. "Changed differently" marks a likely conflict; it is not a trial merge.

**Files #21172 changed differently:** `config/change-impact-test-policy.json`, `reverse_engineer/parsers/api.py`, `reverse_engineer/policy_gate.py`, `tests/buddy-model-route-gate.test.ts`, `tests/test_buddy_platform_schema_migration.py`, `tests/test_system_speed_accuracy_benchmarks.py`, `tools/run_system_speed_accuracy_benchmarks.py`

**Files added or changed only by the batch itself (23):** `config/implementation-quality-allowlist.json`, `tests/pages-published-data.test.mjs`, `tests/test_reverse_engineer_redaction.py`, `website/branch-health.html`, `website/buddy-live-demos.html`, `website/buddy-open-core.html`, `website/data/buddy-learning-os-connections.json`, `website/data/source-copies/500-model-registry.json`, `website/data/source-copies/buddy-bootcamp-curriculum-v1.json`, `website/data/source-copies/client_model_catalog.json`, `website/data/source-copies/packages.json`, `website/data/source-copies/pretrained-model-catalog.json`, and 11 more. Most are the phone-layout and published-data fixes, which deserve their own PR.

**Recommendation:** do not merge this batch. Re-issue each unique item as its own PR from current main, carrying over the fixes the batch author made. Close this PR once those exist. I have not closed anything.

### Overlap review of #21175 against main `0c0318a` (readiness plan task 0.1)

#21175 (head `0073b69`) was built on `440ba81`, before #21172 merged. GitHub reports it as conflicting.

- 15 constituent PRs: 6 landed or with nothing new, 2 partly overlapping, 7 unique.
- 150 changed files, 34 of them generated. Of the other 116: 3 already match main, 10 were also changed differently by #21172, and 103 touch files #21172 did not change.

| PR | Result | Also in | New files | Files #21172 changed differently | What the batch says it adds | Recommendation |
|---|---|---|---|---|---|---|
| #20127 | Unique | – | 25 | 3 | Readiness registry, recovery inventory and queue, branch audit, branch cleanup (dry run by default) | Re-issue as one PR from current main. |
| #20126 | Unique | – | 7 | 3 | Branch recovery inventory, executor and ledger | Re-issue as one PR from current main. |
| #20116 | Unique | – | 6 | 6 | Failure receipts, shared failure signatures, local component learning | Re-issue as one PR from current main. |
| #20115 | Unique | – | 2 | 6 | Cross-device readiness gates and a web-app contract test | Re-issue as one PR from current main. |
| #20114 | Unique | – | 12 | 7 | Local opportunity catalog, feeds and sources, hardened Google discovery | Re-issue as one PR from current main. |
| #5123 | Unique | – | 22 | 0 | Capability questionnaire, planner, route selector and fleet discovery | Re-issue as one PR from current main. |
| #20142 | Partly overlapping | #21174 | 3 | 6 | Bounded GitHub retry helper with token redaction, and parser type checks. Its migration was already in #20116 | One small PR for `scripts/github_api_retry.py` and its test; the migration already landed via #20131. |
| #20138 | Landed via #21172 | #21174 | 0 | 6 | Offline contract comparison for code you own or that is openly licensed | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20137 | Unique | – | 12 | 7 | Game Companion page, game adapters, and opt-in local compute benchmarks on the Actions page | Re-issue as one PR from current main. |
| #20144 | Partly overlapping | #21174 | 0 | 6 | Shorter caller timeouts for local chat, redacted failure diagnostics, and abort tests | Compare with #20141 on main; re-issue only what is missing. |
| #20141 | Landed via #21172 | #21174 | 0 | 5 | Shorter caller timeouts for local chat, redacted failure diagnostics, and abort tests | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20140 | Landed via #21172 | #21174 | 0 | 4 | Shorter caller timeouts for local chat, redacted failure diagnostics, and abort tests | Nothing to re-issue. Compare leftover edits only if wanted. |
| #20113 | Landed via #21172 | #21174 | 0 | 4 | **No files change.** `main` already covers the core of each: stricter checkout checks, the knowledge-base generator, and conversation row-level security | Nothing to re-issue. Compare leftover edits only if wanted. |
| #19660 | Landed via #21172 | #21174 | 0 | 1 | **No files change.** `main` already covers the core of each: stricter checkout checks, the knowledge-base generator, and conversation row-level security | Nothing to re-issue. Compare leftover edits only if wanted. |
| #19098 | Landed via #21172 | #21174 | 0 | 2 | **No files change.** `main` already covers the core of each: stricter checkout checks, the knowledge-base generator, and conversation row-level security | Nothing to re-issue. Compare leftover edits only if wanted. |

Several originals were stacked on each other, so one file can count under more than one PR. "Changed differently" marks a likely conflict; it is not a trial merge.

**Files #21172 changed differently:** `config/change-impact-test-policy.json`, `reverse_engineer/contract_gap.py`, `reverse_engineer/parsers/api.py`, `reverse_engineer/policy_gate.py`, `tests/buddy-local-chat-adapter.test.ts`, `tests/buddy-model-route-gate.test.ts`, `tests/conversation-owner-isolation.test.mjs`, `tests/test_system_speed_accuracy_benchmarks.py`, `tools/run_system_speed_accuracy_benchmarks.py`, `website/buddy.html`

**Files added or changed only by the batch itself (2):** `config/implementation-quality-allowlist.json`, `website/data/master-directive-status.json`.

**Recommendation:** do not merge this batch. Re-issue each unique item as its own PR from current main, carrying over the fixes the batch author made. Close this PR once those exist. I have not closed anything.

## Task 0.3: open drafts

33 of 54 open PRs are drafts. 25 have merge conflicts and 20 have no owner that can be inferred from the branch name. Decisions are suggestions only.

| PR | Opened | Mergeable | Likely owner (from branch) | Suggested decision | Title |
|---|---|---|---|---|---|
| #21185 | 2026-12-31 | yes | Grok (handed over by owner) | Finish now | docs: production-readiness plan for entire repository (draft) — execut |
| #21184 | 2026-12-31 | yes | Grok (handed over by owner) | Finish now | docs: Agent Warehouse spec (draft) — Claude to build |
| #21183 | 2026-12-31 | yes | ChatGPT / Codex | Finish | fix(ci): publish issue catalog JSON as artifact instead of Git blob |
| #21182 | 2026-12-31 | yes | ChatGPT / Codex | Finish | fix(ci): skip non-PR upstream events in Buddy read-only PR triage |
| #21181 | 2026-12-31 | yes | ChatGPT / Codex | Finish | fix(ci): install Media Studio server test dependencies in daily audit |
| #21180 | 2026-12-31 | yes | ChatGPT / Codex | Finish | feat(dreamlegal): add offline case discovery with evidence and uncerta |
| #21178 | 2026-12-31 | no | Unassigned | Rebase or close | fix(ci): recover late merged PR events and paginate exact-head checks |
| #21177 | 2026-12-31 | no | Unassigned | Rebase or close | fix(docs): resolve parent-relative Markdown test evidence safely |
| #21173 | 2026-12-31 | yes | Claude | Finish | Buddy's own reverse engineering, app builder, media studio, game maker |
| #21170 | 2026-12-30 | no | ChatGPT / Codex | Re-issue alone from #21174 | test(pages): verify every source page at desktop/mobile sizes and gate |
| #21169 | 2026-12-30 | yes | Claude | Finish alone | Add Real Estate and Industries pages with calculators, and a phone men |
| #20793 | 2026-12-27 | no | Unassigned | Rebase or close | fix(cache): remediate cryptography dependency advisories |
| #20784 | 2026-12-27 | no | Unassigned | Rebase or close | feat(cache): add tenant-isolated SQLite semantic response cache |
| #20774 | 2026-12-27 | no | Unassigned | Rebase or close | fix(ci): consolidate main triage, generated repair, and shared gate re |
| #20144 | 2026-12-22 | no | Unassigned | Check against #21172; re-issue only what is missing | test(security): remove scanner-like literals from synthetic fixtures |
| #20142 | 2026-12-22 | no | Unassigned | Check against #21172; re-issue only what is missing | feat(db): add idempotent Buddy platform profile and alert migrations |
| #20137 | 2026-12-22 | no | Unassigned | Re-issue alone from #21175 | feat(buddy): isolate Xbox game companion and authorized Actions consol |
| #20135 | 2026-12-22 | no | Unassigned | Rebase or close | chore(recovery): staging branch for extracted game and CI work — do no |
| #20134 | 2026-12-22 | no | Unassigned | Rebase or close | architecture: resolve approved 54.342M MasterBot specification |
| #20133 | 2026-12-22 | no | Unassigned | Rebase or close | chore(recovery): staging branch for extracted CI repairs — do not merg |
| #20127 | 2026-12-22 | no | Unassigned | Re-issue alone from #21175 | feat(registry): add repository readiness and recovery control plane |
| #20126 | 2026-12-22 | no | Unassigned | Re-issue alone from #21175 | feat(branch-recovery): inventory and isolate stale branch recovery |
| #20116 | 2026-12-21 | no | Unassigned | Re-issue alone from #21175 | feat(learning): cluster shared PR failure signatures for Buddy |
| #20115 | 2026-12-21 | no | Unassigned | Re-issue alone from #21175 | docs(buddy): establish cross-device production readiness gates |
| #20057 | 2026-12-21 | no | Unassigned | Rebase or close | Record approved 54,342,144-parameter MasterBot architecture |
| #19437 | 2026-12-14 | no | Unassigned | Close if owner confirms nothing is new | feat(foundry): enforce 120 independent 54M training targets |
| #19243 | 2026-12-08 | no | ChatGPT / Codex | Rebase or close | Enforce 120 independent model targets and repair production closure ga |
| #19099 | 2026-12-03 | no | Unassigned | Rebase or close | feat(bootcamp): add 20 platform profiles and robotics curriculum gates |
| #19005 | 2026-12-02 | no | Unassigned | Rebase or close | Enforce full-weight 54M training jobs for all 65 divisions |
| #14014 | 2026-10-11 | no | ChatGPT / Codex | Close, or re-issue the part still wanted | Consolidate Buddy runtime, training workbench and fail-closed evidence |
| #13901 | 2026-10-09 | no | ChatGPT / Codex | Close, or re-issue the part still wanted | Add human-reviewed capability evaluation and approval console |
| #13889 | 2026-10-08 | no | ChatGPT / Codex | Close, or re-issue the part still wanted | Connect existing bots to the proposal registry and add bounded fleet v |
| #13195 | 2026-10-03 | no | Unassigned | Close, or re-issue the part still wanted | security(api): require auth on /api with small public allowlist (DRAFT |

## Tasks 1.8 and 1.9: dependency and workflow inventory

Rerun with `python3 tools/audit_readiness_inventory.py` (add `--json` for full lists). Tests: `python3 -m unittest tests.test_audit_readiness_inventory`.

### Python dependency manifests

17 manifests declare 108 requirements for 50 packages: 22 exact pins, 83 bounded ranges, 1 minimum-only, 2 unpinned.

| Manifest | Reqs | Exact | Bounded | Min only | Unpinned | Workflows naming it |
|---|---|---|---|---|---|---|
| `requirements-buddy-gpt.txt` | 1 | 1 | 0 | 0 | 0 | 1 |
| `requirements-buddy-learning.txt` | 8 | 1 | 7 | 0 | 0 | 7 |
| `requirements-buddy-os.txt` | 7 | 0 | 7 | 0 | 0 | 4 |
| `requirements-cache-optional.txt` | 7 | 0 | 7 | 0 | 0 | 0 |
| `requirements-ci-tools.txt` | 7 | 2 | 5 | 0 | 0 | 5 |
| `requirements-foundry-training.txt` | 5 | 0 | 5 | 0 | 0 | 0 |
| `requirements-foundry.txt` | 5 | 0 | 5 | 0 | 0 | 0 |
| `requirements-hf-learning.txt` | 11 | 11 | 0 | 0 | 0 | 0 |
| `requirements-media.txt` | 28 | 0 | 27 | 1 | 0 | 1 |
| `requirements-pgvector-test.txt` | 2 | 0 | 2 | 0 | 0 | 0 |
| `requirements-reverse-engineer.txt` | 6 | 2 | 4 | 0 | 0 | 5 |
| `requirements-tools.txt` | 4 | 0 | 2 | 0 | 2 | 0 |
| `requirements-training-college.txt` | 1 | 1 | 0 | 0 | 0 | 3 |
| `requirements-vibe-studio.txt` | 7 | 0 | 7 | 0 | 0 | 1 |
| `requirements-world-hub.txt` | 5 | 0 | 5 | 0 | 0 | 1 |
| `requirements/ci-model-foundry.txt` | 3 | 3 | 0 | 0 | 0 | 2 |
| `requirements/ci-public-radar.txt` | 1 | 1 | 0 | 0 | 0 | 1 |

- `requirements-foundry-training.txt` includes: `requirements-foundry.txt`
- `requirements-media.txt` lists twice: `soundfile`
- `requirements-media.txt` has no upper bound for: `chatterbox-tts>=0.1.1`
- `requirements-tools.txt` has no upper bound for: `pandas`, `snowballstemmer`
- `requirements-training-college.txt` pip option: `--extra-index-url https://download.pytorch.org/whl/cpu`

### Incompatible version ranges

| Package | One side | Incompatible with | Installed together in one command by |
|---|---|---|---|
| cryptography | `requirements/ci-model-foundry.txt` (`==51.0.1`) | `requirements-buddy-learning.txt` (`>=50.0.0,<51`), `requirements-buddy-os.txt` (`>=50.0.0,<51`), `requirements-cache-optional.txt` (`>=50.0.0,<51`), `requirements-ci-tools.txt` (`>=50.0.0,<51`), `requirements-foundry.txt` (`>=50.0.0,<51`), `requirements-media.txt` (`>=50.0.0,<51`), `requirements-tools.txt` (`>=50.0.0,<51`), `requirements-vibe-studio.txt` (`>=50.0.0,<51`), `requirements-world-hub.txt` (`>=50.0.0,<51`) | none found |
| datasets | `requirements-hf-learning.txt` (`==5.2.0`) | `requirements-foundry-training.txt` (`>=3,<5`) | none found |
| huggingface-hub | `requirements-media.txt` (`>=0.24,<1`) | `requirements-hf-learning.txt` (`==2.8.0`) | none found |
| pyyaml | `requirements/ci-model-foundry.txt` (`==6.0.4`) | `requirements-hf-learning.txt` (`==6.0.2`) | none found |
| transformers | `requirements-hf-learning.txt` (`==5.25.0`) | `requirements-foundry.txt` (`>=4.50,<5`) | none found |
| transformers | `requirements-media.txt` (`>=4.44,<5`) | `requirements-hf-learning.txt` (`==5.25.0`) | none found |

### Unguarded installs of manifests that do not exist

- `stages/05_model_foundry/requirements-foundry-training.txt`: `foundry_fast_train.yml`

### Packages declared in more than one manifest (21)

| Package | Manifests | Declared ranges |
|---|---|---|
| cryptography | 10 | `==51.0.1`, `>=50.0.0,<51` |
| fastapi | 6 | `>=0.115,<1`, `>=0.115,<1.0`, `>=0.115.0,<1` |
| pytest | 6 | `>=8,<10`, `>=8.3,<9` |
| torch | 6 | `==2.13.0`, `==2.13.0+cpu`, `>=2.13.0,<3`, `>=2.4,<3` |
| numpy | 5 | `==2.5.5`, `>=1.26,<3` |
| pydantic | 5 | `>=2.7,<3`, `>=2.8,<3`, `>=2.8,<3.0` |
| pyyaml | 5 | `==6.0.2`, `==6.0.4`, `>=6,<7`, `>=6.0.2,<7` |
| httpx | 4 | `>=0.27,<1`, `>=0.27,<1.0` |
| jsonschema | 4 | `==4.26.0`, `>=4.22,<5`, `>=4.25,<5` |
| safetensors | 3 | `==0.8.0`, `>=0.4,<1` |
| transformers | 3 | `==5.25.0`, `>=4.44,<5`, `>=4.50,<5` |
| uvicorn | 3 | `>=0.30,<1`, `>=0.30,<1.0`, `>=0.30.0,<1` |
| accelerate | 2 | `==1.15.0`, `>=0.33,<2` |
| datasets | 2 | `==5.2.0`, `>=3,<5` |
| huggingface-hub | 2 | `==2.8.0`, `>=0.24,<1` |
| peft | 2 | `==0.21.0`, `>=0.13,<1` |
| python-multipart | 2 | `>=0.0.20,<1`, `>=0.0.9,<1.0` |
| scipy | 2 | `>=1.11,<2` |
| starlette | 2 | `>=0.40,<2` |
| tokenizers | 2 | `==0.23.3`, `>=0.21,<1` |
| trl | 2 | `==0.21.0`, `>=0.12,<1` |

### Workflow triggers

337 workflow files.

| Trigger | Workflows |
|---|---|
| `workflow_dispatch` | 284 |
| `pull_request` | 232 |
| `push` | 163 |
| `schedule` | 110 |
| `workflow_run` | 12 |
| `workflow_call` | 4 |
| `issues` | 3 |
| `issue_comment` | 2 |
| `check_suite` | 1 |

- No `concurrency` setting: 110
- Run on pull requests with no path filter: 17
- Top-level write permission: 33
- Unreadable workflow files: 0
- Schedules shared by several workflows: 13
  - `17 */6 * * *`: 7 workflows
  - `17 * * * *`: 5 workflows
  - `*/30 * * * *`: 3 workflows
  - `*/5 * * * *`: 3 workflows
  - `0 3 * * *`: 3 workflows
- Upstream workflows that start the most `workflow_run` followers:
  - Repository Test Matrix: 5
  - Code Trust Gate: 4
  - DreamCo Core Health: 4
  - Fleet runtime truth: 4
  - Actions Health: 3
  - Benchmark Training Queue: 3
  - Buddy Bootcamp Curriculum: 3
  - CodeQL Security Scan: 3

### What the inventory means

- **Dependencies.** No single workflow command installs two conflicting manifests, so nothing is broken in CI today. Installing everything into one environment would fail.
- **Missing manifest.** `foundry_fast_train.yml` installs `stages/05_model_foundry/requirements-foundry-training.txt` when the backend is `transformers`, and that file does not exist. A root `requirements-foundry-training.txt` does. The owner of that workflow should confirm which was meant.
- **Manifests no workflow names.** Six manifests are not referenced by any workflow. `requirements-cache-optional.txt` is referenced from code and tests. Check the rest before keeping them.
- **Fan-out.** Only 12 workflows listen for `workflow_run`, yet they produced most of the runs. Consolidation should start with those 12 and with the 17 workflows that run on every pull request. The existing drafts #21182, #21178, and #20774 touch this area.

### Proposed dependency layout (task 1.9 follow-up)

1. Keep separate environments instead of forcing one install. Add a root `pyproject.toml` with one optional group per runtime: `core`, `server`, `ci`, `training-legacy`, `training-hf`, `media`.
2. Decide one `cryptography` major version. Nine manifests cap it below 51 while `requirements/ci-model-foundry.txt` pins 51.0.1. Open draft #20793 concerns this package.
3. Keep the Transformers 4 and Transformers 5 stacks as declared, incompatible groups.
4. Lock each group, bound `pandas`, `snowballstemmer`, and `chatterbox-tts`, and drop the repeated `soundfile` line.
5. Leave the old files in place as thin includes until every workflow has moved, and prove each group with a clean install in CI.

## Build progress

Added 2026-12-31 by Claude. "Repository-tested" means the tests pass. It does not mean the feature runs in the live app.

| Task | What now exists | Label | Still needed |
|---|---|---|---|
| 2.1 Reasoning engine | `buddy/reasoning/local_executor.py`: 21 of the 100 strategies solve and check real problems offline, at no cost | Repository-tested | The other 79 need a model or a sensor plus an independent checker. Connect the executor to the Buddy server. |
| 3.5 Signed updates | `buddy/updates/`: Ed25519 checks, key rotation and revocation, offline bundles, staged install, health check, automatic rollback | Repository-tested | The owner creates the real signing key and keeps it offline. Then each app needs its public key, a download step, and a settings screen. |
| Buddy ships its own changes | `buddy/builder/verified_change.py`: tests a commit in a private copy, asks a person, then pushes that exact commit to a `buddy/` branch | Repository-tested | `BUDDY_HEALER_TOKEN` is still missing for the scheduled repair workflow. |

Suggested build order: 1.9 dependency groups, 1.10 sandbox for pull request tests, 2.5 leftover stubs, 3.6 portable vault, 3.4 contribution publisher, then 3.7 test-mode payments.

Code alone cannot finish 2.3, 3.1, 3.2, or 4.2, which need approved training data and computing time. It also cannot finish 1.4 or 4.4, which need the owner's live test accounts.
