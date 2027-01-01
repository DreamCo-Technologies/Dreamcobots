---
title: DreamCo First-Model Race
category: language-arena
summary: Every DreamCo language repo builds the same first model, and Buddy measures which language is best at which job.
---

# DreamCo First-Model Race

Python, C, C++, Rust, Go, JavaScript, Swift and Blood each build DreamCo's first model in their own
language, with every speed trick that language is known for. They all start from the same
weights, train on the same DreamCo writing, and must reach exactly the same answer. Then the
race measures who did it fastest, smallest and simplest, so Buddy can send each job to the
language that is best at it. No language is ever removed.

## Run it

```bash
pip install numpy            # Python's speed trick
python3 race.py --runs 5     # builds, runs and judges every language installed
```

Results go to `results/`:
- `SCOREBOARD.md` for people
- `scoreboard.json` with every number
- `buddy_routing.json`, which language Buddy should use for each kind of job

A language whose tools aren't installed shows "not run". The GitHub workflow runs Linux every
day and adds a Mac run for Swift.

Blood has no installer. Clone github.com/jkindrix/blood into `blood-upstream/` (or set
`BLOOD_HOME`), and install LLVM 18. Blood reads `data/corpus.txt`, the same symbols stored as
letters, because its strings can't hold a zero byte yet. Blood takes minutes per run today, so
the race runs it once.

## Files

| Path | What it is |
|---|---|
| `SPEC.md` | The exact rules and model every language follows |
| `METRICS.md` | Everything measured now, and the next tests (GPU, energy, cost, bigger models) |
| `contenders/<language>/` | Each language's first model |
| `data/corpus.bin` | The training text: DreamCo's own docs, one symbol per character |
| `race.py` | The judge |
| `REPO_CHECKS.md` | Does each language repo's own test suite pass? |

## Add a language

Add `contenders/<name>/`, follow `SPEC.md`, and add one line to `CONTENDERS` in `race.py`.
It counts once its test loss matches Python's.
