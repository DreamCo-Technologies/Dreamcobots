---
title: DreamCo native starter models
category: language-arena
summary: DreamCo's 54,342,144-parameter starter model built natively in Python, C, C++, Rust, Go, JavaScript, Swift and Blood, each checked against the others and measured.
---

# DreamCo native starter models

Each language package here builds DreamCo's starter model from scratch, in that language,
with no machine-learning library. Each has its own tokenizer, training engine (hand-written
backward pass), AdamW optimizer, inference, checkpoints, continual learning with a
regression guard, and benchmarks. The full size is the owner-approved APR-022 shape:
**54,342,144 parameters** (vocabulary 32,000, hidden 512, 12 layers, 8 heads, FFN 1,376).
The exact contract is in [SPEC.md](SPEC.md).

Every language must get the same answer as the Python reference. That is what makes a speed
or memory win mean something. `judge.py` checks it on every run and never assumes it.

## Status (run on 2027-01-01)

Full results: [local Linux, 2 cores](results-2027-01-01-linux/SCOREBOARD.md) (the numbers below),
plus GitHub Actions run 53171145739 at commit `69ab830`: [Linux, 4 cores, all 8 languages](results-2027-01-01-ci-linux/SCOREBOARD.md)
and [macOS on Apple silicon](results-2027-01-01-ci-macos/SCOREBOARD.md).

| Language | Job it is built for | Status |
|---|---|---|
| Python | AI research and training: the reference, with a gradient check | Repository-tested |
| C | Embedded and low-memory: one exact allocation, libc only, big-endian safe | Repository-tested |
| C++ | High performance: kernels on every core (no GPU kernels yet) | Repository-tested |
| Rust | Safe concurrency: `#![forbid(unsafe_code)]`, scoped threads | Repository-tested |
| Go | Distributed and backend: goroutines, plus `serve` (an offline HTTP model service) | Repository-tested |
| JavaScript | Browser and web AI: one core file runs in Node and in a web page ([browser.html](starter_models/javascript/browser.html)) | Repository-tested |
| Swift | Apple devices: Accelerate kernels on a Mac, plain loops elsewhere | Repository-tested in CI (macOS and Linux, run 53171145739) |
| Blood | Experimental language and compiler benchmarking | Repository-tested on the `conf` size only (see limits below) |

What the run showed:

- **Same answer.** After 20 training steps, every language's holdout loss matched Python to
  within 5e-8 (the rule allows 1e-3). Every tokenizer produced byte-identical merges.
- **Checkpoints transfer, measured.** A checkpoint written by any of Python, C, C++, Rust, Go
  or JavaScript gave the same loss when read by each of the others (36 of 36 pairs within
  1e-4). Checkpoints are standard `.safetensors` files.
- **Real learning on unseen text.** Held-out sentences never appear in training (a stable hash
  decides). On the `small` size (133,440 parameters, 200 steps), every language moved the
  weights by the same amount (L2 32.00). Holdout loss fell from 6.314 to 2.529, and next-token
  accuracy rose from 0.1% to 25.2%. By skill: math 25.9%, code 32.7%, logic 21.3%,
  language 5.4%, multi-step problems 29.5%. Language lags because its held-out words are
  words the model never saw.
- **Regression guard.** A new lesson mixed with the old training text, at a gentle rate, was
  kept: no old skill's loss rose by more than 0.004. The same update at twice the rate was
  refused, because an old skill rose 0.028 against a 0.02 limit (measured in an earlier run
  the same day). The lesson alone was refused (+0.576), and so was a harsh update (+12 to +13).
  Every verdict followed the rule and was saved only when it should have been.
- **Specialists inherit.** A `math-bot` trained from the base checkpoint records the base's
  SHA-256 as its parent, and its math holdout loss fell from 2.348 to 2.037.
- **Full size.** In all six languages run, the 54,342,144-parameter model builds, takes a
  real training step and fits in memory. One step on 64 tokens took 1.3 s in Python (NumPy's
  BLAS), 4.1 s in Rust, 4.6 s in C++, 5.8 s in Go, 8.4 s in C and 24.2 s in JavaScript.
  Peak memory was about 880 to 940 MB in Rust, C++, Go and JavaScript, 1.09 GB in C and
  2.36 GB in Python. C is plain single-threaded loops with no fast-math, which would break
  matching answers.
- **Swift and the machine matter.** On GitHub's Apple-silicon runner, Swift with Accelerate
  matched Python within 4.8e-8, passed every check, and took the full 54M step in **0.35 s**.
  That is the fastest of any language on any machine so far; Python took 2.56 s on the same
  Mac. On GitHub's 4-core Linux runner, with all eight languages including Blood and Swift's
  plain loops, the threaded kernels closed most of the gap to NumPy: Python 1.0 s, Rust 1.5 s,
  C++ 1.9 s. This is why Buddy's routing is read from each machine's own measurements.

**None of the 54M models is trained.** The full-size rows prove the shape builds, trains and
fits. Learning is proven on the small sizes only. Training the full model needs two things:
the owner's data approval (below) and many hours of compute.

## Training data and the rights check

- The evidence above uses **generated, rights-free practice text**
  ([curriculum/synthetic.py](starter_models/curriculum/synthetic.py)): arithmetic, tiny programs, if-then
  reasoning, word forms and multi-step word problems, each with its own held-out set.
- The bootcamp and all 121 courses in `config/bot-training-courses.json` come in through
  [curriculum/courses.py](starter_models/curriculum/courses.py). It uses the same rights check as every other
  training path (`tools/starter_model/rights.py`). Today it refuses and writes nothing,
  because `dreamco-first-party-2026-12-31` in `data/training/source_registry.json` is
  `PENDING_OWNER_APPROVAL`. Only the owner may change that.

```bash
python3 curriculum/courses.py list                    # the 121 courses
python3 curriculum/courses.py base OUT/               # the whole bootcamp, once approved
python3 curriculum/courses.py course domain-dreamlegal OUT/
```

## Run it

```bash
pip install numpy
python3 starter_models/judge.py                        # every language installed on this machine
python3 starter_models/judge.py --only python,rust --no-full
```

Each package is one program: `<program> <command> key=value ...` (see SPEC.md for the keys).

```bash
python3 python/starter.py gradcheck                   # proves the backward pass
./starter train preset=small data=train.tok eval=holdout.tok steps=200 out=base.safetensors
./starter train init=base.safetensors role=math-bot data=math.tok eval=math_holdout.tok steps=50 out=math.safetensors
./starter continual ckpt=base.safetensors data=new.tok guards=old1.tok,old2.tok steps=20 out=next.safetensors
./starter generate ckpt=base.safetensors bpe=small.bpe prompt="7 boxes of 3 pens is"
./starter bench preset=full                           # the 54,342,144-parameter model
go run ./go serve ckpt=base.safetensors bpe=small.bpe  # POST /generate on 127.0.0.1:8765
```

Build commands: C `cc -O2 -std=c11 -o starter c/starter.c -lm` · C++ `c++ -O2 -std=c++17 -pthread
-o starter cpp/starter.cpp` · Rust `cargo build --release --manifest-path rust/Cargo.toml` ·
Go `cd go && go build -o starter .` · JavaScript `node javascript/starter.mjs` · Swift
`swiftc -Ounchecked -o starter swift/Sources/Starter/main.swift` · Blood: see the
[First-Model Race README](../arena/first_model_race/README.md) for the pinned compiler.

## Honest limits

- **Energy is not measured.** The runner has no power counter, so the judge reports CPU
  seconds instead. It never reports an energy figure it did not measure.
- **GPU work** is not built. The C++ kernels are the place a GPU build would go.
- **Swift** was checked only in CI, because the local machine has no Swift toolchain. The
  daily `native-starter-models.yml` workflow builds it on macOS (Accelerate) and Linux (loops).
- **Blood today:** it computes in f64 and reads tokens as text. It can't save an exact
  checkpoint, since it has no binary file writing and `f64_to_string` keeps about 6 digits.
  It runs the `conf` size only, where 20 steps take about 11 s against about 35 ms in C. Blood
  compiles each `const` to a small function, so LLVM prints a debug-location warning for every
  use while building. The build still succeeds and the answers are right (Blood Lab test a18).
  An earlier version of this page called that a compiler bug; that was wrong.
- Generation after 200 small steps is still poor, but identical in every language.

## Files

| Path | What it is |
|---|---|
| `SPEC.md` | The contract every package follows |
| `judge.py` | Builds, checks and measures every language; writes SCOREBOARD.md, scoreboard.json, routing.json |
| `<language>/` | One native package per language |
| `curriculum/` | Rights-free practice text, and the rights-checked bridge to the bootcamp and courses |
| `results-2027-01-01-*/` | The runs quoted above (local Linux, CI Linux, CI macOS) |
| `../tests/test_native_starter_models.py` | Repository tests (APR-022 size, gradient check, guard rule, cross-language match) |

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_clean_room_rights.py](tests/test_clean_room_rights.py)
- [tests/test_starter_model_rights.py](tests/test_starter_model_rights.py)
