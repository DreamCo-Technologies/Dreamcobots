# 65 Independent DreamCo 45M Division Models

## Target

The canonical `config/masterbot-65-registry.json` is the source of truth. The generator creates exactly one uniquely identified scratch-model recipe for each of its 65 divisions. Every recipe targets a full, independently initialized 45-million-parameter decoder-only model. Shared training code is allowed; shared trainable model weights are not.

The generated recipes use the v2 contract so they cannot accidentally be passed to the existing v1 Transformers-based trainer. Each model has its own model ID, division ID, tokenizer destination, artifact directory, seed, and checkpoint identity. The signed source manifest is shared, but every dataset entry and every JSONL record must carry the exact lane `division_id`; the reader rejects untagged or mismatched rows.

## Exact 45,000,000-parameter architecture contract

The canonical policy specifies a bias-free decoder with tied embeddings, parameter-free rotary positions, RMSNorm, hidden size 576, 12 layers, 8 attention heads, intermediate size 1,394, and vocabulary size 268. The deterministic architecture formula is:

`vocab_size × hidden_size + layers × (4 × hidden_size² + 3 × hidden_size × intermediate_size + norms_per_layer × hidden_size) + final_norm × hidden_size`

With `vocab_size=268`, `hidden_size=576`, `layers=12`, `intermediate_size=1394`, `norms_per_layer=2`, and `final_norm=1`, this resolves to exactly 45,000,000 parameters. The recipe generator calculates this value and rejects policy drift. CI also instantiates the native model factory and independently counts exactly 45,000,000 tensors. A separate synthetic CPU smoke test performs one optimizer step and verifies changed weights, finite losses, and checkpoint/optimizer hashes. These tests prove the native architecture and one-step execution path, not a division model trained on authorized production data.

## Offline requirement

The implemented training runtime is native PyTorch with CPU, CUDA, and PyTorch MPS device-selection paths. CPU smoke tests are present; CUDA and Apple Silicon MPS hardware execution have not yet been independently verified. Apple MLX is not implemented and is not an accepted execution backend. Hugging Face Hub, Transformers, Tokenizers, Datasets, TRL, and PEFT are prohibited runtime dependencies. Hugging Face may be used only as an optional export destination after local training and release review.

All dependencies, authorized datasets, tokenizer artifacts, and run tickets must be staged before training. For recipe-v2 optimizer execution, the CLI fails closed unless `/proc/self/ns/net` differs from `/proc/1/ns/net` and the process sees only the loopback interface. The protected workflow separately checks that external TCP is blocked, then launches the trainer inside `unshare --net`. Synthetic direct-function CI tests are not network-isolated and correctly record `network_access: not_verified`; only the ticketed isolated CLI run may record `network_access: denied`.

## Important current boundary

This PR implements the native PyTorch runtime, local tokenizer/packing path, signed manifest and shard verification, per-division recipe generation, ticketed preparation/training workflow contracts, and independent holdout evaluation tooling. It does not provision the protected runner, supply owner-controlled signing keys, approve 65 datasets, issue 65 run tickets, execute the 65 division runs, or certify the models. Generated recipe status now reflects that the native runtime is implemented; each lane remains blocked until a rights-cleared signed dataset, its own run ticket, compute approval, and independent holdout evidence are present.

A 65-model claim is permitted only after 65 independent checkpoint manifests prove their exact parameter counts, distinct weight hashes, division-specific dataset lineage, optimizer updates, and independent holdout results.

## Current data authorization blocker (2026-12-02)

The repository currently has no approved source data to train on: `config/authorized-training-datasets/manifest.json` contains an empty `datasets` list, and the signed runtime manifest expected by the ticketed workflows (`data/clean_room/authorization_manifest.json`) is not present in the repository. Therefore no qualifying 65-lane training run can start yet. Do not manufacture approvals, signatures, or synthetic data receipts.

To unblock a lane, the owner must stage rights-cleared JSONL data, tag every dataset entry and every record with the same `division_id`, record license/policy decision/split/hash provenance, sign the source manifest with the owner-controlled key, provide the public verification key through the protected GitHub environment, and issue that lane's run ticket plus compute approval. The protected Linux runner must also be configured. The pipeline now rejects untagged or mismatched data rather than allowing cross-division mixing.


## Initial parallel training capacity

The canonical offline policy caps the initial Foundry queue at **20 parallel jobs**. The provider-neutral scheduler plans no more than 20 simultaneous worker slots even if an offer inventory advertises more capacity; remaining eligible jobs are queued on those slots. The queue report records the configured ceiling, available slots, and observed peak planned concurrency.

This is a plan only. It does not provision workers, start training, authorize spending, or override the per-division signed dataset, run-ticket, and compute-approval gates. The 65 independent model recipes remain separate; 20 is the initial concurrency ceiling, not a reduction in model count.
