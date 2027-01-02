# DreamCo First-Party Training Data Factory

Status: first-party authored seed corpus and source governance contract; training is not approved or executed by this artifact.

## Purpose

Create DreamCo-originated teaching and task examples that can later be reviewed and used to train Buddy Teacher and specialist divisions. DreamCo must preserve evidence of authorship and assignment; an original draft is not automatically company-owned or training-authorized.

## Initial seed

- `data/dreamco_training/bootcamp/core_lessons.v1.jsonl` contains 14 original Bootcamp teaching examples across 13 core curriculum modules (one module has two examples).
- Every record has a stable ID, split, prompt, answer, evaluation rubric, topic tags, source lineage, and authoring/rights state.
- The current examples are draft candidates. `training_permission=NOT_GRANTED`, `owner_claim=PENDING_ASSIGNMENT_REVIEW`, and `human review` remain mandatory.
- Train, validation, and test assignments are pinned in the source file. The builder never moves test examples into training.

## Source ecosystem

`config/dreamco-training-source-registry.json` defines nine source families beyond any one catalog: DreamCo original work, official technical documentation, public dataset catalogs, research metadata, code/software, government/standards data, user contributions, teacher outputs, and evaluation-only assets.

Metadata discovery adapters currently cover Hugging Face, OpenML, UCI, GitHub, Zenodo, Data.gov, Kaggle (operator credentials required), OpenAlex and Crossref. arXiv, Semantic Scholar, PubMed, Papers with Code, AWS Open Data Registry, Google Dataset Search, GitLab and package registries are catalogued reference targets, not claimed as connected adapters. The active adapters return metadata only; they do not download dataset files. Download and training remain disabled by default. Exact license, file-level rights, privacy, consent, provenance, and intended use must be reviewed before ingestion.

## Sharing model

- Share approved common-foundation resources through immutable dataset references and content hashes.
- Materialize separate division records/namespaces and access grants.
- Keep division-private raw data, customer data, holdouts, weights, checkpoints, and tokenizer state isolated.
- Cross-division collaboration requires an explicit owner grant and is recorded in the manifest.
- Buddy can search the shared catalog and route only to resources its task and data classification are authorized to use.

## Internal DreamCo-owned training path

DreamCo-authored material can use the internal designation `DREAMCO_INTERNAL_OWNED`; this is **not a public license** and does not itself establish ownership. The ingestion policy requires all of the following before it can be considered:

- verified creator/owner assignment and contributor rights
- a recorded owner approval ID and rights-evidence reference
- explicit AI-training permission and verified content rights
- privacy review marked `PASSED`
- a pinned source ID and HTTPS provenance URL
- final DatasetHub approval, explicit ingestion approval, compute approval, base-model license verification and independent benchmarks

The generated Bootcamp cards intentionally set these fields to false/pending. They cannot be ingested or trained until a human reviewer supplies the required evidence. Third-party data continues through the separate permissive-license and terms-review path.

## Training handoff

1. Review authorship/assignment and approve each original lesson for the intended training purpose.
2. Validate the JSONL schema, provenance, PII/secrets, duplicate rate, label quality, and split isolation.
3. Create a versioned dataset card with rights evidence and a primary division owner (or an explicitly approved shared-foundation owner).
4. Register through the local DatasetHub; ingestion produces `INGESTED_PENDING_BENCHMARK`, not trained weights.
5. Establish a baseline and private holdout before a separately approved SFT/LoRA job.
6. Hash the base model, tokenizer, data splits, code commit, configuration, checkpoints, and final weights.
7. Run independent domain/general/safety/privacy/robustness/regression and resource benchmarks before any promotion.

## Model-training method support

The current first-run training-job contract supports supervised fine-tuning (SFT) and LoRA after dataset, base-model license, tokenizer, compute and owner approvals. QLoRA is planned but not supported by the current first-run runner. Distillation is policy-only until teacher-output rights are verified and a separate workflow exists; from-scratch foundation training remains a separately budgeted research program. Retrieval/tool improvements can be deployed without changing model weights and should be benchmarked before choosing fine-tuning.

## Current limitations

- The seed pack is a small authored starting point, not a comprehensive domain corpus or a trained teacher model.
- The source registry describes governed discovery targets; it does not imply all connectors, subscriptions, credentials, or downloads are active.
- The existing local DatasetHub is not proof of production PostgreSQL/S3/queue availability.
- No external data has been downloaded, no provider output has been assumed trainable, and no paid compute has been started.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_dreamco_training_factory.py](tools/build_dreamco_training_factory.py)
- [tools/build_dreamco_bootcamp_seed_data.py](tools/build_dreamco_bootcamp_seed_data.py)
- [tools/build_dreamco_training_catalog.py](tools/build_dreamco_training_catalog.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
