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

The first three jobs are changing a flat tire, replacing an engine air filter, and patching a small hole in drywall. Every one of the 55 divisions now also has its own practice job (`website/data/division-jobs.json`), checked and finished by the robot player, and each division's training course trains on it at stage T3. Courses keep only their best checkpoint, so training can't leave a bot worse than the starter model.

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

#### First results (2026-12-31, this workspace, 2 CPUs, one seed)

These were test runs in a private workspace. **Training is off until the owner approves the sources:** the entry `dreamco-first-party-2026-12-31` in `data/training/source_registry.json` is `PENDING_OWNER_APPROVAL`, and every training command (`build_corpus.py`, `train_tester.py`, `courses.py run`) checks it through `tools/starter_model/rights.py` and refuses until the owner sets it to `APPROVED_PROPRIETARY`. `tools/starter_model/` trains a byte-level BPE tokenizer (384 tokens) and a 191,104-parameter tester model on 1.5 MB of DreamCo documents, then races three methods under the same budget: next-token prediction, label smoothing, and a JEPA-style latent target. On 150 KB of held-out text, after 3,000 steps per method, next-token prediction scored about 1.6 bits per byte, against 3.69 for a bigram baseline and 5.62 for a uniform guess (lower is better). In an earlier corpus run, the ranking changed between 1,500 and 5,500 steps, so method rankings are re-measured every day, not decided once.

Each bot's division course is kept out of the starter corpus so every course can be scored on lines the starter model never read. In test runs, four domain courses improved on that unseen text: DreamFood from 2.91 to 2.04, DreamHealth from 3.04 to 1.74, GameTitan from 2.96 to 1.24 and DreamLegal from 2.69 to 1.47 bits per byte. Because the division lessons are still templates, much of this gain is learning the template. Real lessons (stage 1) are what will make these numbers mean real skill.

#### Run buttons

`config/bot-training-courses.json` lists 121 courses, one per model: 65 MasterBots, 55 domain models and DreamBiotech, each with its own checkpoint (APR-022). To train one, open Actions, choose **Run a Bot's Training Course**, press **Run workflow**, pick the bot and press Run. 57 courses have enough material today, once the sources are approved. The other 64, mostly MasterBots, refuse to run and say they need lessons first. `.github/workflows/starter-model-daily.yml` keeps the starter model training every day. The [fleet roadmap](FLEET_TRAINING_ROADMAP.md) lists every model's stage and limits.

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

## How the earlier colleges fit

This college keeps everything the earlier colleges said. [Everything carried over](AI_COLLEGE_CARRYOVER.md) lists every rule and message, one by one, with where it came from and which file enforces it today. The builder reads the old files directly, so nothing can be dropped without its check failing. The main pieces fit together like this:

- **Teacher and student.** ChatGPT teaches, explains, sets questions and reviews. Buddy is the student and proves what it knows with its own work (C-001). Learn-by-doing jobs are where that proof happens.
- **Four course levels inside the seven stages.** Every course still stacks 100 Foundation, 200 Practitioner, 300 Advanced and 400 Specialist and Research (C-010). In the study paths, G0 to G2 cover the 100 level, G3 the 200 level, G4 the 300 level, and G5 to G6 the 400 level.
- **The teaching loop.** Diagnostic, prerequisites, explanation, worked example, guided and independent practice, retrieval quiz, teach-back, unseen task, capstone, independent scoring, remediation, spaced review and a versioned progress record (C-020 to C-022). A learn-by-doing job is the practice and unseen-task part of that loop, not a replacement for the rest.
- **Proof and grades.** Mastery needs at least 90% on the subject and 85% on the core exam, retrieval and application, plus practical work, an unseen task and a delayed retest (C-030, C-032). Two clean runs a day apart is how a job shows the delayed retest. Progress states stay separate from discovered to mastered (C-031). Credits, credentials and graduation keep the Institute's rules and the graduation checker (C-033 to C-036). Buddy gets no free rein on a job until it proves it can do that job at 90% (C-037).
- **Who does the work.** Every task goes to one of four tiers: AI first, robot, a human + AI + robot team, or human-mandatory (C-040 to C-044). Occupation tasks come from O*NET with their source and version, and are never made up.
- **What is studied.** The 45 university knowledge domains and their source families, the 34 college domains and their tracks, and every field of study in the Subject Gap Program (C-050 to C-054, C-100, C-101). New subjects go to a review queue and are never thrown away (C-012). All 55 divisions can start foundations at once; the coding mastery gate only controls advanced software work (C-014, C-015).
- **Senses and languages.** Vision, hearing, touch, balance and motion plans; animal sounds as classification, never translation; spoken, written and sign languages (C-102).
- **How models are trained.** The seven stages T0 to T6 in the [fleet roadmap](FLEET_TRAINING_ROADMAP.md) now name the Training Strategy College's seven colleges of methods at the method contest, the mastery thresholds at unseen tests, and the four tiers and graduation checker at promotion (C-070 to C-093).

Of the 68 items, 41 are written rules that no code checks yet. They are listed on the carry-over page so they can be built next, not assumed.

## How the programming-language repositories fit

The [four-language arena](FOUR_LANGUAGE_ARENA.md) already measures Python, C, Rust and Swift on the same tasks with real speed and memory numbers. Next, add C++ and the new Blood language as contestants. The scoreboard ranks repositories job by job and never deletes one. A repository stays as long as it wins at something. These results are published so anyone can see which language did best on which job, from DreamCo's own tests rather than opinion.

## Rules this plan keeps

- A document, plan or generated file is not proof that something works. Only tests and measured runs are.
- Nothing trains without approved, rights-reviewed sources.
- Spending, publishing, merging and turning on training need the owner's approval.
- Lessons don't replace an owner's manual, product instructions or a qualified professional. Every job page says so.
- This is an internal learning program, not an accredited degree, license or certification (C-003). A credential checksum is not a signature (C-034).
- The owner owns DreamCo-written lessons and study material; outside sources keep their own rights and attribution (C-060). A user's own data stays private and needs separate consent for each use (C-061).
- Reverse engineering only on owned or authorized targets, and distillation only with its own authorized run (C-062). Shortcuts listed in C-006 are never allowed.
- Publish a weekly coverage report that shows the gaps (C-008).

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [website/data/division-jobs.json](../website/data/division-jobs.json); focused test: [tests/division-jobs.test.mjs](../tests/division-jobs.test.mjs).
- Component: [website/skill-sim.js](../website/skill-sim.js); focused test: [tests/skill-sim.test.mjs](../tests/skill-sim.test.mjs).
