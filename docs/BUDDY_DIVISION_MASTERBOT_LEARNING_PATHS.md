# Ordered learning paths for all canonical divisions and MasterBot lanes

This manifest contains 55 domain profiles (45 core profiles plus 10 supplemental profiles) and 65 canonical MasterBot identities. The 65 MasterBots are split into 45 domain-specialist identities and 20 shared-platform identities (IDs 46–65). The canonical machine-readable mission contracts for those 65 identities live in `config/masterbot-65-mission-contracts.json`, validated by `config/schemas/masterbot-65-mission-contracts.schema.json`. The 10 supplemental profiles remain separately catalogued; they are not silently promoted into the 65 canonical MasterBots. Both sets receive the same seven-stage learning-path template.

## Seven-stage sequence

1. Mission, users, and boundaries.
2. Domain fundamentals, terminology, standards, and source-backed concepts.
3. Tools, software, libraries, APIs, data sources, and permissions.
4. Professional workflows, realistic practice, quality, and recovery.
5. Advanced specialist and cross-functional cases.
6. Benchmarks, independent holdout transfer, regression, and delayed recall.
7. Instructor capability and reviewed curriculum improvement.

## Ownership is not inferred

The canonical 55-domain/65-MasterBot crosswalk is owner-approved and identity-attested: 45 primary domain links, 10 collaborator links, 20 shared-platform MasterBots, and zero unresolved mappings. The 10 collaborator-linked domain profiles remain separate domain targets; they are not collapsed into the 65 MasterBots. Exact-name matches without explicit approval remain proposals. Crosswalk approval does not authorize privileged runtime routing, model-weight training, mastery, or production promotion; those still require separate implementation and evidence gates.

## Completion truth

This creates ordered learning-path templates, not 120 completed domain courses. Each division and MasterBot still needs authored lessons, worked examples, labs, assessments, human review, and evidence-backed mastery.

## Validate

```bash
python tools/validate_masterbot_mission_contracts.py
python -m unittest tests.test_masterbot_mission_contracts tests.test_buddy_masterbot_mission_routing
```


```bash
python -m pytest -q tests/test_buddy_division_masterbot_learning_paths.py
python tools/validate_buddy_division_masterbot_learning_paths.py
```
