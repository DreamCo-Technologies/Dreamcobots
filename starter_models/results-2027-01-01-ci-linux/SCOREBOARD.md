# Native starter model scoreboard

2027-01-01 17:12 UTC. Machine: Linux-7.0.0-1018-aws-x86_64-with-glibc2.39, 4 cores. Data: generated, rights-free practice text (`starter_models/curriculum/synthetic.py`). Energy: not measured: this machine exposes no power counter (RAPL); CPU seconds are given instead.

## Same answer and learning

| Language | Status | Tokenizer same | Loss after 20 steps (conf) | Gap vs Python | small: holdout before -> after | small: accuracy | small: weight change | small: train s | small: peak MB |
|---|---|---|---|---|---|---|---|---|---|
| python | correct | yes | 5.024720 | 0.000000000 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 3.0 | 49.6 |
| c | correct | yes | 5.024720 | 0.000000025 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 17.4 | 27.2 |
| cpp | correct | yes | 5.024720 | 0.000000025 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 15.2 | 27.2 |
| rust | correct | yes | 5.024720 | 0.000000025 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 10.7 | 27.2 |
| go | correct | yes | 5.024720 | 0.000000034 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 13.0 | 27.2 |
| javascript | correct | yes | 5.024720 | 0.000000042 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 67.3 | 66.7 |
| swift | correct | yes | 5.024720 | 0.000000025 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 7.7 | 27.2 |
| blood | correct | - | 5.024720 | 0.000000082 | - -> - | - -> - | - | - | - |

## Regression guard and specialist bots

Each update trains a copy of the base model; it is kept only if no old skill's loss rises by more than 0.02 and the new lesson's loss falls. Worst guard = the largest rise in an old skill's loss.

| Language | Replay (new + old text) | New lesson only | New lesson, harsh rate | Verdicts follow the rule | Specialist inherits base | Math holdout: base -> math-bot |
|---|---|---|---|---|---|---|
| python | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +15.720) | yes | yes | 2.3482 -> 2.0371 |
| c | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.708) | yes | yes | 2.3482 -> 2.0371 |
| cpp | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.708) | yes | yes | 2.3482 -> 2.0371 |
| rust | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.708) | yes | yes | 2.3482 -> 2.0371 |
| go | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.044) | yes | yes | 2.3482 -> 2.0371 |
| javascript | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.837) | yes | yes | 2.3482 -> 2.0371 |
| swift | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.708) | yes | yes | 2.3482 -> 2.0371 |

## Checkpoint transfer (rows wrote it, columns read it; measured, not assumed)

| Written by | c | cpp | go | javascript | python | rust | swift |
|---|---|---|---|---|---|---|---|
| python | yes | yes | yes | yes | yes | yes | yes |
| c | yes | yes | yes | yes | yes | yes | yes |
| cpp | yes | yes | yes | yes | yes | yes | yes |
| rust | yes | yes | yes | yes | yes | yes | yes |
| go | yes | yes | yes | yes | yes | yes | yes |
| javascript | yes | yes | yes | yes | yes | yes | yes |
| swift | yes | yes | yes | yes | yes | yes | yes |

## Full APR-022 size (54,342,144 parameters): one training step, seq 64

| Language | Parameters | Step ms | Tokens/s | Peak MB | CPU s | Program KB | Strength |
|---|---|---|---|---|---|---|---|
| python | 54,342,144 | 1,027.6 | 62.3 | 2,437.1 | 4.2 | - | AI research and training (reference, gradient check) |
| c | 54,342,144 | 4,667.4 | 13.7 | 1,086.9 | 5.1 | 50.8 | embedded and low-memory (one exact allocation, libc only) |
| cpp | 54,342,144 | 1,938.7 | 33.0 | 881.3 | 7.1 | 163.1 | high-performance (multithreaded kernels; GPU kernels not built yet) |
| rust | 54,342,144 | 1,531.2 | 41.8 | 870.3 | 4.8 | 725.4 | safe, reliable concurrency (no unsafe code, scoped threads) |
| go | 54,342,144 | 2,460.3 | 26.0 | 885.1 | 8.1 | 7,987.4 | distributed and backend (goroutines, built-in HTTP service) |
| javascript | 54,342,144 | 15,723.9 | 4.1 | 934.2 | 17.9 | - | browser and web AI (same core runs in a web page) |
| swift | 54,342,144 | 3,192.6 | 20.0 | 894.6 | 3.6 | 159.1 | Apple devices and on-device intelligence (Accelerate kernels) |
| blood | - | - | - | - | - | 235.0 | experimental language and compiler benchmarking |

## What Buddy should route where (from this run only)

- **train small fastest**: python
- **train small least memory**: c
- **train small least cpu**: swift
- **full 54m step fastest**: python
- **full 54m least memory**: rust
- **smallest program**: c
- **conf train fastest**: rust

## Failures

- none

The `full` row is one step on one sequence: it proves the 54M shape builds, trains and fits in memory, not that it has been trained. No language's 54M model is trained yet.

Copied from the job log of GitHub Actions run 53171145739, job 164653445332, at commit 69ab830038bf. The full scoreboard.json is in that run's artifact.
