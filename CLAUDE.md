# DreamCo project map

Read this first, whichever AI helper you are. It records what earlier sessions had to look up, so you don't rescan 8,000 files. Checked 2026-12-29. If the code disagrees with this page, trust the code and fix the page.

[AGENTS.md](AGENTS.md) has the rules. [The finish plan](docs/PROJECT_FINISH_PLAN.md) has the order of work. [The packages](docs/AI_HELPER_PACKAGES.md) say what each helper does next.

## What this is

Buddy is the assistant people talk to. Behind Buddy are 65 MasterBots (trainers) and 55 divisions (specialists), which makes 120 study paths. The bootcamp is a college for people, AI models, and robots. The owner has a $0 budget, so every plan must work on free tiers.

## Where things live

| Need | Look here |
|---|---|
| Buddy's code | `buddy/`, `buddy_os/` |
| Bots and divisions | `bots/`, `App_bots/`, `masterbots/`, `config/masterbot-65-registry.json` |
| What each MasterBot is for | `config/masterbot-65-mission-contracts.json` |
| Study paths (120) | `website/data/dreamco-institute-programs.json`, built by `tools/build_dreamco_institute_programs.py` |
| Division lessons (55 divisions, 6 each) | `data/dreamco_training/division_curricula/` |
| Bootcamp code and the money course | `buddy/bootcamp/` |
| Lesson template | `buddy/bootcamp/templates/original-lesson.md` |
| Voice, image, and video | `media_studio/`, `capabilities/media_cloning/`, `buddy/media/`, `buddy/speech/` |
| Website | `website/`, published by `.github/workflows/deploy-buddy-pages.yml` |
| API sign-in rules | `server/api-auth.ts` lists the public routes; every other `/api` route needs a sign-in or owner token. Add a new public route there and in `tests/api-auth-middleware.test.ts` |
| App server and screens | `server/`, `client/` |
| Money OS | `money_os/` |
| Reverse engineering | `reverse_engineer/` (our own code; `deep.py` reads functions and compares versions), `docs/DREAMCO_REVERSE_ENGINEERING_PLAYBOOK.md` (our method) |
| App builder (words to app) | `website/app-builder-core.js` (model, files, preview), `website/app-builder.js` (page) |
| Beats, music videos, movies, playlists, taste | `website/my-studio.js` with `beat-engine.js`, `movie-engine.js`, `film-export.js`, `taste.js` (all our own, no model) |
| Make anything (games, songs, simulations, ads, movies, hustles, inventions, lessons) | `website/dream-maker.js` (page). `world-engine.js` (3D and 4D rules and the robot player), `world-view.js` (4K drawing), `maker-words.js` (words to designs), `maker-invent.js`, `maker-people.js` (approved voices and pictures), `maker-study.js` and `reverse-deep.js` (reverse engineering). See `docs/MAKE_ANYTHING.md` |
| Games and 4D | `website/vibe-maker.js` (words to game), `website/game-rules.js`, `website/game-builder.js`, `website/space-4d.js` |
| Plan to launch and who does what | `docs/BUDDY_END_TO_END_LAUNCH_PLAN.md`, built by `tools/build_end_to_end_plan.py` |
| Document search | `docs/KNOWLEDGE_CATALOG.json`, `docs/MARKDOWN_CATEGORY_INDEX.md` |
| Which documents lack code or tests | `config/generated/markdown-implementation-gap-audit.json` |
| Language race (same first model in 8 languages) and Blood tests | `arena/first_model_race/` (`python3 race.py`), `arena/blood_lab/`; workflows `first-model-race.yml`, `blood-lab.yml` |
| Industry parity with real estate | `docs/INDUSTRY_PARITY.md`, `config/industry-parity-scorecard.json`, `python3 tools/generate_industry_parity.py --write` |

## What is real today

- **Models:** all 120 are specified and none is trained. No trained model weights were found in the repository.
- **Model size:** APR-022 (2026-12-31): all 120 models use one 54,342,144-parameter shape (vocab 32,000, hidden 512, 12 layers, 8 heads, FFN 1,376). It is recorded in `config/model-architecture-decision.json` and [the fleet page](docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md). Training is still off until the owner turns it on. Do not change the shape without the owner.
- **Training rights:** `data/training/source_registry.json` lists no approved sources, so training is blocked by design.
- **Lessons:** the 330 division lessons are outlines built from one pattern. DreamLegal and DreamFood lessons were about 80% the same text in a sampled comparison. They need real teaching, examples, and answers.
- **Voice and image:** see [the status page](docs/VOICE_AND_IMAGE_STATUS.md).
- **Website:** GitHub still publishes the repository's top folder. The full site needs the owner to set Pages to "GitHub Actions".
- **Checkout:** switched off until both payment settings are configured and checked.

## Failures already explained

Do not investigate these again unless the message changes.

| Check | Cause | Who can fix it |
|---|---|---|
| Workers Builds: dreamcobots | Cloudflare fails, but the same build works locally | Owner: send the dashboard error |
| supply-chain | 498 secret-scan findings on 2026-12-31: 94 in current files, 404 in history. No live-format provider keys were found in current files, and the current-file matches sampled were hashes, IDs and names. History was not reviewed | Owner: approve a reviewed exceptions list |
| Frontier Claim Trust Gate (24-hour evidence) | The Actions cache was evicted on 2026-12-31, resetting 226 sandbox ticks to 1. The soak workflow now recovers them from retained artifacts | Wait for the next sandbox run |
| Buddy Hourly Fleet Reconciliation | It must read 30 days of workflow runs, but GitHub returns at most 1,000 per search and busy days exceed 2,000, so it can never finish within its request budget | Owner: approve a shorter window, or rely on Actions Failure Sweep |
| DreamCo 54M Artifact Contract | No trained `model.safetensors` files exist yet | Nobody should force it green |
| certify | Needs live services | Owner: connect the accounts |
| CPU contract and integrity audit | Fixed in #21191: the job lacked the `server` test packages, so the tests could not load | Merge `main` into the branch |
| Seven native scratch trainer tests | Fixed in #21091 | Merge #21091 |
| Buddy Autonomous PR Healer | The `BUDDY_HEALER_TOKEN` secret is not set, so every run stops at its first step | Owner: add the token, or turn the workflow off |
| Daily branch health inventory | GitHub can no longer build the diffs of closed pull requests #2999 and #3564, so coverage is truthfully incomplete | Owner: decide whether to record those two as accepted exceptions |
| 65-division-readiness-audit, Production Readiness Evidence | Truthfully report untrained models and missing live evidence | Nobody should force it green |
| Buddy Trusted Daily Distillation Rollup | The `BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY` secret is not set | Owner: add the secret |
| Bot Production Readiness | GitHub Actions is not allowed to open pull requests | Owner: allow it in Settings > Actions, or leave the job red |
| GameTitan live-overpass | The public OpenStreetMap server refuses or drops the hosted runner; the offline contracts pass | Outside service |
| Buddy Preventive Engineering | Its secret pattern matched three fake test values, not real keys | Merge #21091 and the startup-and-recovery fix |
| CodeQL or triage says "API rate limit exceeded" | One pull request starts too many workflows | ChatGPT: Actions job in the packages |

## Traps

- Generated files go stale after most changes. Commit your work, then run `tools/settle_generated_catalogs.sh`; never edit the output by hand.
- The public site may not exceed 52 MiB. Make generators write compact JSON instead of raising the limit.
- `config/implementation-quality-allowlist.json` stores line numbers, so moving code can break it.
- Merge with a merge commit. Squashing breaks the documentation check.
- `media_studio` tests need `cd media_studio` with `PYTHONPATH=.` and PyTorch, torchvision, torchaudio, and PyAV.
- Never push in the same command as a secret scan. Read the scan first.
- GitHub refuses pull request diffs over 20,000 lines. Fetch `refs/pull/N/merge` and compare locally.
- Of 334 workflows, 231 can start on a pull request.

## Commands

```bash
npx tsx tools/run_universal_verification.ts --quick   # fast check
python -m pytest -q tests/test_NAME.py                 # one Python test file
node --test tests/*.test.mjs                           # JavaScript tests
python tools/implementation_quality_gate.py --changed-only --base-ref origin/main --fail-on-high
```

## When you learn something

If you had to look something up and the next helper would too, add one line here in the same pull request. Replace old lines instead of adding a second version.
