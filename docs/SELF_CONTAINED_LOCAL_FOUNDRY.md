# Self-contained local tokenizer path

## Local setup

Install only the native scratch runtime dependencies:

```bash
python -m pip install -r stages/05_model_foundry/requirements-foundry-local.txt
```

This requirements file intentionally excludes Hugging Face libraries. The optional interoperability environment remains separate.

## What this change provides

DreamCo now has an owned, dependency-free byte tokenizer for scratch tokenizer artifacts:

- No `transformers`, `tokenizers`, `huggingface_hub`, or remote model endpoint is imported on the `local_byte` path.
- The tokenizer has stable special-token IDs and complete UTF-8 byte fallback.
- `train_tokenizer.py` defaults to `--backend local_byte` and writes a DreamCo-native `tokenizer.json` plus a provenance manifest.
- `pack_tokens.py` recognizes the native tokenizer format and packs signed train/validation shards without importing Transformers.
- Dataset signatures, run tickets, training/validation split separation, token budgets and shard signatures remain mandatory.

## Important limitation

The byte tokenizer is a deterministic byte-fallback tokenizer, not a learned BPE tokenizer. Its vocabulary reserves the configured 32k model vocabulary, but ordinary text is encoded using the 256 byte IDs plus the special tokens. The remaining vocabulary rows are reserved and are not used by this tokenizer.

This change removes Hugging Face libraries from tokenizer construction and token packing only. The current `train_weights.py` still uses Transformers/Trainer for model construction and optimizer execution. The native PyTorch scratch-model trainer is a separate next milestone; this PR does not claim that full weight training is already Hugging-Face-free.

`run_holdout_eval.py` now detects DreamCo-native checkpoints and performs deterministic local greedy inference using the same signed holdout-only dataset path, without importing Transformers. The native training backend explicitly reports `independent_verification: NOT_YET_ATTESTED` until that independent evaluator has actually run and produced evidence. Some model merge/export and release tools still use Transformers for interoperability, so release packaging remains the next Hugging-Face-free integration step. The optional `--backend huggingface` path remains for compatibility and model/tokenizer export. It is never selected implicitly by the default local scratch path.


## Execution boundary and platform support

The current native optimizer gate is Linux-only: every tokenizer build, token-packing operation, optimizer step, local holdout inference, and self-play process must run in a network namespace distinct from PID 1 with loopback as its only interface. The ticketed preparation and weight-training workflows wrap those operations in `unshare --net` on the protected self-hosted runner labels. If the runner cannot create and verify that namespace, the operation fails closed.

The code can select PyTorch MPS when available, but the current isolation guard explicitly rejects macOS hosts. Therefore this PR does **not** certify or enable native training directly on the user's Apple M5 laptop. Apple-host execution needs a separately reviewed macOS isolation adapter and verified host evidence before it can be enabled. Apple MLX is not implemented by this runtime and is marked future-only in the 45M policy. Do not bypass the isolation check to make a laptop run succeed.

GitHub-hosted CI runs unit/contract tests and compilation only. It does not train the 65 models, create production checkpoints, or prove that the protected self-hosted runner is online. A real training run still requires a per-division signed dataset authorization, run ticket, compute approval, isolated runner, actual tensor count, optimizer evidence, immutable checkpoint hashes, and private holdout evaluation.
