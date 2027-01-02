# DreamCo Clean-Room IP and Model-Training Rights Standard

**Control ID:** IP-STD-001  
**Status:** proposed enforcement baseline; enforceable source-level evaluator is added in `buddy/datasets/clean_room_rights.py`.  
**Scope:** source discovery, data ingestion, curriculum generation, teacher distillation, training, model packaging, publication and commercial release.  
**Notice:** engineering controls are not legal advice or a legal opinion.

## 1. Core rule

Public accessibility, a public URL, an open-source label, a model-card tag, a benchmark result, a factual source, or a DreamCo provenance label is not by itself permission to collect, retain, transform, display, train, commercialize, or redistribute material. Rights are evaluated per source revision and per intended use. Missing, ambiguous, conflicting, expired, or unverifiable evidence blocks the affected use.

DreamCo may claim rights only in original material it created or material for which it has documented assignments or licenses covering the intended use. Third-party source rights remain with their respective owners. A DreamCo-created adapter, fine-tune, or derivative checkpoint does not erase base-model or dataset obligations.

## 2. Six separate permission dimensions

Every source record must state explicit booleans for:
- `access_collect`
- `retain_transform`
- `display_quote`
- `train_models`
- `commercial_use`
- `redistribute`

A true value must be supported by a source-specific license/contract/consent record and reviewer decision. A false or missing value is not inferred from another permission. The required permissions depend on the operation being requested. Model training requires at minimum access/collection, retention/transformation and training permissions; commercial model release additionally requires commercial use and redistribution rights for every relevant component and the base model. Display/quotation requires its own permission and attribution conditions.

## 3. Required per-source evidence

- stable source ID, title, HTTPS source URL, exact version/revision and SHA-256;
- exact license/terms URL, publisher/owner, ownership class and any third-party components;
- six permission booleans, attribution text/requirements, share-alike and redistribution conditions;
- rights evidence ID, human rights-review ID, reviewer, timestamp and approval status;
- privacy review, consent status, withdrawal/takedown check and retention obligations;
- intended use, training representation, transformation history and immutable lineage;
- for model teachers: exact provider/model ID/revision, output terms and explicit output-training permission;
- for user-contributed content: consent scope, revocation route, tenant boundary and permitted retention.

Never store signing keys or provider credentials in Git. Signed attestations must bind the source revision hash, intended use, policy version, reviewer/authority, timestamp and expiry/revocation state.

## 4. Clean-room process

1. **Intake:** accept only authorized user uploads, licensed sources, approved APIs or explicitly approved metadata discovery. No login-wall scraping, DRM bypass, credential harvesting or unapproved crawling.
2. **Pin:** snapshot exact source revision, file inventory, license evidence and SHA-256. Preserve notices and attribution.
3. **Minimize:** do not put raw third-party expressive text, videos, transcripts, source tests or proprietary code into a clean-room factual blueprint unless the exact rights permit that use. Keep raw reference material in a separately access-controlled evidence store.
4. **Blueprint:** extract only permitted facts, identifiers, schemas, interface behavior, skill objectives and source references. Record extraction method and reviewer.
5. **Independent creation:** author original lessons, code, assessments, tests, prompts and model-training examples from the approved blueprint; never ask a generator to paraphrase prohibited source text.
6. **Similarity and contamination:** run exact-match, near-duplicate, n-gram and semantic checks where lawful. These are triage signals, not legal proof. Keep private holdouts separate from every training and teacher-generation path.
7. **Human review:** require rights, privacy, consent, technical, attribution and security review before training or release.
8. **Attest:** sign immutable provenance receipts outside the repository. Recheck revocation and expiry before every new training run and release.
9. **Train:** require the separate five-prerequisite Training Readiness Gate: authorized datasets, private holdouts, signed training tickets, compute authorization and verified worker.
10. **Release:** require model/base license review, lineage, notices, SBOM, independent evaluations, owner approval, withdrawal/takedown process and rollback evidence.

## 5. Conservative license handling

The configured proprietary training pipeline excludes non-commercial, share-alike, GPL/AGPL, research-only, custom, unknown and unverified terms unless a separately isolated, documented legal review approves the exact use. Permissive or attribution licenses still require item-level terms review, attribution and confirmation that the exact content and intended training use are covered. Government-hosted does not mean public domain; factual data does not remove contract, privacy, trademark, patent or compilation-right concerns.

## 6. Teacher and model lineage

For every distillation/training run record teacher provider and exact model revision, provider terms, output-training permission, prompt/template hash, generated-output rights decision, source manifests, student initialization, tokenizer, code/config/dependency hashes, seed, optimizer, worker attestation, budget, run ID, checkpoints, metrics and independent evaluator. Hosted inference access is not weight access and does not grant training rights. Teacher outputs are candidates, not ground truth.

## 7. Model and dataset publication

Before public or commercial distribution require:
- immutable model/dataset card and exact revisions;
- item-level rights and provenance report;
- third-party notices with version, copyright holder, license, source, modifications and obligations;
- model/base-model license compatibility review;
- checkpoint and tokenizer hashes, reproducible build and SBOM;
- independent holdout, safety, privacy and regression evidence;
- signed release decision, rollback pointer and takedown/withdrawal workflow.

Never mark a model or dataset as DreamCo-owned merely because it was downloaded, indexed, transformed, used in training or placed in DreamCo storage.

## 8. Engineering enforcement and truth boundary

`buddy/datasets/clean_room_rights.py` evaluates the six permissions and required evidence for each source and fails closed on missing fields, unsupported license classes, verbatim third-party training representation, privacy/consent gaps or missing human approval. It is a preflight, not legal certification, dataset approval, training authorization or release approval.

The existing dataset package sale gate remains a separate control. The five-prerequisite training gate remains mandatory. No model may be marked trained, evaluated, certified, sellable or production-ready from a registry entry, curriculum, recipe, generated example or successful static check alone.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/datasets/clean_room_rights.py](../buddy/datasets/clean_room_rights.py); focused test: [tests/test_clean_room_rights.py](../tests/test_clean_room_rights.py).
