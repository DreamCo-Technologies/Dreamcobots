---
title: First-Model Race, everything we measure
category: language-arena
summary: Every test each language's model goes through, what it shows, and which ones run today.
---

# What we measure

Each language keeps every speed trick it is known for: NumPy for Python, `-O3 -march=native
-ffast-math` for C and C++, `target-cpu=native` for Rust, `-Ounchecked` for Swift, typed arrays
for JavaScript, `--release` and `unchecked(bounds, generation)` blocks for Blood. The one rule is that the answer must come out the same, so a trick that
changes the math doesn't count.

## Runs today (`race.py`)

| Test | What it shows | Who cares |
|---|---|---|
| Correct answer | Test loss matches Python to 6 decimals | Everyone: a fast wrong answer is worth nothing |
| Training time | Median of several runs | Cost of training |
| Speed vs fastest | How many times slower than the leader | Picking a language |
| Peak memory | Most memory the program used | Phones, small devices, cloud bills |
| CPU time | Total processor time | Cloud cost |
| Start-up and load | Time before work begins | Short jobs, serverless, command-line tools |
| Build time | Time to compile | How fast developers can try changes |
| Program size | Size of the built program | Shipping to devices and app stores |
| Lines of code | How much code the model took | How fast people can write and change it |
| Compiler warnings | Warnings while building | Code quality |
| Same every run | Same answer on every run | Trust and repeatability |
| Bad input safe | A missing file gives a clean error, not a crash | Safety |

## Next lanes (written into the plan, not run yet)

| Lane | How | Needs |
|---|---|---|
| GPU time and GPU memory | PyTorch/CUDA for Python, CUDA for C++, `wgpu` for Rust, Metal for Swift; read with `nvidia-smi` | A GPU: free Colab T4, or a GPU runner |
| Apple chips | Swift with Accelerate and Metal on a macOS runner | macOS runner (GitHub gives free minutes to public repos) |
| Energy per run | Intel RAPL counters (`/sys/class/powercap`), or `powermetrics` on Mac | Bare machine, not a shared cloud VM |
| Cost per run | CPU and GPU time x the runner's hourly price | Price table per runner |
| Many cores | Same job split over threads | Each language's thread tools |
| Model speed after training | Characters generated per second, and the wait for the first one | A `generate` mode in each model |
| Bigger models | Same race at 10x and 100x the size, up to the 54M design | More compute time |
| Open division | Each language picks its own model within the same time budget, judged on test loss | Rules for the time budget |
| Safety under attack | Fuzzing the input file | A fuzzer per language |
| Blood raw-memory version | Blood's own benchmarks read memory directly (`ptr_read_f64`) for speed; try that in the hot loops | A rewrite of Blood's model |

## Fairness rules

- Same data, same starting weights, same number of steps for everyone.
- Same machine for every language in one scoreboard. Never compare times from different machines.
- At least 5 runs, median reported, spread shown.
- A language whose tools aren't installed shows "not run", never a made-up number.
- Nothing is ever removed. Buddy keeps every language and routes each job to the current leader
  for what that job needs. The race runner writes its local routing file at arena/first_model_race/results/buddy_routing.json (ignored generated output); see the dated [2027-01-01 Linux routing receipt](results-2027-01-01-linux/buddy_routing.json), which is not a universal winner claim.

## How long before you can trust a winner

One scoreboard is one data point. Buddy should call a leader for a kind of job only after it has
won that category in most of at least 10 dated runs on the same kind of machine, with the gap
bigger than the run-to-run spread. On a daily schedule that is about 2 weeks for these tests.
The open division and bigger models take longer, because each run trains for longer.
