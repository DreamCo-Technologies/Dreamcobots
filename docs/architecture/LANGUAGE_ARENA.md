# DreamCo 4-Language Training Arena

**Status:** Implemented harness + starter challenge RE-BIN-001 (repository-tested when CI is green).  
**Not:** Model weight training, production certification, or third-party reverse engineering.

## Purpose

Buddy needs **evidence**, not opinions, when choosing among Python, C, Rust, and Swift for a task class. The arena:

1. Runs identical challenge payloads in isolated temp directories.
2. Measures compile success, contract pass/fail, wall time, peak RSS (when `/usr/bin/time` is available), and artifact size.
3. Stores rows in `artifacts/telemetry/buddy_evidence.db` (`language_arena_runs`).
4. Optionally appends a **curriculum trajectory** for the winner to `data/bootcamp/arena_winners_sft.jsonl` with `training_status: CURRICULUM_ONLY_NOT_WEIGHT_TRAINED`.

## Language owners

| Language | Specialist repository |
|----------|------------------------|
| Python | `DreamCo-Technologies/Dreamcobots` |
| C | `DreamCo-Technologies/dreamco-c-embedded` |
| Rust | `DreamCo-Technologies/dreamco-rust-runtime` |
| Swift | `DreamCo-Technologies/dreamco-swift-platform` |

Missing toolchains record `TOOLCHAIN_UNAVAILABLE` — never a fake pass.

## Tracks

| Track | Scope |
|-------|--------|
| `vibe_coding` | Implement a specified transform/parser under a public contract |
| `reverse_engineering` | Clean-room decode of **DreamCo-owned or explicitly authorized** formats into schemas |

### Reverse-engineering policy

Aligned with `tools/buddy_reverse_engineering.py`:

- Authorization required for non-owned targets.
- Findings need claim, evidence, limitations.
- Research-only until separate training approval.
- **Forbidden:** cracking third-party products, license bypass, unauthorized binary exploitation.

RE-BIN-001 uses the DreamCo telemetry layout:

`[MAGIC:2B='DC'][DIVISION_ID:1B][STATUS:1B][PAYLOAD_LEN:2B BE]`

## Runner

```bash
python3 scripts/run_re_arena_demo.py
```

Workflow: `.github/workflows/language_arena.yml` (Linux: Python/C/Rust; macOS: Swift).

## Scoring

- Pass contract: base **60**
- Speed component: up to **25** (decays with `exec_ms`)
- Memory component: up to **15** (decays with `peak_rss_kb`)
- Fail after compile: **10**; fail without compile: **0**

## What this does *not* prove

- 120 divisions are production-ready or weight-trained
- Specialist repos are competitively superior overall from one challenge
- SFT JSONL rows are optimized model weights

Expand with more challenges only after RE-BIN-001 is green on exact-head CI.
