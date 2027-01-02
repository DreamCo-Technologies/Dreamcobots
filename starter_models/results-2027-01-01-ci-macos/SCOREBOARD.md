# Native starter model scoreboard

2027-01-01 17:11 UTC. Machine: macOS-15.8.3-arm64-arm-64bit-Mach-O, 3 cores. Data: generated, rights-free practice text (`starter_models/curriculum/synthetic.py`). Energy: not measured: this machine exposes no power counter (RAPL); CPU seconds are given instead.

## Same answer and learning

| Language | Status | Tokenizer same | Loss after 20 steps (conf) | Gap vs Python | small: holdout before -> after | small: accuracy | small: weight change | small: train s | small: peak MB |
|---|---|---|---|---|---|---|---|---|---|
| python | correct | yes | 5.024720 | 0.000000000 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 6.4 | 48.1 |
| c | correct | yes | 5.024720 | 0.000000019 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 10.6 | 5.4 |
| swift | correct | yes | 5.024720 | 0.000000048 | 6.314 -> 2.529 | 0.001 -> 0.252 | 32.00 | 3.7 | 9.2 |

## Regression guard and specialist bots

Each update trains a copy of the base model; it is kept only if no old skill's loss rises by more than 0.02 and the new lesson's loss falls. Worst guard = the largest rise in an old skill's loss.

| Language | Replay (new + old text) | New lesson only | New lesson, harsh rate | Verdicts follow the rule | Specialist inherits base | Math holdout: base -> math-bot |
|---|---|---|---|---|---|---|
| python | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +12.872) | yes | yes | 2.3482 -> 2.0371 |
| c | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +13.381) | yes | yes | 2.3482 -> 2.0371 |
| swift | kept (worst guard +0.004) | refused (worst guard +0.576) | refused (worst guard +14.067) | yes | yes | 2.3482 -> 2.0371 |

## Checkpoint transfer (rows wrote it, columns read it; measured, not assumed)

| Written by | c | python | swift |
|---|---|---|---|
| python | yes | yes | yes |
| c | yes | yes | yes |
| swift | yes | yes | yes |

## Full APR-022 size (54,342,144 parameters): one training step, seq 64

| Language | Parameters | Step ms | Tokens/s | Peak MB | CPU s | Program KB | Strength |
|---|---|---|---|---|---|---|---|
| python | 54,342,144 | 2,559.2 | 25.0 | 2,107.0 | 6.0 | - | AI research and training (reference, gradient check) |
| c | 54,342,144 | 4,210.7 | 15.2 | 1,085.3 | 4.4 | 83.3 | embedded and low-memory (one exact allocation, libc only) |
| swift | 54,342,144 | 349.2 | 183.3 | 889.2 | 0.8 | 170.4 | Apple devices and on-device intelligence (Accelerate kernels) |

## What Buddy should route where (from this run only)

- **train small fastest**: swift
- **train small least memory**: c
- **train small least cpu**: swift
- **full 54m step fastest**: swift
- **full 54m least memory**: swift
- **smallest program**: c
- **conf train fastest**: swift

## Failures

- none

The `full` row is one step on one sequence: it proves the 54M shape builds, trains and fits in memory, not that it has been trained. No language's 54M model is trained yet.

Copied from the job log of GitHub Actions run 53171145739, job 164653445128, at commit 69ab830038bf. The full scoreboard.json is in that run's artifact.
