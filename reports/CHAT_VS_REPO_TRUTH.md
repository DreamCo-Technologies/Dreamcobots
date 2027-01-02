# Chat wishes versus the repository

Scanned September 23, 2026 against DreamCo-Technologies/Dreamcobots and ireanjordan24/Dreamcobots-Grok-Revolutionary.

## Already done

- Raw `chats/` is not on the current tree. Do not recreate it. Coded summaries stay in `website/chat-data.js`.
- 20 memory places are in `buddy/memory/places.json`. Cloud is export-only.
- Original bot plans are still in `original-bots/`.

## Not what the chats hoped

- Personal GitHub Pages (`ireanjordan24.github.io/Dreamcobots-Grok-Revolutionary`) is a 404. The deploy workflow exists.
- Org Pages is live at dreamco-technologies.github.io/Dreamcobots and does not mirror every folder.
- Original bots are markdown plans, not proven programs.
- Beginner Buddy engine exists; the full 200 skill records are not all committed.
- 1,051 profiles are a catalog, not 1,051 running bots.
- There is no Hugging Face model that ranks first in the world.

## Six-day build

1. Keep the truth board. Never mark a profile live without a check.
2. Fix the personal Pages 404.
3. One manifest both sites render.
4. Mark each original bot plan planned, coded, or retired. Do not delete the plan.
5. Commit the missing 200 beginner skill records.
6. Hugging Face: model card, small eval, published scores. Rank is earned.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
