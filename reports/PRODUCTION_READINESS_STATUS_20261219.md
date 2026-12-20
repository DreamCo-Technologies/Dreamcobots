# Production readiness status — 2026-12-19

**Verdict: not production-certified.**

DreamCo’s own gates forbid calling the platform production-ready from documentation, catalogs, or merged PRs alone. This report states what is true on current `main` and what remains blocked.

## Current evidence (main)

| Signal | State |
|--------|--------|
| `governance/production-readiness-area-evidence.json` | **Empty** `areas: {}` — no contract area is VERIFIED |
| `reports/PRODUCTION_READINESS_REPORT.md` | Stale until regenerated on current SHA |
| Live production API probe | Requires repo variable `DREAMCO_PRODUCTION_API_BASE_URL` + host secrets |
| Fleet / divisions | Profiles exist; `production_ready` stays false until checklist + runtime evidence |

## Three layers

1. **Profile / curriculum complete** — App_bots fields, bots markdown, curriculum contracts  
2. **Repository / CI green on current SHA** — build, tests, security, observability  
3. **Runtime production** — deployed API health, host secrets, smoke tests, rollback  

Layer 3 cannot be finished without the deployment host. Never commit or paste secrets.

## Ordered path

### P0 — Host / external
1. Deploy API; set host secrets (DATABASE, Stripe, webhook, optional OpenAI).  
2. Set non-secret `DREAMCO_PRODUCTION_API_BASE_URL`.  
3. Run `npm run production:readiness` and `npm run production:certification` on current SHA.  
4. Attach successful Actions check IDs into `governance/production-readiness-area-evidence.json`.

### P1 — In-repo (this workstream)
1. 55-domain placement audit tool on main.  
2. Placement batch 1 staged in `config/generated/placement-batch--1-approved.json`.  
3. Keep production gate fail-closed until evidence exists.

### P2 — Critical areas first
`security`, `deployment`, `observability`, `buddy_orchestration`, `benchmark_framework`.

## Related

- `docs/PRODUCTION_READINESS_MASTER_PLAN.md`
- `tools/production_readiness_gate.py`
- `reports/DIVISION_55_ALIGNMENT.md`
- `config/generated/placement-batch-1-approved.json`
