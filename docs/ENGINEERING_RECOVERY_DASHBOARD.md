# DreamCo Engineering Recovery Dashboard

**Snapshot date:** 2026-12-19 (America/Chicago)
**Central repository:** DreamCo-Technologies/Dreamcobots
**Verified main SHA:** `37da7cf25f062afb3c1c66ea009c04d5f4e94593`
**Organization inventory:** 19 repositories (live search; do not hardcode)

This document is an evidence-backed status board. It is not a claim of full production readiness.

---

## A. WORKS (verified on current evidence)

- Canonical 120-target architecture documents and registries are present (65 MasterBots + 55 domain models remain separate identities).
- Daily trusted distillation workflow on main includes `PYTHONPATH` and stage gating (post-#19571 merge lineage).
- Multiple prior CI/contract repairs have landed on main (import-path gating, taxonomy fixtures, review_diff workbench, documentation catalog regeneration, transient-retry mainline scoping, complaint-test direct invocation on checked-in workflows).
- Cloudflare Workers build for dreamcobots reported success on recent PR heads.
- Large body of focused unit/contract tests exists across bootcamp, portfolio scan, evidence, and security modules.

## B. DOES NOT WORK / CURRENT FAILURES

- Open PR CI still reports failures (Gmail alerts 2026-12-19):
  - Buddy Daily Capability Audit on `feat/buddy-100-reasoning-engine-20261219` (PR #20008)
  - Fleet runtime truth partial failures on the same branch
  - Full System Certification failures on related fork `ireanjordan24/Dreamcobots-frontier-trust`
- Invalid `cache: false` on `actions/setup-python` remained on main in:
  - `.github/workflows/buddy-unified-autonomy-runtime.yml`
  - `.github/workflows/buddy-gmail-productivity.yml`
  Fixed in branch `fix/ci-setup-python-cache-false-batch-20261219` (exact head after fix: see PR).
- Full System Certification historically fails closed when Stripe secrets are absent in CI (`/api/ready` 503 / `application_ready=false`). External credentials remain an owner configuration dependency; do not fabricate secrets.

## C. NEEDS WORK

- Handoff file on main still contains stale Dec-16 PR references in places; needs continuous refresh each session.
- 120 full-weight training targets: registries and planners exist; **no verified weight updates / signed mastery receipts** for the fleet.
- Parameter-count architecture conflict noted in open work: 45,038,208 target vs topology that computes higher under repository formula — owner decision required before optimizer execution.
- FleetExecutor / authorized sandbox binding for actual exercise grading and training remains missing or incomplete.
- Many open feature PRs need exact-head green checks + human review before merge.

## D. READY FOR TESTING (repository / isolated)

- Focused CI contract repairs (this batch: setup-python cache).
- Planning-only learning queue and reasoning-strategy catalog PRs once their exact-head tests pass (they explicitly do not claim live training).

## E. READY FOR SANDBOXING

- Not yet claimed for the full application surface. Individual modules may be sandboxable after their PR checks pass; record exact SHA and test commands when promoting.

## F. PRODUCTION READY

- **None of the full platform.** Keep `PUBLIC_CREATOR_ONBOARDING=false` and `COMMERCIAL_LICENSING_ENABLED=false`.
- Production claims require: green exact-main certification with authorized secrets, security review, legal gates on issue #19472, and operational evidence.

## G. MERGED INTO MAIN (recent lineage; verify ancestry)

- Daily distillation import-path / gating (#19571 lineage).
- Creator rights / daily learning cycle foundations (#19473 lineage and successors).
- Documentation catalog regeneration and transient Actions retry safeguards (owner-reported).
- Complaint workflow now invokes tests via Node+tsx on checked-in main rather than a missing npm script (owner-reported).

Exact merge commits should be confirmed with `git log` / GitHub merge commits before citing in external reports.

## H. BLOCKED (owner or external)

| Blocker | Why | Next verification |
|--------|-----|-------------------|
| Stripe / billing secrets in CI | `/api/ready` and application_ready depend on config | Owner configures secrets in protected environment; re-run Full System Certification on main |
| Full-weight training compute + rights | No signed per-target tickets, cleared datasets, protected workers | Owner approves compute and data rights; implement FleetExecutor binding |
| Architecture parameter decision | 45M vs computed topology conflict | Owner records explicit architecture resolution |
| PR merge authorization | Branch protection / reviews | Human review + green required checks |
| Historical secret findings | Supply-chain full-history gate | Owner rotates real credentials; triage current-tree vs history (#19705 direction) |

## I. SECURITY

- Do not weaken gates to obtain green CI.
- Historical Gitleaks findings remain fail-closed until reviewed.
- No secrets written to this document.
- Least privilege: agents may open review branches/PRs; may not merge, deploy, or change production secrets.

## J. OVERALL COMMAND CENTER STATUS (transparent)

Denominators are approximate and must be refined with automated inventory:

| Layer | Verified | Denominator (approx) | Notes |
|-------|----------|----------------------|-------|
| Implemented (code present) | Partial | Large (multi-thousand files) | Presence ≠ working |
| Repository-tested (CI green on main for module) | Partial | All critical workflows | Many path-filtered workflows |
| Sandbox-verified | Low | Application surfaces | FleetExecutor binding incomplete |
| Production-ready | 0 | Full platform | Explicit |
| 120 training targets weight-trained | 0 | 120 | SPECIFIED_NOT_TRAINED |

**Do not collapse these into a single optimistic percentage.**

---

## Session actions (2026-12-19)

1. Verified main SHA `37da7cf25f062afb3c1c66ea009c04d5f4e94593`.
2. Enumerated open PRs including #20008, #20007, #20006, #19704, #19699, #19705.
3. Gmail sweep: current failures on reasoning-engine branch and related certification.
4. Root-cause batch: removed invalid `cache: false` from two mainline workflows; upgraded to checkout/setup-python v7; deduped path/test entries.
5. Branch: `fix/ci-setup-python-cache-false-batch-20261219`.

## Next batch priorities

1. Exact-head diagnosis of PR #20008 Daily Capability Audit failures.
2. Update PR #19704 / close as superseded if this batch fully covers it.
3. Advance #19699 (v2 private envelope decrypt) after exact-head checks.
4. Refresh `BUDDY_NEXT_CHAT_HANDOFF.md` to current SHA and open-PR list.
5. Continue failure-family classification without auto-merge.
