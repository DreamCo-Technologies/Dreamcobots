# Shared 45M Backbone + 65 Division Adapter Research (Not Qualifying for the 65-Model Target)

**Status:** supplemental research proposal only; it does not qualify as 65 independently trained full-weight 45M models; no training run is claimed.  
**Canonical identity source:** `config/masterbot-65-registry.json`  
**Topic source:** `config/dreamco-100-topic-curriculum.json`  
**Generated routing:** `config/generated/65-division-100-topic-matrix.json`

## Architecture decision and qualification boundary

The accepted 65-model target is **65 separately trained full-weight models, each measuring exactly 45,000,000 parameters**, with a division-owned checkpoint, optimizer lineage, tokenizer snapshot, dataset lineage, benchmark suite, and private holdout.

A single shared backbone plus 65 adapters is a separate supplemental research experiment. It does **not** qualify as 65 independently trained full-weight 45M models, does not count toward the target, and must never be reported as 65 completed division models. Adapter experiments require their own approval and are kept outside the qualifying training/release ledger.

A division specialist is the **shared backbone plus its active adapter and isolated retrieval/tool resources**. A 45M backbone plus a LoRA adapter is not exactly a 45M total-parameter model. Every run must report base parameter count, adapter parameter count, active parameter count, and total stored parameter count separately. Adapter size is measured from actual tensors, never assumed.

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

## Supplemental research stages and evidence

1. **Research preflight:** owner selects the tokenizer, architecture, data mix, seed, compute hardware, and budget. Any shared-backbone experiment is recorded as research only.
2. **Shared-core research training:** train only on records explicitly approved for shared-core reuse. Preserve train/validation/private-holdout separation and exact dataset/split hashes. Checkpoint and resume safely.
3. **Adapter research:** optional 65 isolated adapter experiments may be run only after hardware benchmarking and rights/compute approvals. Keep per-division optimizer/config/seed/checkpoint lineage separate. These runs do not satisfy or increment the independent full-weight 45M model count.
5. **Evaluation:** compare each division with its own pre-adaptation baseline and shared-core baseline on identical tasks. Include domain, general capability, safety, privacy, regression, retrieval/tool, latency, memory, throughput, and cost tests. Private holdouts never enter training, tuning, tokenizer fitting, or synthetic-data generation.
6. **Release review:** require checkpoint hashes, exact base revision, adapter tensor hashes, parameter counts, dataset and split hashes, tested commit, reproducible logs, benchmark results, model card, and independent review. Production promotion remains manual and separately approved.

Training records should retain the prompt/task, source references, concise solution summary, deterministic tool outputs, and test/evaluation results. Do not store private chain-of-thought traces as training targets.

## Compute policy

GitHub Actions should orchestrate validation, planning, small smoke tests, checkpoint integrity checks, and evaluation. Long-running pretraining and adapter fine-tuning should use an owner-controlled GPU runner or an explicitly approved low-cost GPU provider. Respect platform timeouts, concurrency, storage, and billing limits. Use bounded jobs, frequent checkpoints, resume support, and measured resource estimates. Never disguise GPU workloads as ordinary CI or evade runner limits.

No GPU is provisioned by this change. No training is automatically started. Paid compute requires a separate explicit budget approval.

## Truth and promotion states

The architecture, curriculum, and routing matrix are **proposals**, not evidence of trained models. A generated plan, successful CI run, synthetic fixture, or falling toy loss does not prove useful training. Keep model lifecycle states explicit: `PLANNED`, `DATA_BLOCKED`, `COMPUTE_BLOCKED`, `TRAINING`, `CHECKPOINTED`, `EVALUATED`, `INDEPENDENTLY_REVIEWED`, and `RELEASE_APPROVED`. Missing rights, hashes, holdout results, or approvals block promotion.
