# Bootcamp 120-target first-party candidate pipeline

## Purpose

The Bootcamp candidate workflow turns DreamCo's existing original seed lessons
into isolated, review-only dataset candidates for the canonical model fleet:
65 MasterBots and 55 independent domain models. It does not merge identities,
train weights, or authorize commercial use.

## Current source material

The initial first-party seed is
`data/dreamco_training/bootcamp/core_lessons.v1.jsonl`. It currently contains
14 original draft examples across 13 Bootcamp modules. The examples have
pinned train, validation, and test assignments and explicitly remain:

- `DRAFT_REQUIRES_HUMAN_REVIEW`
- `PENDING_ASSIGNMENT_REVIEW`
- `training_permission=NOT_GRANTED`

These are useful starter lessons, not a complete Bootcamp corpus and not proof
that the content has been assigned to DreamCo or approved for training.

## 120 independent candidate datasets

Run:

```bash
python tools/build_canonical_120_division_catalog.py --check
python tools/build_dreamco_bootcamp_120_candidates.py \
  --out artifacts/bootcamp/120-candidates
python -m unittest discover -s tests -p 'test_dreamco_bootcamp_120_candidates.py' -v
```

The builder validates the 65-MasterBot fleet, 55-domain registry and canonical
120-division catalog. It creates one target-bound candidate dataset, manifest
and dataset card per identity. Each artifact is independently hashed and
bound to its exact model ID. MasterBot rows use MasterBot identity fields;
domain rows use domain identity fields. Crosswalk relationships do not merge
or substitute those identities.

The current seed contains only shared-foundation lessons. Therefore every
candidate is explicitly marked `SHARED_FOUNDATION_ONLY`. MasterBot-specific
and domain-specific lesson gaps are recorded separately as
`NOT_POPULATED_MASTERBOT_SPECIFIC_LESSONS_REQUIRED` and
`NOT_POPULATED_DOMAIN_SPECIFIC_LESSONS_REQUIRED`. The 14-example seed is
explicitly marked `SEED_ONLY_INSUFFICIENT_FOR_MODEL_TRAINING`; training
readiness remains `BLOCKED_INSUFFICIENT_SPECIALIST_DATA_AND_PENDING_REVIEW`. The
builder must not claim that a finance, healthcare, robotics, legal, or other
specialist corpus exists just because a model identity or curriculum route
exists. New specialist examples must be independently authored, rights-cleared,
reviewed, tested and versioned before being added.

## Buddy's Bootcamp study loop

Bootcamp study and model-weight training are separate workflows:

- Buddy's study runtime uses the existing `buddy.learning.course_track_registry`,
  `buddy.learning.study_resource_scheduler`, and
  `buddy.learning.runtime_bridge`. Approved, learner-visible original lessons
  can be selected against capability gaps, practiced in a sandbox, and
  evaluated with target, unseen holdout, and regression evidence.
- Draft domain curricula remain queued for owner review. A curriculum blueprint,
  a generated lesson draft, or a completed study session does not by itself
  establish mastery or grant training rights.
- Only DreamCo-authored lesson content and independently verified, rights-cleared
  sandbox trajectories may be proposed for model training. Private tenant/user
  records are not silently copied into shared training datasets.
- A passing study attempt updates learning evidence; it does not update model
  weights. Weight changes require the separate signed DatasetHub/training
  workflow below.

## Rights and training gate

Candidate generation is not ingestion. It never changes any rights flag to
approved, registers data in DatasetHub, signs a training manifest, provisions
compute, or invokes the model trainer. Each generated card keeps AI training,
content rights, owner assignment, contributor rights and training approval
false/pending. Human review must verify creator/assignment rights, contributor
rights, explicit AI-training permission, privacy/security review, exact source
hash, dataset quality, split isolation and the destination model owner.

After approval, use the existing DatasetHub ingestion and signed-manifest
workflow. Training additionally requires an independent per-model tokenizer,
the exact approved base/model architecture, a compute approval, immutable
configuration and run receipt, private holdout, independent evaluation and
promotion approval. The canonical 120-model architecture currently declares
runtime migration required and training blocked; this candidate workflow does
not bypass that blocker.

## CI

`.github/workflows/dreamco-first-party-training-data.yml` validates the seed
builder and candidate generator, materializes 120 independent candidates in
the ephemeral runner, verifies the 65/55 split and all pending rights/training
states, and uploads the resulting artifacts for review. The artifacts are
ephemeral CI evidence with bounded retention; they are not committed mutable
training data or live model weights.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/build_canonical_120_division_catalog.py](../tools/build_canonical_120_division_catalog.py); focused test: [tests/test_canonical_120_division_catalog.py](../tests/test_canonical_120_division_catalog.py).
- Component: [tools/build_dreamco_bootcamp_120_candidates.py](../tools/build_dreamco_bootcamp_120_candidates.py); focused test: [tests/test_dreamco_bootcamp_120_candidates.py](../tests/test_dreamco_bootcamp_120_candidates.py).
