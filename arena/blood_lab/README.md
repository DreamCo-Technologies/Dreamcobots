# DreamCo Blood Lab

Tests what the [Blood language](https://github.com/jkindrix/blood) says it can do against
what it really does, with extra tests for AI work.

**First run: 2026-12-31, Linux x86-64, Blood commit `3ceccbd`.** Results are in
`results-2026-12-31-linux/REPORT.md`:

- 21 of 21 things Blood says work are TRUE.
- 11 of 11 gaps Blood admits to are still there (HONEST GAP).
- 16 of 17 AI tests pass (CAN DO), including training a small neural net, attention,
  softmax, tokenizing, memory search and gating an agent's tool calls. The one miss
  is a new bug, not in Blood's known-limitations list: a 32-bit decimal constant that
  isn't exact in 32 bits (like `5.166666f32`) makes the compiler write code LLVM rejects.
- Speed, multiplying two 160 x 160 tables: C 0.8 ms, Blood 39 ms, Python 419 ms.

Added 2027-01-01: `a18`, a constant built from other constants, as model sizes are written
(`starter_models/blood`). It builds and prints the right answer, but because Blood compiles
each constant to a small function, LLVM prints a debug-location warning for every use.
It is a warning, not a bug; it is not in the first run's results above.

Blood also runs DreamCo's first model in the First-Model Race (`../first_model_race`).

Blood is made by Justin Kindrix (`jkindrix/blood`, MIT or Apache-2.0), not by DreamCo.
Its author calls it a research compiler that is not ready for production.

## Run it

Needs Linux (x86-64), Python 3 and LLVM 18.

```bash
git clone https://github.com/jkindrix/blood blood-upstream
git -C blood-upstream checkout 3ceccbd2d0a57d43bf6d45a197fdc90d553eddf2
python3 check_answers.py      # are our answer keys right?
python3 selftest.py           # does the tester itself work?
python3 run_tests.py --blood-repo blood-upstream --bench
```

The compiler is a prebuilt program from that project. Run it in a sandbox.

## What is tested

| Folder | Tests | Question |
|---|---|---|
| `tests/ai` | 18 | Can it train, predict, search, tokenize and control tools? |
| `tests/language` | 19 | Do the features it calls working really work? |
| `tests/gaps` | 11 | Are the gaps it admits to still there? |
| `bench` | 1 | How fast is it next to C and Python on the same job? |

## Verdicts

- **TRUE / NOT TRUE**: Blood says it works, and it did or didn't.
- **CAN DO / CAN'T DO**: Blood makes no claim, so this is our own finding.
- **HONEST GAP**: Blood says it's missing, and it is.
- **BETTER THAN SAID**: Blood says it's missing, but it worked.
- **CHECK TEST**: it failed in an unexpected way. Our test may be wrong, so don't blame Blood yet.

Buddy can read `results/results.json`.

## Not tested, because Blood does not offer it

Async, channels, mutexes, atomics and choosing plain functions by type at run time.
The Blood docs list all of these as not implemented.

## Add a test

Copy a file in `tests/ai`, then change the program and the lines at the top. `WANT:` is one
expected line of output. Add the answer to `check_answers.py` too.
