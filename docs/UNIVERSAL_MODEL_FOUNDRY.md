# Universal Model Foundry: family routing and capability boundaries

## Purpose

Buddy should be able to plan and orchestrate model engineering across an extensible set of architecture families. “Universal” means a plugin architecture that can add new families without rewriting the orchestrator; it does not mean every architecture already has a production trainer or that every job fits a free CPU runner.

The machine-readable family catalog is `config/universal-model-family-registry.json`. The plan-only CLI is:

```bash
python scripts/universal_model_router.py --list-families
python scripts/universal_model_router.py --family causal_llm --model-id buddy-domain-candidate --hardware auto
python scripts/universal_model_router.py --family vision --model-id buddy-vision-candidate --hardware gpu
```

Exit code 0 means a repository training adapter was found and a plan can be reviewed. Exit code 2 means the request is blocked because an adapter is missing or the family is unknown. Neither result starts a training job.

## Current repository-backed boundary

The repository contains a signed-manifest, run-ticket-gated causal language-model training path at `stages/05_model_foundry/train_weights.py`. It supports the methods documented in the Foundry recipes and code. Actual execution still requires the exact signed rights and data manifests, pinned base-model/tokenizer revisions, approved compute budget, configured worker, and independent holdout evaluation.

The registry includes encoder/embedding, seq2seq, state-space, vision, multimodal, audio/speech, diffusion, tabular/time-series, reinforcement-learning, graph, and recommender families as routing targets. These are family definitions, not claims that production training adapters exist. Until an adapter is implemented and tested, the CLI blocks execution for that family.

## Adapter contract

Every family adapter must implement:

1. `validate_spec`: validate architecture, tensor shapes, tokenizer/processor, objectives and supported methods.
2. `preflight_data`: verify signed manifests, per-record provenance, rights, privacy, deduplication, contamination and train/validation/holdout isolation.
3. `estimate_resources`: estimate accelerator type/count, VRAM, host RAM, storage, wall time and cost; reject infeasible plans.
4. `train`: require a valid run ticket and enforce hard token/step/time/cost limits.
5. `evaluate`: use frozen validation and untouched private holdout sets, task-specific metrics, safety tests and baseline comparisons.
6. `export`: write only formats supported by the actual backend and verify load/round-trip behavior.
7. `write_model_card`: record hashes, exact revisions, licenses, data lineage, hardware, cost, metrics, limitations and intended use.

A family is not marked executable merely because its architecture name appears in the registry. It becomes executable only after its adapter, tests, smoke run, checkpoint round-trip, resource-limit checks and evidence are present.

## Training resources and routing

Buddy should rank resources in this order:

- DreamCo-owned or commissioned content with verified assignment and explicit training permission.
- User-contributed content only within the user's recorded consent scope.
- Third-party datasets/models only after item-level license, terms, privacy and commercial-use review.
- Public documentation and reference material as study/reference-only unless training rights are separately established.

A Hugging Face dataset card, public URL, permissive-looking license label, or successful download is not by itself permission to train or redistribute. The existing provenance policy and signed DatasetHub/Foundry manifests remain authoritative.

For compute, choose local CPU for small tests and preprocessing; a compatible GPU worker for training; and provider-neutral scheduling only after current price, quota, region, storage and budget approval are verified. GitHub-hosted free runners are for CI and lightweight checks, not a universal GPU training service. Never silently spend money or provision cloud resources.

## Trust and release

Every real run must bind together source commit, recipe hash, dataset manifest hash, tokenizer/base-model revision, run-ticket ID, worker identity, hardware, duration, actual cost, checkpoint hash and evaluation evidence. Holdout data must not be used for training, prompt tuning or checkpoint selection. Promotion requires independent evaluation, no critical safety regression, rollback evidence, and human release approval.

## Roadmap

1. Keep the existing causal-LM path as the first reference adapter.
2. Add encoder/embedding and seq2seq adapters with ONNX round-trip tests.
3. Add vision and audio adapters with modality-specific processors and datasets.
4. Add state-space, diffusion, tabular/time-series, graph, recommender and RL adapters.
5. Add multimodal composition only after component adapters and cross-modal evaluation are reliable.
6. Add cross-repository deployment through versioned signed artifact manifests; never mark a specialist repository healthy until it verifies the artifact and runs its own smoke tests.

Do not advertise frontier competitiveness, commercial sellability, universal format support, or completed training without reproducible evidence for the exact model revision.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_universal_capability_benchmark.py](tools/build_universal_capability_benchmark.py)
- [buddy/learning/model_foundry.py](buddy/learning/model_foundry.py)
- [website/model-foundry.html](website/model-foundry.html)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_model_foundry.py](tests/test_dreamco_model_foundry.py)
- [tests/test_dreamco_model_foundry_workflow.py](tests/test_dreamco_model_foundry_workflow.py)
- [tests/test_model_foundry.py](tests/test_model_foundry.py)
