# DreamCo 4-Language Competitive Training Arena

**Lifecycle:** Implemented + repository unit tests in this PR; full matrix repository-tested when `language_arena` workflow is green on exact head.  
**Not:** Live-verified production service, model weight training, or claim that host isolation equals a hardened sandbox.

## Capabilities delivered

1. Equivalent reference implementations in **Python, C, Rust, Swift** for **10** challenges.
2. Identical challenge specs and validators for all four languages.
3. Metrics: correctness, compile time, exec mean/stdev (repeated runs), peak RSS when `/usr/bin/time` exists, artifact size.
4. Correctness-first ranking and Elo updates (passers always beat failers).
5. Provenance-gated **PENDING_REVIEW** training queue — not auto-trusted SFT.
6. Capability **router** reads verified SQLite evidence (`recommend_language`).
7. Regression detection vs prior non-skip runs.
8. Specialist submission loader from `arena/challenges/<id>/solution.*` in sibling repos or `DREAMCO_SPECIALIST_ROOTS` (repos stay independent).
9. Leaderboard JSON + HTML under `artifacts/telemetry/`.
10. Isolation reporting: `docker` when usable; otherwise `host_ulimit` with explicit non-sandbox labeling. Native binaries measured on host limits.

## Challenges

| ID | Track |
|----|--------|
| RE-BIN-001 | reverse_engineering |
| RE-TLV-001 | reverse_engineering |
| VIBE-JSON-DEDUP | vibe_coding |
| VIBE-WORDCOUNT | vibe_coding |
| VIBE-SUM-INTS | vibe_coding |
| VIBE-FIZZBUZZ | vibe_coding |
| VIBE-SORT-UNIQUE | vibe_coding |
| VIBE-REV-LINES | vibe_coding |
| VIBE-FILTER-PREFIX | vibe_coding |
| VIBE-SUM-RANGE | vibe_coding |

Reverse-engineering challenges use **DreamCo-owned** layouts only.

## Commands

```bash
python -m unittest tests.test_language_arena -v
python3 scripts/language_arena/run_suite.py --repetitions 3
python3 scripts/run_re_arena_demo.py
```

## Specialist repos

Place solutions at `arena/challenges/<CHALLENGE_ID>/solution.{py,c,rs,swift}` inside each owner repo. Arena prefers those over reference fixtures and records `submission_origin=specialist_path`.

## Training protection

Winners → `arena_training_queue.status=PENDING_REVIEW`. Human review required before any weight-training pipeline may consume them.

## Production-ready definition for this capability

| Stage | Requirement |
|-------|-------------|
| Repository-tested | Unit tests + Linux/macOS workflow green |
| Sandbox-tested | Docker isolation level observed in evidence rows |
| Integration-tested | Specialist path load + router + Command Center HTML consumed |
| Live-verified | Scheduled suite on main with retained artifacts |
| Production-ready | All above + owner sign-off |

Do not mark production-ready from documentation alone.
