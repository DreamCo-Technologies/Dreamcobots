# Production evidence ledger

> Repository truth only. Missing evidence remains red; no plan or catalog label is promoted into a deployment claim.

- Real divisions: **55** (45 canonical + 10 supplemental)
- Routable profiles: **1120**
- Production-ready divisions: **0**
- Trained weight artifacts: **0**
- Gesture hardware verified: **false**
- 24-hour soak verified: **false**
- Professional deployments verified: **0**

## Global evidence gates

| Gate | Status | Required evidence |
|---|---|---|
| real_model_weights | EVIDENCE REQUIRED | Artifact files with SHA-256 hashes, model card, training run, provenance, and evaluation scorecard. |
| gesture_hardware | EVIDENCE REQUIRED | Permissioned camera/device adapter, physical-device identifier, calibration receipt, consent state, and passing gesture test. |
| sandbox_24h | EVIDENCE REQUIRED | At least 24 successful ticks across at least 24 real elapsed hours, with zero failed ticks. |
| professional_deployment | EVIDENCE REQUIRED | A versioned deployment receipt with environment, release SHA, health checks, rollback, telemetry, and owner acceptance. |

## Division matrix

| Division | Scope | Profiles | Status |
|---|---:|---:|---|
| CommandCore | canonical | 13 | evidence_required |
| DreamAIInfra | canonical | 25 | evidence_required |
| DreamAdmin | canonical | 21 | evidence_required |
| DreamAffiliate | supplemental | 5 | evidence_required |
| DreamAgency | supplemental | 5 | evidence_required |
| DreamAgents | canonical | 20 | evidence_required |
| DreamAgriculture | canonical | 20 | evidence_required |
| DreamArts | canonical | 18 | evidence_required |
| DreamAutomation | canonical | 21 | evidence_required |
| DreamBizLaunch | canonical | 21 | evidence_required |
| DreamCodeLab | canonical | 146 | evidence_required |
| DreamConstruction | canonical | 19 | evidence_required |
| DreamContent | canonical | 16 | evidence_required |
| DreamCrypto | canonical | 20 | evidence_required |
| DreamCustIntel | canonical | 25 | evidence_required |
| DreamCyber | canonical | 25 | evidence_required |
| DreamData | canonical | 16 | evidence_required |
| DreamDecision | canonical | 25 | evidence_required |
| DreamEducation | canonical | 20 | evidence_required |
| DreamEmpire | canonical | 5 | evidence_required |
| DreamEntFinance | canonical | 25 | evidence_required |
| DreamFinance | canonical | 25 | evidence_required |
| DreamFlow | canonical | 5 | evidence_required |
| DreamFood | canonical | 20 | evidence_required |
| DreamFoundry | supplemental | 5 | evidence_required |
| DreamFranchise | supplemental | 5 | evidence_required |
| DreamGlobal | canonical | 16 | evidence_required |
| DreamHealth | canonical | 20 | evidence_required |
| DreamInfluence | canonical | 25 | evidence_required |
| DreamIntegrations | supplemental | 5 | evidence_required |
| DreamLegal | canonical | 25 | evidence_required |
| DreamLicensing | supplemental | 5 | evidence_required |
| DreamLoans | canonical | 23 | evidence_required |
| DreamMaintenance | canonical | 21 | evidence_required |
| DreamMarket | canonical | 5 | evidence_required |
| DreamMilitary | canonical | 20 | evidence_required |
| DreamOps | canonical | 26 | evidence_required |
| DreamPayments | canonical | 23 | evidence_required |
| DreamPersonalCare | canonical | 30 | evidence_required |
| DreamPlanetary | canonical | 25 | evidence_required |
| DreamProServices | canonical | 25 | evidence_required |
| DreamProduction | canonical | 20 | evidence_required |
| DreamProtection | canonical | 20 | evidence_required |
| DreamRealEstate | canonical | 25 | evidence_required |
| DreamRetail | canonical | 26 | evidence_required |
| DreamRobotics | supplemental | 5 | evidence_required |
| DreamSaaS | supplemental | 5 | evidence_required |
| DreamSalesPro | canonical | 37 | evidence_required |
| DreamScience | canonical | 20 | evidence_required |
| DreamSocial | canonical | 33 | evidence_required |
| DreamStreaming | supplemental | 5 | evidence_required |
| DreamTrade | canonical | 12 | evidence_required |
| DreamTransport | canonical | 19 | evidence_required |
| DreamTravel | supplemental | 5 | evidence_required |
| GameTitan | canonical | 4 | evidence_required |

## Reconciliation notes

- `Dream3D` — routing or exclusion bucket; not counted as a business division.
- `GrokTeammates` — routing or exclusion bucket; not counted as a business division.
- `MasterbotProfilesExcluded` — routing or exclusion bucket; not counted as a business division.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_production_evidence_ledger.py](tools/generate_production_evidence_ledger.py)
- [buddy/telemetry/evidence_ledger.py](buddy/telemetry/evidence_ledger.py)
- [tools/build_production_readiness_evidence_manifest.py](tools/build_production_readiness_evidence_manifest.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_evidence_ledger.py](tests/test_evidence_ledger.py)
- [tests/test_production_evidence_ledger.py](tests/test_production_evidence_ledger.py)
