# Native starter model scoreboard

2027-01-01 16:00 UTC. Machine: Linux-6.18.44-fc-v5796-x86_64-with-glibc2.39, 2 cores. Data: generated, rights-free practice text (`curriculum/synthetic.py`). Energy: not measured: this machine exposes no power counter (RAPL); CPU seconds are given instead.

## Same answer and learning

| Language | Status | Tokenizer same | Loss after 20 steps (conf) | Gap vs Python | small: holdout before -> after | small: accuracy | small: weight change | small: train s | small: peak MB |
|---|---|---|---|---|---|---|---|---|---|
| python | correct | yes | 5.022281 | 0.000000000 | 6.277 -> 1.682 | 0.002 -> 0.448 | 30.94 | 3.5 | 41.8 |
| c | correct | yes | 5.022281 | 0.000000000 | 6.277 -> 1.682 | 0.002 -> 0.448 | 30.94 | 28.0 | 26.6 |
| cpp | correct | yes | 5.022281 | 0.000000000 | 6.277 -> 1.682 | 0.002 -> 0.448 | 30.94 | 23.2 | 26.6 |
| rust | correct | yes | 5.022281 | 0.000000000 | 6.277 -> 1.682 | 0.002 -> 0.448 | 30.94 | 20.6 | 26.6 |
| go | correct | yes | 5.022281 | 0.000000016 | 6.277 -> 1.682 | 0.002 -> 0.448 | 30.94 | 27.3 | 26.6 |
| javascript | correct | yes | 5.022281 | 0.000000005 | 6.277 -> 1.682 | 0.002 -> 0.448 | 30.94 | 99.2 | 69.8 |
| swift | not run: tools not installed | - | - | - | - -> - | - -> - | - | - | - |
| blood | correct | - | 5.022281 | 0.000000038 | - -> - | - -> - | - | - | - |

## Regression guard and specialist bots

Each update trains a copy of the base model; it is kept only if no old skill's loss rises by more than 0.02 and the new lesson's loss falls. Worst guard = the largest rise in an old skill's loss.

| Language | Replay (new + old text) | New lesson only | New lesson, harsh rate | Verdicts follow the rule | Specialist inherits base | Math holdout: base -> math-bot |
|---|---|---|---|---|---|---|
| python | kept (worst guard +0.009) | refused (worst guard +0.570) | refused (worst guard +13.186) | yes | yes | 2.318 -> 2.0131 |
| c | kept (worst guard +0.009) | refused (worst guard +0.570) | refused (worst guard +15.519) | yes | yes | 2.318 -> 2.0131 |
| cpp | kept (worst guard +0.009) | refused (worst guard +0.570) | refused (worst guard +15.519) | yes | yes | 2.318 -> 2.0131 |
| rust | kept (worst guard +0.009) | refused (worst guard +0.570) | refused (worst guard +15.519) | yes | yes | 2.318 -> 2.0131 |
| go | kept (worst guard +0.009) | refused (worst guard +0.570) | refused (worst guard +16.943) | yes | yes | 2.318 -> 2.0131 |
| javascript | kept (worst guard +0.009) | refused (worst guard +0.570) | refused (worst guard +11.459) | yes | yes | 2.318 -> 2.0131 |

## Checkpoint transfer (rows wrote it, columns read it; measured, not assumed)

| Written by | c | cpp | go | javascript | python | rust |
|---|---|---|---|---|---|---|
| python | yes | yes | yes | yes | yes | yes |
| c | yes | yes | yes | yes | yes | yes |
| cpp | yes | yes | yes | yes | yes | yes |
| rust | yes | yes | yes | yes | yes | yes |
| go | yes | yes | yes | yes | yes | yes |
| javascript | yes | yes | yes | yes | yes | yes |

## Full APR-022 size (54,342,144 parameters): one training step, seq 64

| Language | Parameters | Step ms | Tokens/s | Peak MB | CPU s | Program KB | Strength |
|---|---|---|---|---|---|---|---|
| python | 54,342,144 | 1,356.2 | 47.2 | 2,358.2 | 3.7 | - | AI research and training (reference, gradient check) |
| c | 54,342,144 | 8,374.3 | 7.6 | 1,086.5 | 8.7 | 50.8 | embedded and low-memory (one exact allocation, libc only) |
| cpp | 54,342,144 | 4,600.9 | 13.9 | 880.9 | 9.0 | 163.1 | high-performance (multithreaded kernels; GPU kernels not built yet) |
| rust | 54,342,144 | 4,074.3 | 15.7 | 879.6 | 7.6 | 725.4 | safe, reliable concurrency (no unsafe code, scoped threads) |
| go | 54,342,144 | 5,627.7 | 11.4 | 886.6 | 10.5 | 9,849.2 | distributed and backend (goroutines, built-in HTTP service) |
| javascript | 54,342,144 | 23,707.2 | 2.7 | 934.9 | 26.5 | - | browser and web AI (same core runs in a web page) |
| swift | - | - | - | - | - | - | Apple devices and on-device intelligence (Accelerate kernels) |
| blood | - | - | - | - | - | 235.0 | experimental language and compiler benchmarking |

## What Buddy should route where (from this run only)

- **train small fastest**: python
- **train small least memory**: c
- **train small least cpu**: python
- **full 54m step fastest**: python
- **full 54m least memory**: rust
- **smallest program**: c
- **conf train fastest**: rust

## Failures

- none

The `full` row is one step on one sequence: it proves the 54M shape builds, trains and fits in memory, not that it has been trained. No language's 54M model is trained yet.
