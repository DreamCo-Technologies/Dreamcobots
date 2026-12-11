# Buddy language arena closed loop

**Lifecycle:** Implemented on branch; repository-tested when `buddy_language_arena_loop` is green on exact head.  
**Not claimed:** trained 45M/250M/1B weights, production certification of 120 models, or merge of all open org PRs.

## Components

| Path | Role |
|------|------|
| `arena/judge/sandbox_eval.py` | Compile + score Python/C/Rust/Swift fixtures |
| `arena/judge/router_trainer.py` | Policy JSON from winners |
| `arena/judge/distill_specialists.py` | REVIEW_PENDING SFT export (weights off by default) |
| `arena/contenders/model_runner.py` | Fail-closed inference adapter |
| `buddy/routing/language_dispatcher.py` | Meta-router + dispatch |
| `client/arena_leaderboard_panel.html` | Telemetry UI |
| `tests/test_language_arena.py` | Offline CI |

## Relation to existing mainline arena

`scripts/language_arena_competition.py` remains the specialist-submission / Docker-sandbox path for RE-BIN-001 and VC-INDEX-001. This closed-loop package adds contender fixtures, policy routing, and UI for vibe/reverse tasks under `arena/`.

## Production readiness

Not production-ready until exact-head CI is green, owner merge, and any weight training has separate provenance approval.
