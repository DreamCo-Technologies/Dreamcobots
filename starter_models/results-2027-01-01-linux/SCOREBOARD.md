# Native starter model scoreboard

2027-01-01 16:38 UTC. Machine: Linux-6.18.44-fc-v5796-x86_64-with-glibc2.39, 2 cores. Data: generated, rights-free practice text (`starter_models/curriculum/synthetic.py`). Energy: not measured: this machine exposes no power counter (RAPL); CPU seconds are given instead.

## Same answer and learning

| Language | Status | Tokenizer same | Loss after 20 steps (conf) | Gap vs Python | small: holdout before -> after | small: accuracy | small: weight change | small: train s | small: peak MB |
|---|---|---|---|---|---|---|---|---|---|
| python | correct | yes | 5.024720 | 0.000000000 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 3.8 | 41.8 |
| c | correct | yes | 5.024720 | 0.000000008 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 27.6 | 26.8 |
| cpp | correct | yes | 5.024720 | 0.000000008 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 22.2 | 26.8 |
| rust | correct | yes | 5.024720 | 0.000000008 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 18.1 | 26.8 |
| go | correct | yes | 5.024720 | 0.000000002 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 22.3 | 26.8 |
| javascript | correct | yes | 5.024720 | 0.000000010 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 96.9 | 68.9 |
| swift | not run: tools not installed | - | - | - | - -> - | - -> - | - | - | - |
| blood | correct | - | 5.024720 | 0.000000049 | - -> - | - -> - | - | - | - |

## Regression guard and specialist bots

Each update trains a copy of the base model; it is kept only if no old skill's loss rises by more than 0.02 and the new lesson's loss falls. Worst guard = the largest rise in an old skill's loss.

| Language | Replay (new + old text) | New lesson only | New lesson, harsh rate | Verdicts follow the rule | Specialist inherits base | Math holdout: base -> math-bot |
|---|---|---|---|---|---|---|
| python | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +13.398) | yes | yes | 2.3482 -> 2.0371 |
| c | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.708) | yes | yes | 2.3482 -> 2.0371 |
| cpp | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.708) | yes | yes | 2.3482 -> 2.0371 |
| rust | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.708) | yes | yes | 2.3482 -> 2.0371 |
| go | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.044) | yes | yes | 2.3482 -> 2.0371 |
| javascript | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.837) | yes | yes | 2.3482 -> 2.0371 |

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
| python | 54,342,144 | 1,313.9 | 48.7 | 2,358.2 | 3.7 | - | AI research and training (reference, gradient check) |
| c | 54,342,144 | 8,361.0 | 7.7 | 1,086.4 | 8.7 | 50.8 | embedded and low-memory (one exact allocation, libc only) |
| cpp | 54,342,144 | 4,578.4 | 14.0 | 880.9 | 9.0 | 163.1 | high-performance (multithreaded kernels; GPU kernels not built yet) |
| rust | 54,342,144 | 4,061.6 | 15.8 | 879.7 | 7.6 | 725.4 | safe, reliable concurrency (no unsafe code, scoped threads) |
| go | 54,342,144 | 5,750.2 | 11.1 | 886.4 | 10.2 | 9,849.2 | distributed and backend (goroutines, built-in HTTP service) |
| javascript | 54,342,144 | 24,180.2 | 2.6 | 941.1 | 27.0 | - | browser and web AI (same core runs in a web page) |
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
