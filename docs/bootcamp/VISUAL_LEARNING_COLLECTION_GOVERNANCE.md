# DreamCo Visual Learning Collection Governance

This collection is a controlled visual-lesson asset layer for Buddy Bootcamp. It is not a training dataset and does not establish mastery.

## Entry layout

Each lesson folder contains:
- `collection-entry.json`: schema-validated topic, school/division routing proposal, rights, asset hashes, assessment metadata, and evidence boundaries.
- `lesson-pack.md`: original instructional text, accessible alt text, safety limits, teach-back questions, and proposed rubric.
- One or more local assets referenced by the entry.
- `qa-report.json`: local structural checks, with uncompleted human and runtime reviews kept explicit.

## Automated gate

Run:

```bash
python tools/validate_visual_learning_collection.py
python -m unittest discover -s tests -p "test_visual_learning_collection.py" -v
```

The validator fails closed on invalid schema, missing assets, SHA-256 mismatch, duplicate entry IDs, duplicate school/topic pairs, repeated asset bytes, path traversal, missing/mismatched QA records, missing required QA assertions, and any asset whose `training_eligible` flag is not explicitly false.

## Governance boundaries

- Discovery and repository search do not prove global novelty; human curriculum review remains required.
- Division routes remain proposals until an owner approves the canonical mapping.
- Asset display/adaptation permissions are distinct from model-training permission.
- Visual assets remain training-ineligible by schema default. Changing that requires a separately reviewed policy/schema change and explicit owner authorization.
- A successful validator run proves only the automated checks it performs. It does not prove engineering correctness, learner accessibility, lesson mastery, or production readiness.
- The validator reports observed school coverage; it does not invent or enforce a 12-school taxonomy. The canonical school registry must be reconciled before a 12-school rotation can be claimed.

## Canonical routing and learner-release enforcement

The validator cross-checks every school ID/name against
`config/buddy-universal-departments-and-technical-tiers.json` and every division
ID/name against `config/masterbot-65-registry.json`. It fails if the canonical
65 division IDs (1–65) are incomplete or if a lesson uses an unknown or mismatched
school/division identifier.

The current universal-school registry contains **8 canonical schools**. This
validator reports the registry count and observed collection coverage; it does
not fabricate the additional four schools in a requested 12-school target.
Reconciliation of the target taxonomy requires an explicit owner-approved update
to the canonical registry and mappings.

An entry marked `approved_for_learner_release` must have owner-approved school
mapping, human-reviewed novelty clearance, only owner-approved division routes,
approved human review, passing tests, and display permission for every asset.
These checks prevent a draft record from promoting itself by changing only its
status field. Model-training permission remains separate and all collection
assets remain training-ineligible.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/validate_visual_learning_collection.py](tools/validate_visual_learning_collection.py)
- [tools/build_dreamco_universal_bot_learning_manifests.py](tools/build_dreamco_universal_bot_learning_manifests.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
