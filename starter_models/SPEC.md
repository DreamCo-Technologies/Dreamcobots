---
title: DreamCo native starter model, shared contract
category: language-arena
summary: The exact model, tokenizer, training engine, optimizer, checkpoint and command contract that every language's native starter model follows.
---

# DreamCo native starter model: shared contract

Every language package under `starter_models/<language>/` builds the same model from scratch,
in its own language, with no machine-learning library. Python is the reference. A package
counts only when `judge.py` shows it gets the same answer as Python. Speed tricks are allowed;
changing the math is not.

The full size is APR-022 (`config/model-architecture-decision.json`): **54,342,144 trainable
parameters**. Do not change it without the owner.

## Sizes

| Preset | vocab V | dim d | layers L | heads | FFN f | seq T | batch B | Use |
|---|---|---|---|---|---|---|---|---|
| `conf` | 300 | 32 | 2 | 4 | 48 | 16 | 2 | Same-answer check across languages |
| `small` | 512 | 64 | 2 | 4 | 176 | 64 | 8 | Learning evidence on a laptop or free runner |
| `full` | 32000 | 512 | 12 | 8 | 1376 | 64 | 1 | APR-022; parameter count, memory and step timing |

`V` is the tokenizer's vocabulary (256 bytes plus merges), so the tokenizer for a preset is
trained to exactly `V` entries. Head size is `d / heads`.

Parameter count: `V*d + L*(4*d*d + 3*d*f + 2*d) + d`. For `full` that is 54,342,144.

## Parameters: one flat float32 buffer, in this order

1. `embed` `[V][d]` (also the output layer: tied)
2. For each layer `l`: `attn_norm [d]`, `wq [d][d]`, `wk [d][d]`, `wv [d][d]`, `wo [d][d]`,
   `mlp_norm [d]`, `wg [d][f]`, `wu [d][f]`, `wd [f][d]`
3. `final_norm [d]`

Matrices are `[in][out]`, row by row. No biases.

## Starting weights (identical in every language)

A 64-bit generator, all arithmetic wrapping modulo 2^64, seed 12345 unless `seed=` is given:

```
next(): s = s * 6364136223846793005 + 1442695040888963407
        u = (s >> 11) / 2^53
value = (2u - 1) * scale, rounded to float32
```

Walk the buffer in order. Norm gains are set to 1 and do not use the generator. Scales:
`embed` 0.1; `wq wk wv wo wg wu` `1/sqrt(d)`; `wd` `1/sqrt(f)`.

## Forward pass, one sequence of `T` input tokens

```
x = embed[ids[t]]                                  # [T][d]
for each layer:
    h  = rmsnorm(x) * attn_norm                    # rmsnorm(x) = x / sqrt(mean(x^2) + 1e-5)
    q, k, v = h·wq, h·wk, h·wv
    rotate q and k (RoPE) per head: for i < hs/2, angle = t * 10000^(-2i/hs),
        (a, b) = (q[i], q[i + hs/2])  ->  (a cos - b sin, a sin + b cos)
    per head: score[t][u] = q_t·k_u / sqrt(hs) for u <= t; p = softmax over u; att_t = sum p v_u
    x = x + att·wo
    h2 = rmsnorm(x) * mlp_norm
    a, b = h2·wg, h2·wu
    x = x + (silu(a) * b)·wd                       # silu(a) = a / (1 + e^-a)
logits = (rmsnorm(x) * final_norm)·embedᵀ          # [T][V]
loss = cross-entropy of logits[t] against ids[t+1], in nats
```

Subtract the row maximum before every softmax.

## Training

- Data is a `.tok` file: token ids as little-endian uint16.
- Step `s`, batch item `b`: the window starts at `((s*B + b) * T) mod (N - T - 1)` and holds
  `T + 1` tokens (`T` inputs, the next `T` as targets).
- Loss is the mean over `B*T` targets. Work out every gradient for the batch, then update.
- Gradient clipping: global L2 norm 1.0 (`coef = min(1, 1 / (norm + 1e-6))`).
- AdamW: beta1 0.9, beta2 0.95, eps 1e-8, weight decay 0.1 on everything except the three
  kinds of norm gain. Step `t` counts from 1; learning rate `lr * min(1, t / warmup)`.
  `p -= lr_t * (mhat / (sqrt(vhat) + eps) + wd * p)`. Defaults: `lr=0.003 warmup=10`.
- `init=<checkpoint>` starts from saved weights (this is how a specialist bot inherits a
  parent); otherwise use the starting weights above.

## Evaluation

Windows start at `0, T, 2T, ...` while a full `T + 1` window fits, at most `windows=` of them
(default 64). Report mean loss and accuracy (the share of targets where the largest logit is
the right token; ties go to the lowest id).

## Tokenizer: byte-level BPE

- Training: start with the text as bytes (ids 0-255). Repeat until the vocabulary has `V`
  entries: count every adjacent pair, take the most frequent (ties: smallest left id, then
  smallest right id), give it the next id, and replace its matches left to right without
  overlap. Stop early if no pair appears twice.
- File (`.bpe`): first line `dcbpe 1`, then one line per merge, `left right` as decimal ids.
  Merge `n` makes id `256 + n`.
- Encoding applies the merges in file order the same way. Decoding writes each id's bytes.

## Checkpoint: safetensors

A standard `.safetensors` file (8-byte little-endian header length, JSON header, data), so any
safetensors reader can open it. Tensors, in buffer order, all `F32`, little-endian:
`embed`, `layers.<l>.attn_norm`, `layers.<l>.wq` ... `layers.<l>.wd`, `final_norm`.
`__metadata__` holds strings only: `format` = `dreamco.starter.v1`, `vocab`, `dim`, `layers`,
`heads`, `ffn`, `seq`, `step`, `language` (who wrote it), `parent` (the SHA-256 of the
checkpoint it started from, or `none`) and `role` (for example `base` or a bot name).

Readers must check the format, the sizes and every `data_offsets` entry before trusting the
data, and refuse the file otherwise.

## Commands

Every package builds one program, run as `<program> <command> key=value ...`. Each command
prints one JSON line on success and exits 0; on any error it prints a message to stderr and
exits non-zero.

| Command | Keys | Prints |
|---|---|---|
| `bpe-train` | `text vocab out` | `merges, vocab, sha256` of the `.bpe` file |
| `encode` | `bpe text out` | `tokens` |
| `train` | `preset data eval steps out` + optional `init lr warmup seed role` | `params, steps, loss_first, loss_last, eval_before, eval_after, acc_before, acc_after, weight_delta_l2, train_ms, tokens_per_s` |
| `eval` | `ckpt data` + optional `windows` | `loss, accuracy, windows` |
| `generate` | `ckpt bpe prompt` + optional `tokens` (default 16) | `text` (greedy) |
| `continual` | `ckpt data guards steps out` + optional `tol lr` | `accepted, guards_before, guards_after, new_before, new_after` |
| `bench` | `preset` | `params, param_bytes, train_state_bytes, step_ms, tokens_per_s` |

`weight_delta_l2` is the L2 norm of (final weights minus starting weights). It must be above
zero for a training run to count as evidence.

`continual` trains a copy of `ckpt` on `data`, then checks every guard set (comma-separated
`.tok` files holding what the model already knew). It writes `out` only if no guard's loss
rose by more than `tol` (default 0.02 nats) and the new data's loss fell. Otherwise it prints
`accepted: false` and leaves the old checkpoint as the one to use. This is the regression
protection: a new lesson may never silently cost an old one.

## What the judge checks

`python3 starter_models/judge.py` builds and runs every language whose tools are installed:

1. Tokenizer: every language's merges match Python's (same SHA-256).
2. Same answer: on `conf`, every language's loss after 20 steps matches Python's within 1e-3.
3. Transfer: a checkpoint saved by each language is evaluated by every other language, and
   the losses must agree within 1e-4. This is measured, never assumed.
4. Learning: on `small`, weights change and the holdout loss falls.
5. Regression guard: an accepted and a rejected `continual` update behave as stated.
6. Benchmarks: speed, peak memory, CPU time, program size, and the `full` 54,342,144
   parameter count, memory need and one training step time.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/customer-model-tenant-contract.ts](shared/customer-model-tenant-contract.ts)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
