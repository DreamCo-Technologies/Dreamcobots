# Division 55 alignment (recorded 2026-12-05, restated 2026-12-19)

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
- `tools/audit_bot_division_placement.py` (should list all 55 domain names on main)

## Supplemental domain list (10)

DreamAffiliate, DreamAgency, DreamFoundry, DreamFranchise, DreamIntegrations, DreamLicensing, DreamRobotics, DreamSaaS, DreamStreaming, DreamTravel

## Dream3D handling

`App_bots/Dream3D.json` is portfolio-adjacent under **GameTitan** until explicitly promoted. Do not delete.

## Placement batch 1

See `config/generated/placement-batch-1-approved.json`. Do not auto-move App_bots without fleet regen and tests.

## Doc wording standard

**55 domain divisions** (45 core + 10 supplemental). **65 MasterBots** (domain + platform 46–65). Structural inclusion ≠ production readiness.
