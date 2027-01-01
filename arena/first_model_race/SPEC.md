---
title: DreamCo First-Model Race, contest rules
category: language-arena
summary: Rules that every language's first model follows so the race stays fair and every score can be checked.
---

# First-Model Race: contest rules

Each language builds the same small model in its own language. It may use any speed trick
its language is known for, but the math must stay the same. That way a win means the
language did the same job better, not that it got an easier job.

## Data

- `data/corpus.symbols`: one byte per character, each byte a symbol from 0 to 31.
  The text is DreamCo's own writing from the Dreamcobots `docs/` folder.
  The symbols are a to z = 0 to 25, space = 26, `.` = 27, `,` = 28, digit = 29, new line = 30, other = 31.
- `data/corpus.txt`: the same symbols, each stored as the letter with code `64 + s`, for languages
  whose strings can't hold a zero byte (Blood). `race.py` makes it from `corpus.symbols`.
- Training positions are `t = 4 .. 134999`. Test (holdout) positions are `t = 135000 .. N-1`.

## The model

A tiny neural language model that guesses the next character from the previous 4.

| Part | Size |
|---|---|
| Symbols `V` | 32 |
| Context `C` | 4 |
| Embedding `E` | 16 per symbol |
| Hidden layer `H` | 128, tanh |
| Output | 32, softmax |

For position `t`, the input is the 4 embeddings of `ids[t-4] .. ids[t-1]` joined into 64 numbers.
`hidden = tanh(x·W1 + b1)`, `logits = hidden·W2 + b2`. Loss is cross-entropy, in nats,
on `ids[t]`. Use 64-bit floats everywhere.

## Starting weights (identical for every language)

A 64-bit generator, with all arithmetic wrapping modulo 2^64:

```
s = 12345
next(): s = s * 6364136223846793005 + 1442695040888963407
        u = (s >> 11) / 2^53          # a number from 0 up to 1
```

Fill in this order, each value `(2u - 1) * scale`:
1. Embedding, `32 x 16`, row by row, scale 1.
2. `W1`, `64 x 128` (input by output), row by row, scale `1/sqrt(64)`.
3. `W2`, `128 x 32`, row by row, scale `1/sqrt(128)`.

Biases start at 0.

## Training

- 2 passes over the training positions, in order, in batches of 32:
  batch `k` covers `t = 4 + 32k .. 4 + 32k + 31`, for `k = 0 .. 4217`. That is 8,436 steps.
- Gradient is the batch mean. Plain gradient descent, learning rate 0.3.
  Work out every gradient first, then update every weight.
- The embedding gradient for slot `j` goes to the row of `ids[t-4+j]` (add up repeats).

## Output

After training, average the loss over every test position. Print one JSON line:

```json
{"holdout_loss": 2.123456789, "train_ms": 812.3, "steps": 8436}
```

A language that can't print 9 decimal places may print `"holdout_loss_e9"`, the loss in
billionths, rounded, instead.

`train_ms` covers training and testing only, not loading the file.

## How a run is judged

1. **Correct**: `holdout_loss` must match the Python reference to 6 decimal places.
   A mismatch means the math was changed, and the run does not count.
2. **Speed**: median `train_ms` over 5 runs.
3. **Memory**: peak memory of the process.
4. **Code size**: lines of code in the model file.

The race has two divisions:
- **Same Recipe** (this page): exact math, so the fight is over speed, memory and code.
- **Open**: each language picks its own model and tricks within the same time budget, and
  is judged on test loss. This is where each language's own first model is meant to grow.
