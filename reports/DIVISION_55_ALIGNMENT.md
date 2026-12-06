# Division 55 alignment (2026-12-05)

## Canonical model

| Layer | Count | Meaning |
| --- | ---: | --- |
| Original core domain divisions | 45 | Unchanged business domains |
| Promoted supplemental domains | 10 | First-class domains (not collapsed) |
| **Total domain divisions** | **55** | Production / audit / placement scope |
| MasterBots 46–65 | 20 | Shared platform specialists for all 55 domains |
| MasterBot registry entries | 65 | Domain-aligned (1–45) + platform (46–65) |

Sources of truth:

- `config/division-reconciliation-policy.json`
- `config/generated/division-reconciliation.json`
- `config/masterbot-65-registry.json` (MasterBot IDs, not domain count)
- `tools/audit_bot_division_placement.py` (must list all 55 domain names)

## Supplemental domain list (10)

DreamAffiliate, DreamAgency, DreamFoundry, DreamFranchise, DreamIntegrations, DreamLicensing, DreamRobotics, DreamSaaS, DreamStreaming, DreamTravel

## Dream3D handling

`App_bots/Dream3D.json` exists outside the original 10-promotion list.

**Decision recorded here:** keep portfolio file; treat as **domain-adjacent under GameTitan** (graphics/3D/game pipeline collaborator) until owner promotes it as an 11th supplemental domain. Do not delete the portfolio. Audit tool includes `Dream3D` only as a collaborator keyword target under GameTitan, not as a 56th required division file for placement completeness unless promoted later.

## Placement batch 1

See `config/generated/placement-batch-1-approved.json` for eight approved moves. App_bots JSON is **not** blindly rewritten in this change set; apply via checklist after fleet regen.

## Branch health blockers

On **main**, these required continuity files **exist**:

- `website/wiring.html`
- `website/desks.css`
- `.github/workflows/pages.yml`

Stale branches report them as missing because they are thousands of commits behind `main`. Fix is rebase/merge from `main`, not recreate files.

## Doc wording standard

Use:

> **55 domain divisions** (45 original core + 10 promoted supplemental). **65 MasterBots**: domain-aligned masters plus shared platform specialists 46–65. Structural inclusion is not production readiness.

Avoid hard-coding only “45 divisions” or treating “65” as the domain count.
