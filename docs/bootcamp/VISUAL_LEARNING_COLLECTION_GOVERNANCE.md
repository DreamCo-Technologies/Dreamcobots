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
