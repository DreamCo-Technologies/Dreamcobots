# DreamCo / Buddy — Next Chat Handoff

Purpose: Resume this exact engineering session without repeating broad discovery. Read this file first, then BUDDY_ENGINEERING_INDEX.md. GitHub's current branch, PR, and checks are authoritative if they differ from this snapshot.

## Canonical project identity

- Organization: DreamCo-Technologies
- Central source of truth: DreamCo-Technologies/Dreamcobots
- Current main SHA (verified 2026-12-16): `e12c264373db2556657d5a24e0b2288d1a963a18`
- Organization repository count (live search): 19 (public + private visible to token)
- Related issue / legal and security gates: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19472
- Portfolio closure ledger: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19454
- Local session tracker: artifacts/dreamco-engineering/MASTER_ENGINEERING_TRACKER.md (session workspace)

## Live state refresh — 2026-12-16 (this session)

- PR #19571 (daily distillation PYTHONPATH + dependency gating) is **merged**. Head was `476dff840a8104fdfca602d943cd72425b3f7d04`. The workflow on main now sets `PYTHONPATH: ${{ github.workspace }}` and gates source-scan / bootcamp-intake / daily-learning-cycle on prior stage success.
- Do not treat #19571 as open or draft.
- Current highest-priority open PRs (fetch exact-head checks before any claim):
  - #19581 — fix(certification): separate core runtime smoke from external readiness (P0)
  - #19580 — fix(foundry): align 65-lane tokenizer and exam contracts (P0)
  - #19582 — Add Buddy complaint intake and governed self-healing (draft; recent Gmail alerts show Sandbox Bootcamp / Failure Learning Regression / Fleet runtime truth failures on its branch)
  - #19583 — Reduce stale GitHub Actions validation queue
  - #19579 — Organize Markdown corpus into a governed knowledge base
  - #19578 — Add evidence-gated Buddy PR healer and repair distillation
  - #19575 — Upgrade Run All into an evidence-first DreamCo control plane
- Gmail failure sweep (required at start of daily run) was executed for `newer_than:3d` DreamCo/GitHub Actions traffic. Multiple unread failure notifications exist for branch `feat/buddy-complaint-self-healing` (PR #19582). Treat as CURRENT leads until exact-head logs confirm resolution or residual defect.

## Canonical architecture — preserve exactly

- 120 independent training targets total.
- 65 independent fully trainable MasterBot model records.
- 55 separate domain-model records; do not merge/collapse these into the 65.
- Every target has its own identity, curriculum, data lineage, artifacts, training/evaluation receipts, checkpoint, holdout, and mastery state.
- Full-weight target: exactly 45,038,208 parameters per model.
- Four daily measurement streams remain separate: study/learning, coding exercise, actual full-weight update, and image distillation.
- Preserve 65 divisions plus 55 separate domain targets and the approved mapping/crosswalk.
- Mastery levels G0–G6. Mastery requires repeated independently verified passes, unseen transfer, regression and safety passes, and fresh evidence.
- No private customer/tenant data enters shared model training without explicit scoped opt-in. Rights, licensing, privacy, and provenance gates remain fail-closed.

## What prior sessions added (already on main)

PR #19473 (merged) and follow-ups delivered creator rights / KMS adapter / commercial identity fixes / daily learning cycle builder / media provenance ledger extensions. PR #19571 delivered the import-path and stage-gating repairs for the daily distillation workflow.

Critical limitation remains: the daily cycle and package builders create durable queues and reports; they do **not** execute repository code, launch model training, grade live attempts, update weights, or award mastery. Zero attempts / zero grades / zero mastery until signed receipts arrive from an authorized isolated FleetExecutor / training runtime.

## Existing daily and hourly operating infrastructure

Read first:
1. BUDDY_ENGINEERING_INDEX.md
2. docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md
3. buddy/learning/continuous_learning_policy.md
4. buddy/bootcamp/daily_learning_cycle.py
5. tools/dreamco_portfolio_scan.py
6. .github/workflows/buddy-trusted-daily-distillation.yml (now has PYTHONPATH + stage gates)
7. .github/workflows/continuous-learning-runner.yml

## Release and safety gates — do not weaken

Keep both flags false:
- PUBLIC_CREATOR_ONBOARDING=false
- COMMERCIAL_LICENSING_ENABLED=false

Do not merge, deploy, change credentials, enable paid compute, or mutate production based solely on a green-looking PR label. Preserve the existing deployment-isolation safety hold.

## Immediate next actions — perform in this order

1. Fetch exact-head check runs and failed job logs for open PRs #19581, #19580, and #19582. Classify each failure CURRENT / RESOLVED / STALE / TRANSIENT / OWNER-BLOCKED.
2. For any confirmed CURRENT safe root cause on #19582 (complaint intake), implement the smallest repair on the existing feature branch or a focused follow-up branch; add regression tests; do not auto-merge.
3. Confirm Full System Certification behavior after #19581 lands: core smoke must pass when routes + DB are healthy even if Stripe secrets are absent; external connection evidence remains a separate required gate.
4. Confirm 65-lane foundry recipe validator and engineering mastery exam contracts after #19580 lands.
5. Continue Gmail-to-GitHub ledger for all new failure notifications; de-duplicate by repo + workflow + run ID + commit + job.
6. Keep the 120-target full-weight training path blocked until rights, datasets, holdouts, signed tickets, compute, and protected worker are present. Never substitute package generation or LoRA for the full-weight stream.
7. Update this handoff and the local MASTER_ENGINEERING_TRACKER at the end of every session with exact SHAs, what was implemented, what was tested, what remains blocked, and the next 10 actions.
8. Prefer continuing existing open PRs over opening duplicate work.
9. Never claim production readiness while any required evidence (including Stripe readiness if still required by policy, or FleetExecutor binding) is absent.
10. Preserve no-agent-merge / no-manual-deploy boundary.

## Efficient continuation rules

- Discover the live repository inventory each run; never hardcode a repository count.
- Use exact current SHA values for every check and claim.
- Reuse existing registries, evidence ledger, continuous-learning controller, scanners, task router, and daily workflows; do not create parallel duplicate systems.
- Every finding needs repository, source path/line or issue/run/PR, exact SHA where applicable, evidence, severity, category, and next action.
- Distinguish queued, attempted, passed, failed, blocked, graded, mastered, sandbox-verified, integration-tested, live-verified, and production-ready.
- Preserve partial artifacts on failure, but fail the overall gate closed.

## Owner security / design constraints (still binding)

See the full list in prior handoff revisions and issue #19472. In particular: no parallel rights/vault/commerce stores; KMS is an interface bridge only; feature flags guard every commercial path; FastAPI routes derive actor/tenant from authenticated session; evidence receipts use approved signing; keep creator onboarding and commercial licensing flags false.
