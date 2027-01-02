> **SUPERSEDED — NON-CANONICAL RESEARCH ONLY (owner decision APR-020, 2026-12-07).** Do not implement this as DreamCo's product/training architecture or count it toward the 120 independent 54,342,144-parameter models. The current user-specified canonical topology and unresolved 54,342,144-versus-54,342,144 parameter conflict are recorded in `config/model-architecture-decision.json` and `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`. The legacy APR-020 topology in that file is not canonical. This file is retained only as historical research context; any comparison experiment requires separate approval and must remain isolated from canonical model identities and releases.

# Research-Only: Shared 54M Backbone + 65 Division Adapters

**Status:** research-only alternative; explicitly NOT accepted as satisfying DreamCo's 65 independent 54M full-weight model requirement. No training run is claimed.  
**Canonical identity source:** `config/masterbot-65-registry.json`  
**Topic source:** `config/dreamco-100-topic-curriculum.json`  
**Generated routing:** `config/generated/65-division-100-topic-matrix.json`

## Acceptance boundary

This experiment is one shared trainable 54M backbone with 65 adapters. It is **not 65 independently trainable 54M models** and must never be counted toward the required 65-model deliverable. Each canonical division must instead have its own independently trainable full-weight 54M tensor set, unique checkpoint digest, training run, optimizer state or documented resume policy, dataset lineage, and independent evaluation. Shared orchestration, hardware, evaluation code, and storage remain permitted. Adapters may be supplemental experiments only.

## Research experiment architecture

The proposed cost-efficient experiment is one randomly initialized, shared 45,000,000-parameter text/code backbone followed by 65 independently versioned division adapters. It is a separate architecture option alongside the existing independent division-model lifecycle; it does not overwrite existing model identities, 54,342,144-parameter checkpoint contracts, commercial model SKUs, or per-division ownership and release requirements.

A division specialist is the **shared backbone plus its active adapter and isolated retrieval/tool resources**. A 54M backbone plus a LoRA adapter is not exactly a 54M total-parameter model. Every run must report base parameter count, adapter parameter count, active parameter count, and total stored parameter count separately. Adapter size is measured from actual tensors, never assumed.

## Curriculum mapping

The curriculum catalog contains 100 original topic blueprints in ten domains. The generated matrix provides:

- 42 shared-core topics (1–32 and 91–100) as common learning candidates for all 65 MasterBots.
- 58 specialist topics (33–90) routed to proposed primary divisions and collaborators.
- One row for every canonical MasterBot, retaining its stable numeric ID and name.
- An explicit owner-review status on every mapping. No mapping is training-approved by generation.

The routes are an initial proposal based on division remit, not a replacement for the authoritative 65-MasterBot registry or the 55-domain crosswalk. A division owner must approve its primary topic ownership and collaborators. Unknown mappings stay unresolved rather than being silently inferred.

Generate the matrix with:

```bash
python tools/build_65_division_topic_matrix.py
python -m unittest tests.test_65_division_topic_matrix -v
```

The generator validates exactly 65 unique canonical division IDs and 100 unique topic IDs. The committed JSON is a review artifact; rerun the generator whenever the source registry or curriculum changes.

## Data and intellectual-property rules

The curriculum is a topic map, not a dataset license grant or training corpus. Source discovery, permission to read, permission to extract facts, permission to train, permission to use resulting models commercially, and permission to redistribute source material are separate questions.

- freeCodeCamp is a syllabus reference. DreamCo labs and lessons must be independently authored; do not copy videos, lesson text, or protected solutions.
- Hugging Face task tags are a task taxonomy, not a blanket license for Hub models or datasets.
- O*NET use must preserve the exact database release, license terms, attribution, and share-alike obligations where applicable.
- Publicly accessible medical, legal, financial, and scientific material still requires exact source/version rights review and appropriate accuracy/safety review.
- CC-BY-SA and other share-alike licenses are not equivalent to unrestricted proprietary-only rights. Preserve applicable attribution and share-alike obligations; block use where obligations conflict with the intended distribution model.
- Keep raw authorized corpora outside the repository in the configured private data root. Commit only manifests and non-sensitive metadata; never commit private source text, personal data, credentials, or holdout examples.

Reuse the existing `config/authorized-training-datasets/manifest.json`, Stage 01 policy gate, `buddy.learning.model_foundry.validate_manifest`, and private holdout isolation rules. Do not create a parallel license allowlist that bypasses the existing rights workflow.

## Training stages and evidence

1. **Backbone preflight:** owner selects the tokenizer, architecture, exact target parameter count, data mix, seed, compute hardware, and budget. The 54M target remains unverified until instantiated tensor counts are measured.
2. **Shared-core training:** train only on records explicitly approved for shared-core reuse. Preserve train/validation/private-holdout separation and exact dataset/split hashes. Checkpoint and resume safely.
3. **Adapter preparation:** create 65 isolated adapter configurations and dataset scopes. Cross-division reuse of raw data requires destination-owner approval and a new rights-reviewed dataset version.
4. **Adapter fine-tuning:** use SFT/LoRA or QLoRA only after hardware benchmarking and rights/compute approvals. Keep per-division optimizer/config/seed/checkpoint lineage separate.
5. **Evaluation:** compare each division with its own pre-adaptation baseline and shared-core baseline on identical tasks. Include domain, general capability, safety, privacy, regression, retrieval/tool, latency, memory, throughput, and cost tests. Private holdouts never enter training, tuning, tokenizer fitting, or synthetic-data generation.
6. **Release review:** require checkpoint hashes, exact base revision, adapter tensor hashes, parameter counts, dataset and split hashes, tested commit, reproducible logs, benchmark results, model card, and independent review. Production promotion remains manual and separately approved.

Training records should retain the prompt/task, source references, concise solution summary, deterministic tool outputs, and test/evaluation results. Do not store private chain-of-thought traces as training targets.

## Compute policy

GitHub Actions should orchestrate validation, planning, small smoke tests, checkpoint integrity checks, and evaluation. Long-running pretraining and adapter fine-tuning should use an owner-controlled GPU runner or an explicitly approved low-cost GPU provider. Respect platform timeouts, concurrency, storage, and billing limits. Use bounded jobs, frequent checkpoints, resume support, and measured resource estimates. Never disguise GPU workloads as ordinary CI or evade runner limits.

No GPU is provisioned by this change. No training is automatically started. Paid compute requires a separate explicit budget approval.

## Truth and promotion states

The architecture, curriculum, and routing matrix are **proposals**, not evidence of trained models. A generated plan, successful CI run, synthetic fixture, or falling toy loss does not prove useful training. Keep model lifecycle states explicit: `PLANNED`, `DATA_BLOCKED`, `COMPUTE_BLOCKED`, `TRAINING`, `CHECKPOINTED`, `EVALUATED`, `INDEPENDENTLY_REVIEWED`, and `RELEASE_APPROVED`. Missing rights, hashes, holdout results, or approvals block promotion.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/bootcamp/division_source_plan.py](buddy/bootcamp/division_source_plan.py)
- [tools/audit_division_plan_runtime.py](tools/audit_division_plan_runtime.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_bootcamp_division_source_plan.py](tests/test_bootcamp_division_source_plan.py)
