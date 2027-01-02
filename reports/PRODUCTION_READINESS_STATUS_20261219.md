# Production readiness status — 2026-12-20

**Verdict: not production-certified.**

DreamCo’s own gates forbid calling the platform production-ready from documentation, catalogs, or commits alone. This report states what landed from the chat workstream and what remains blocked.

## Landed on main (this workstream)

| Item | Status |
|------|--------|
| `reports/DIVISION_55_ALIGNMENT.md` | On main |
| `config/generated/placement-batch-1-approved.json` | On main (staged moves; not auto-applied to App_bots) |
| `config/division-reconciliation-policy.json` v2.1 | On main (Dream3D adjacent) |
| `config/division-strengthening-placement-program.json` v1.1 | On main (55-domain baseline + plans) |
| `tools/audit_bot_division_placement.py` | On main (**55** expected domains) |
| Branch-health files on main | `website/wiring.html`, `website/desks.css`, `.github/workflows/pages.yml` already present |

## Still not production-certified

| Signal | State |
|--------|--------|
| `governance/production-readiness-area-evidence.json` | **Empty** `areas: {}` — no contract area is VERIFIED |
| Live production API | Needs `DREAMCO_PRODUCTION_API_BASE_URL` + host secrets |
| App_bots placement batch 1 | Staged only; apply with fleet regen + tests |
| Full CI / closure drafts | Separate dirty drafts (e.g. #19243) not merged by this workstream |

## Three layers

1. **Profile / curriculum** — registries and docs advanced  
2. **Repo / CI on current SHA** — run gates locally/Actions  
3. **Runtime production** — deploy host only; never paste secrets into chat  

## Owner P0 for true certification

1. Deploy API; configure host secrets (DATABASE, Stripe, webhook, optional OpenAI).  
2. Set non-secret repo variable `DREAMCO_PRODUCTION_API_BASE_URL`.  
3. `npm run production:readiness` and `npm run production:certification` on current SHA.  
4. Attach successful Actions check IDs into area evidence.  
5. Optionally apply placement batch 1 App_bots moves with fleet regen.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/factory-desks.test.mjs](tests/factory-desks.test.mjs)
- [tests/test_factory_desks.py](tests/test_factory_desks.py)
