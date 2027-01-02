# 65 MasterBots / 55 Domain Divisions / Shared-Platform Reconciliation

- Structural status: IDENTITY_AND_CROSSWALK_RECONCILED
- Operational status: BLOCKED_TRAINING_AND_CURRICULUM_TASKS_PENDING

- 65 independent MasterBot identities: 45 primary domain owners + 20 shared-platform services.
- 55 domain divisions: 45 primary mappings + 10 collaborator mappings.
- Shared-platform manifests verified: 20/20; all are SPEC_ONLY with dispatch disabled.
- Crosswalk unresolved MasterBot mappings: 0; unresolved domain divisions: 0.
- App_bots catalog: 45 primary divisions + 10 supplemental domain portfolios.
- Profile inventory: 1,051 primary + 69 supplemental = 1,120 total.

## Shared-platform MasterBots

| ID | MasterBot | Manifest | Status | Dispatch enabled |
|---:|---|---|---|---|
| 46 | DreamResearch | masterbots/dream-research/manifest.json | SPEC_ONLY | False |
| 47 | DreamBenchmark | masterbots/dream-benchmark/manifest.json | SPEC_ONLY | False |
| 48 | DreamKnowledge | masterbots/dream-knowledge/manifest.json | SPEC_ONLY | False |
| 49 | DreamEvolution | masterbots/dream-evolution/manifest.json | SPEC_ONLY | False |
| 50 | DreamIntegration | masterbots/dream-integration/manifest.json | SPEC_ONLY | False |
| 51 | DreamReason | masterbots/dream-reason/manifest.json | SPEC_ONLY | False |
| 52 | DreamWorld | masterbots/dream-world/manifest.json | SPEC_ONLY | False |
| 53 | DreamVision | masterbots/dream-vision/manifest.json | SPEC_ONLY | False |
| 54 | DreamVoice | masterbots/dream-voice/manifest.json | SPEC_ONLY | False |
| 55 | DreamHuman | masterbots/dream-human/manifest.json | SPEC_ONLY | False |
| 56 | DreamSecurity | masterbots/dream-security/manifest.json | SPEC_ONLY | False |
| 57 | DreamProduct | masterbots/dream-product/manifest.json | SPEC_ONLY | False |
| 58 | DreamOperations | masterbots/dream-operations/manifest.json | SPEC_ONLY | False |
| 59 | DreamStrategy | masterbots/dream-strategy/manifest.json | SPEC_ONLY | False |
| 60 | DreamExperiment | masterbots/dream-experiment/manifest.json | SPEC_ONLY | False |
| 61 | DreamSimulation | masterbots/dream-simulation/manifest.json | SPEC_ONLY | False |
| 62 | DreamDiscovery | masterbots/dream-discovery/manifest.json | SPEC_ONLY | False |
| 63 | DreamQuality | masterbots/dream-quality/manifest.json | SPEC_ONLY | False |
| 64 | DreamResource | masterbots/dream-resource/manifest.json | SPEC_ONLY | False |
| 65 | DreamFuture | masterbots/dream-future/manifest.json | SPEC_ONLY | False |

## Mission and resource readiness

Mission contracts: 65 (MISSION_CONTRACTS_DEFINED_IMPLEMENTATION_AND_CERTIFICATION_PENDING).
Resource routes: 65 (requirements_defined_not_provisioned); provisioned: 0; dataset-training-approved: 0. Rights remain unverified until explicit source review.

## Model lifecycle

The 65 MasterBot and 55 Domain Model identities remain 120 separate models. All remain SPECIFIED_NOT_TRAINED; registry presence, a manifest, or a recipe is not training evidence.

## Curriculum task-mapping gap

The AI-college assignment registry has 65 lanes and 260 task-tier buckets. Current status: TASK_MAPPING_PENDING; populated: 0; empty: 260. These four task tiers are not the separate four bot-role assignments and must not be counted as such.

## Production boundary

Identity and crosswalk structure are reconciled. Operational readiness remains blocked until rights-approved curriculum tasks, required bot-role assignment evidence, full-weight training, independent evaluation, runtime isolation, and release gates have actual evidence. No trained or production-ready claims are made.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/reconcile_masterbot_fleet.py](tools/reconcile_masterbot_fleet.py)
- [tools/build_fleet_shared_improvement_adoption_map.py](tools/build_fleet_shared_improvement_adoption_map.py)
- [tools/check_shared_fleet_improvement_inheritance.py](tools/check_shared_fleet_improvement_inheritance.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
