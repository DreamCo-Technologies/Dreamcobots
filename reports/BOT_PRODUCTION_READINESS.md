# Bot Production Readiness

Generated: `2026-12-06T15:39:31.138549+00:00`
Mode: **apply**

## Summary

- Divisions scanned: **57**
- Bots scanned: **1120**
- Fields filled: **0**
- Markdown profiles created: **0**
- Markdown profiles updated: **1120**
- Division totals fixed: **0**
- Bots missing required fields (before fill): **0**
- Bots marked production_ready=true: **0**

## Required profile fields

`slug`, `displayName`, `category`, `description`, `capabilities`, `status`

## Production pack added when missing

`toolsNeeded`, `benchmarks`, `learningPlan`, `tasks`, `systemPrompt`, `sample_test_prompt`, `production` checklist

## Truth boundary

Profile completeness is not runtime production. production_ready requires adapter + sandbox + auth + telemetry evidence.

## Division counts

- **CommandCore**: 13 bots (App_bots/CommandCore.json)
- **Dream3D**: 19 bots (App_bots/Dream3D.json)
- **DreamAIInfra**: 25 bots (App_bots/DreamAIInfra.json)
- **DreamAdmin**: 21 bots (App_bots/DreamAdmin.json)
- **DreamAffiliate**: 5 bots (App_bots/DreamAffiliate.json)
- **DreamAgency**: 5 bots (App_bots/DreamAgency.json)
- **DreamAgents**: 20 bots (App_bots/DreamAgents.json)
- **DreamAgriculture**: 20 bots (App_bots/DreamAgriculture.json)
- **DreamArts**: 18 bots (App_bots/DreamArts.json)
- **DreamAutomation**: 21 bots (App_bots/DreamAutomation.json)
- **DreamBizLaunch**: 21 bots (App_bots/DreamBizLaunch.json)
- **DreamCodeLab**: 146 bots (App_bots/DreamCodeLab.json)
- **DreamConstruction**: 19 bots (App_bots/DreamConstruction.json)
- **DreamContent**: 16 bots (App_bots/DreamContent.json)
- **DreamCrypto**: 20 bots (App_bots/DreamCrypto.json)
- **DreamCustIntel**: 25 bots (App_bots/DreamCustIntel.json)
- **DreamCyber**: 25 bots (App_bots/DreamCyber.json)
- **DreamData**: 16 bots (App_bots/DreamData.json)
- **DreamDecision**: 25 bots (App_bots/DreamDecision.json)
- **DreamEducation**: 20 bots (App_bots/DreamEducation.json)
- **DreamEmpire**: 5 bots (App_bots/DreamEmpire.json)
- **DreamEntFinance**: 25 bots (App_bots/DreamEntFinance.json)
- **DreamFinance**: 25 bots (App_bots/DreamFinance.json)
- **DreamFlow**: 5 bots (App_bots/DreamFlow.json)
- **DreamFood**: 20 bots (App_bots/DreamFood.json)
- **DreamFoundry**: 5 bots (App_bots/DreamFoundry.json)
- **DreamFranchise**: 5 bots (App_bots/DreamFranchise.json)
- **DreamGlobal**: 16 bots (App_bots/DreamGlobal.json)
- **DreamHealth**: 20 bots (App_bots/DreamHealth.json)
- **DreamInfluence**: 25 bots (App_bots/DreamInfluence.json)
- **DreamIntegrations**: 5 bots (App_bots/DreamIntegrations.json)
- **DreamLegal**: 25 bots (App_bots/DreamLegal.json)
- **DreamLicensing**: 5 bots (App_bots/DreamLicensing.json)
- **DreamLoans**: 23 bots (App_bots/DreamLoans.json)
- **DreamMaintenance**: 21 bots (App_bots/DreamMaintenance.json)
- **DreamMarket**: 5 bots (App_bots/DreamMarket.json)
- **DreamMilitary**: 20 bots (App_bots/DreamMilitary.json)
- **DreamOps**: 26 bots (App_bots/DreamOps.json)
- **DreamPayments**: 23 bots (App_bots/DreamPayments.json)
- **DreamPersonalCare**: 30 bots (App_bots/DreamPersonalCare.json)
- **DreamPlanetary**: 25 bots (App_bots/DreamPlanetary.json)
- **DreamProServices**: 25 bots (App_bots/DreamProServices.json)
- **DreamProduction**: 20 bots (App_bots/DreamProduction.json)
- **DreamProtection**: 20 bots (App_bots/DreamProtection.json)
- **DreamRealEstate**: 25 bots (App_bots/DreamRealEstate.json)
- **DreamRetail**: 26 bots (App_bots/DreamRetail.json)
- **DreamRobotics**: 5 bots (App_bots/DreamRobotics.json)
- **DreamSaaS**: 5 bots (App_bots/DreamSaaS.json)
- **DreamSalesPro**: 37 bots (App_bots/DreamSalesPro.json)
- **DreamScience**: 20 bots (App_bots/DreamScience.json)
- **DreamSocial**: 33 bots (App_bots/DreamSocial.json)
- **DreamStreaming**: 5 bots (App_bots/DreamStreaming.json)
- **DreamTrade**: 12 bots (App_bots/DreamTrade.json)
- **DreamTransport**: 19 bots (App_bots/DreamTransport.json)
- **DreamTravel**: 5 bots (App_bots/DreamTravel.json)
- **GameTitan**: 4 bots (App_bots/GameTitan.json)
- **MasterbotProfilesExcluded**: 0 bots (App_bots/masterbots-46-65.json)

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_production_readiness_evidence_manifest.py](tools/build_production_readiness_evidence_manifest.py)
- [tools/dreamco_production_readiness.py](tools/dreamco_production_readiness.py)
- [tools/production_readiness_gate.py](tools/production_readiness_gate.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_production_readiness.py](tests/test_dreamco_production_readiness.py)
- [tests/test_production_readiness_gate.py](tests/test_production_readiness_gate.py)
