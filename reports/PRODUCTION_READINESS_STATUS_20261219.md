# Production readiness status — 2026-12-19

**Verdict: not production-certified.**

DreamCo’s own gates forbid calling the platform production-ready from documentation, catalogs, or merged PRs alone. This report states what is true on current `main` and what remains blocked.

## Current evidence (main)

| Signal | State |
|--------|--------|
| `governance/production-readiness-area-evidence.json` | **Empty** `areas: {}` — no contract area is VERIFIED |
| `reports/PRODUCTION_READINESS_REPORT.md` | Stale (2026-09-28); release_status `external_config_required`; 12 runtime doc/code checks pass |
| Live production API probe | Requires repo variable `DREAMCO_PRODUCTION_API_BASE_URL` + host secrets (DATABASE, Stripe, webhook, OpenAI flags) |
| Inventory / closure PRs | Draft work (e.g. #19243) explicitly: **not** trained weights, **not** live domain runtimes |
| Fleet / divisions | Profiles and registries exist; `production_ready` stays false until checklist + runtime evidence |

## What “production ready” means here (three layers)

1. **Profile / curriculum complete** — App_bots fields, bots markdown, curriculum contracts  
2. **Repository / CI green on current SHA** — build, tests, security, observability contracts  
3. **Runtime production** — deployed API health, configured secrets on host, smoke tests, rollback  

Layer 1–2 can advance in GitHub. Layer 3 **cannot** be finished from chat without your deployment host and secrets (never paste secrets here).

## Ordered path to certification

### P0 — Unblock truth on current main
1. Set non-secret `DREAMCO_PRODUCTION_API_BASE_URL` (HTTPS only) when an API is deployed.  
2. On the **deployment host only**, configure DATABASE_URL, Stripe live/webhook, optional OpenAI.  
3. Run `npm run production:readiness` and `npm run production:certification` on current SHA.  
4. Attach successful Actions run/check IDs into `governance/production-readiness-area-evidence.json` per area (path + sha + check_id).

### P1 — Repository closure (in-repo)
1. Land or close draft production-closure PRs with conflicts (e.g. #19243 is `dirty`).  
2. Merge 55-domain audit alignment (this branch records + older `chore/division-55-alignment-placement-batch1`).  
3. Apply placement batch 1 App_bots moves only with fleet regen + tests.  
4. Keep `python3 tools/production_readiness_gate.py --strict` fail-closed until evidence exists.

### P2 — Critical contract areas first
Fill evidence for (from contract): `security`, `deployment`, `observability`, `buddy_orchestration`, `benchmark_framework` before claiming broader fleet production.

### P3 — Do not claim
- All 55 divisions live  
- 120 models trained  
- Live Stripe/customer payments without host smoke tests  
- Static GitHub Pages as the API runtime  

## Branch hygiene

Hundreds of stale branches fail continuity checks because they lack files that **already exist on main** (`website/wiring.html`, `website/desks.css`, `.github/workflows/pages.yml`). Fix = rebase/merge from main or delete obsolete branches—not recreate files on main.

## Related files

- `docs/PRODUCTION_READINESS_MASTER_PLAN.md`  
- `docs/BOT_PRODUCTION_READINESS.md`  
- `config/production-readiness-contract.json`  
- `tools/production_readiness_gate.py`  
- `reports/DIVISION_55_ALIGNMENT.md`  
- `config/generated/placement-batch-1-approved.json`  

## Owner actions only you can complete

- Deploy API + set host secrets  
- Set `DREAMCO_PRODUCTION_API_BASE_URL`  
- Approve/merge draft closure PRs after green CI on final head  
- Decide Dream3D promotion vs GameTitan-adjacent  
- Approve App_bots placement moves for batch 1  
