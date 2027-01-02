# Canonical 120 First-Class Division Catalog

## Non-negotiable identity rule

DreamCo has **120 independent first-class divisions and training targets**:

- 65 MasterBot divisions, each backed by one independent MasterBot model record.
- 55 domain divisions, each backed by one independent domain-model record.

The MasterBot and domain inventories are additive. A crosswalk relationship never merges, renames, replaces, or suppresses either division.

## Approved relationship counts

| Relationship | Required count |
|---|---:|
| Primary domain-to-MasterBot links | 45 |
| Collaborator links | 10 |
| Shared-platform MasterBots | 20 |
| Unresolved domain mappings | 0 |
| Unresolved MasterBot mappings | 0 |

MasterBots 46–65 are shared-platform divisions. They remain 20 independent MasterBot divisions available to all 55 domain divisions; they are not counted as domain divisions and do not replace any of the 55 domain models.

## Canonical generated catalog

`config/generated/canonical-120-division-catalog.json` is the unified discovery and inventory surface. It is generated from these authoritative sources:

1. `config/model-fleet-120-registry.json`
2. `config/domain-55-training-registry.json`
3. `config/generated/masterbot-55-domain-crosswalk.json`

Each catalog row has a globally unique `division_id`, an explicit `division_type` (`masterbot` or `domain`), its own `model_id`, training status, full-weight training contract, artifact paths, and crosswalk relationships.

The source registries remain separate and authoritative. The generated catalog is a combined read/discovery surface, not a new model registry and not a replacement for either source.

## Generate and validate

```bash
python tools/build_canonical_120_division_catalog.py
python tools/build_canonical_120_division_catalog.py --check
python -m unittest tests.test_canonical_120_division_catalog
```

The builder fails closed if the source counts, unique identities, approved relationship counts, or unresolved-mapping counts drift.

## Adoption requirement

Every division-facing consumer must enumerate the generated 120-row catalog rather than silently defaulting to the 65 MasterBots or 55 domain records alone. This includes Bootcamp enrollment and curriculum, model training queues, evaluations, division runtimes, APIs, Command Center dashboards, reporting, CI gates, and cross-repository capability discovery.

A consumer that has not migrated must report its inventory scope explicitly (for example, `masterbot_only: 65`) and must not label that partial view as the complete DreamCo division inventory.

## Truth boundary

Catalog presence proves identity and discoverability only. It does not prove that a model has trained, has valid weights, passed evaluation, is integrated, or is production-ready. Those statuses require independently verifiable evidence for each division.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_canonical_120_division_catalog.py](tools/build_canonical_120_division_catalog.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
