# DreamCo AI College: master plan

Measured 2026-12-31 against `main` at `8ea94ac`. This plan builds on what is already in the repository. It does not replace the [academic model](DREAMCO_INSTITUTE_ACADEMIC_MODEL.md), the [four-tier execution contract](AI_COLLEGE_FOUR_TIER_EXECUTION.md), the [training standard](BUDDY_AI_COLLEGE_TRAINING_STANDARD.md) or the [finish plan](PROJECT_FINISH_PLAN.md). If the code disagrees with this page, trust the code and fix the page.

## The idea, in one paragraph

One college teaches people, AI models and robots. People learn by watching lessons in a teacher's own voice and face, then doing the job in a simulation until they can do it without help. AI models learn from the same lessons in a sandbox. Robots pass the simulation before touching hardware. In the end, every simulation joins one large world where people follow real paths, practice real jobs, and can earn real money.

## What is real today

| Part | What exists | State |
|---|---|---|
| Study paths | 120 programs (65 MasterBots and 55 divisions), each with seven stages G0 to G6 and separate proof rules for people, AI and robots (`website/data/dreamco-institute-programs.json`) | Documented and generated. The structure is good. |
| Division lessons | 57 course files, 6 modules each, 73,343 lines (`data/dreamco_training/division_curricula/`) | Outlines. Two sampled courses were 76% the same text. They name skills but don't teach them. |
| Bootcamp code | 23 Python files, 5,281 lines (`buddy/bootcamp/`) with 87 test files | Implemented and repository-tested |
| Learn by doing | `website/skill-sim.js`, `website/learn-by-doing.html`, 3 jobs in `website/data/skill-sims.json`, 10 tests | **New in this change.** Implemented and repository-tested. |
| Game from words | `website/vibe-maker.js` and game rules, 1,681 lines, 14 test files | Works, but only makes collect-and-avoid maze games. It can't teach a job yet. |
| Studio (beats, movies, playlists) | 1,504 lines and 22 test files, no model needed | Implemented and repository-tested |
| Voice and image cloning | 93 files, 13,468 lines. Consent, owner approval and watermarks are tested. | The safety parts work. No trained voice or image model exists. See [the status page](VOICE_AND_IMAGE_STATUS.md). |
| Robots | 10 configuration files, no robot code | Planned |
| Models | All 120 specified at 54,342,144 parameters | None trained. Training data has 0 approved sources (`data/training/source_registry.json`). |

**The biggest gap:** the college describes learning but doesn't yet teach it. Lessons are templates, and the games can't model a real job. The learn-by-doing simulator closes the second gap and gives the first one a format to fill.

## What changed in this pull request

The learn-by-doing simulator is the college's core loop, working end to end with no AI model and at no cost:

1. **A how-to becomes a job.** Each job lists tools, parts, wrong tools that look useful, and steps. Each step has the right move, wrong moves, and the reason for every one.
2. **You do the job.** You grab tools from a toolbox and choose each move. A wrong move tells you why and the step stays until you get it right. The right move without the right tool doesn't count.
3. **Safety comes first, by rule.** A risky step can't come before a safety step. The checker refuses any job that breaks this.
4. **Mastery means remembering.** A job is *mastered* after two runs with no mistakes and no hints, at least a day apart. This matches stage G5: "pass an unseen task, then pass a similar one again after a break."
5. **Teachers and parents make their own.** Write numbered steps in plain text and Buddy turns them into a playable job, or lists exactly what's missing.
6. **A robot player checks every job** before anyone plays it, the same way the game maker does.
7. **Every play becomes a lesson record** (the situation, the choice, whether it was right, and why). These records come from DreamCo's own writing, so they are a clean, owned source of training data. Each is marked `REVIEW_PENDING_NOT_TRAINING_APPROVED` until the owner approves it.

The first three jobs are changing a flat tire, replacing an engine air filter, and patching a small hole in drywall.

## The plan

### Stage 1: Real lessons (weeks 1 to 4)

The structure is already right: 120 paths, seven stages, three kinds of learner. What's missing is teaching.

- Every division gets at least one learn-by-doing job per stage it can practice (G2 to G5). Start with the divisions people search for most: auto, home repair, food, money, real estate.
- Write each job in the plain-text step format so the robot player and checker catch mistakes before people see them.
- Replace the template text in each course module with: what you'll be able to do, a worked example, a learn-by-doing job, and an unseen test case.
- **Measure it:** the share of modules with a playable job, and the robot player's pass rate (target 100%). Sample two courses and keep their text below 40% the same.

### Stage 2: The starter model (in parallel, weeks 1 to 6)

The owner chose Python for the first model. It will be one small, widely trainable starter model that every bot and every user can build on.

- **Owner action first:** approve training sources in `data/training/source_registry.json`. The cleanest first source is DreamCo's own writing: lessons, learn-by-doing jobs, and their lesson records. Nothing trains until this is done.
- Train a small tester model first (a few million parameters) on CPU or a free GitHub runner to prove the full pipeline: data → training → checkpoint → evaluation → model card. Only then scale to the 54,342,144-parameter shape from APR-022.
- Build it to be trained many ways: full fine-tuning, adapters (LoRA), instruction tuning, preference tuning and distillation. Each method gets its own test.
- **Measure it:** score on held-out lesson records and on unseen learn-by-doing jobs, compared with a plain baseline. Write no "trained" claim without that score.

### Stage 3: Learn-by-doing in 3D and in games (weeks 4 to 10)

- Connect the simulator to the game builder and the 4D space so a job can be played as a scene, not only as choices. The job file stays the same and the scene reads from it.
- Add branching outcomes: a skipped safety step leads to a consequence scene that explains what would have happened.
- Teachers record narration with their own approved voice, using the existing consent rules. Parents can make jobs for young children with picture-only choices.
- **Measure it:** completion rate, mistakes per step, and how many learners reach "mastered".

### Stage 4: The engines learn from the college (weeks 6 to 14)

The owner's order: game building, vibe coding and reverse engineering, then voice and image cloning.

- Each engine gets its own learn-by-doing track, for example "build a level that can be won" or "decode this binary frame". The arena challenges in `config/language_arena/challenges.json` already supply real, checkable tasks.
- The starter model is fine-tuned on each track, and its score is published beside the plain baseline.
- Voice and image cloning keep the owner's rules: your voice and face are only used if you upload them to Buddy yourself, other people need your approval, and made-up voices and faces must not be real people. Fix the four design gaps in the voice model before using any GPU time.

### Stage 5: One world (after stage 4 measures well)

All jobs join one world where people pick a real path, such as mechanic, landlord or cook, and practice jobs in order. Earning money in the world must use the existing checkout and money rules and stays off until payments are configured and checked.

## How the programming-language repositories fit

The [four-language arena](FOUR_LANGUAGE_ARENA.md) already measures Python, C, Rust and Swift on the same tasks with real speed and memory numbers. Next, add C++ and the new Blood language as contestants. The scoreboard ranks repositories job by job and never deletes one. A repository stays as long as it wins at something. These results are published so anyone can see which language did best on which job, from DreamCo's own tests rather than opinion.

## Rules this plan keeps

- A document, plan or generated file is not proof that something works. Only tests and measured runs are.
- Nothing trains without approved, rights-reviewed sources.
- Spending, publishing, merging and turning on training need the owner's approval.
- Lessons don't replace an owner's manual, product instructions or a qualified professional. Every job page says so.
