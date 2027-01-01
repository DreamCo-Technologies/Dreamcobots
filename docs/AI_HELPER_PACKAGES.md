# Packages for ChatGPT, Grok, and Google

Copy one box, paste it into that helper, and send its result back to Claude. Do one job at a time. Ask Claude "what should ChatGPT do next?" and the answer is the first unfinished job here.

| Helper | Good for | Can see the repository? |
|---|---|---|
| ChatGPT | Code, Actions, bootcamp features | Yes |
| Grok | Current facts, sources, competitors | Yes, or give it the public link |
| Google | Large jobs from files | No. Upload one job folder at a time. |
| Claude | Planning, checking, merging, hard fixes | Yes |

Everything must stay free. If a helper asks for a card, a paid plan, or a key, stop and ask Claude.

## ChatGPT

Decided 2026-12-30: ChatGPT fixes failures and old pull requests. Claude builds. Never work on a branch the other one is using.

### Job 1: fix failures in batches by root cause

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md and AGENTS.md first. CLAUDE.md lists failures that are already explained; do not investigate those again.
The failures are already grouped in docs/engineering/ROOT_CAUSE_RECOVERY_REGISTER.md (RC-01 onward) and docs/ISSUE_ROOT_CAUSE_AUDIT_2026-12.md. Do not rescan the repository.
Another session owns #21186. Do not push to its branch. If it is still open, start with step 1 and do not open anything that overlaps it.
1. Finish these small drafts, one at a time: #21181 (missing test dependencies, the cause of the red "CPU contract" test step), #21182, #21183, #21180.
2. After #21186 is merged, compare #21177 and #21178 with the new main. Keep only what main still lacks.
3. Then #21171 and #21176. Both conflict with main and are large, so move their unique changes to fresh branches from main.
4. Then take the next OPEN group in the register. One root cause, one branch, one pull request.
For each one: reproduce the failure, fix the cause, add a test, commit, run tools/settle_generated_catalogs.sh, then run "npx tsx tools/run_universal_verification.ts".
If the website size check fails, make a generator write compact JSON. Do not raise the 52 MiB limit.
Do not weaken a test, skip a check, approve a secret-scan exception, or merge.
Finish each one with: the cause, what passed on which commit, what still fails and why, and an updated status line in the register.
```

### Job 2: calm down GitHub Actions

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md and AGENTS.md first.
Problem: 231 of 334 workflows can start on a pull request. On #21106 they used up GitHub's hourly API limit, so CodeQL and the triage check failed without finding a problem.
1. List workflows that do the same check twice. Start with the two CodeQL workflows.
2. Propose one owner for each check in a table: keep, combine, or run on a schedule only. Show which test keeps each check covered.
3. Change only the first ten duplicates in one draft pull request. Move their steps into the kept workflow before removing anything.
Do not lose any check. Do not merge.
Finish with: the table, the number of checks before and after, and what you did not test.
```

### Job 3: make one bootcamp path work from start to finish

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md and AGENTS.md first.
Build one complete path: DreamCodeLab. It comes first because code answers can be checked by running them.
1. Rewrite its six lessons in data/dreamco_training/division_curricula/dreamcodelab.json. Follow buddy/bootcamp/templates/original-lesson.md. Each needs a plain explanation, a worked example, three practice tasks, three questions, and an answer key. Write original text for a complete beginner.
2. Put the lessons on a website page a person can use on a phone. Save progress in the browser.
3. Add a study runner: an AI model reads a lesson, answers questions it has not seen, gets a grade, and saves a receipt with the model name, date, answers, and score. Reuse buddy/bootcamp code where it fits. Work offline with a stand-in model for tests, and never record the stand-in as real learning.
4. Give robots the same tasks in simulation only.
Open one draft pull request with tests. Do not merge or claim that anything has passed the course.
Finish with: how to try it in three steps, what passed, and what you did not test.
```

### Job 4: copy the finished path

Start this only after Claude approves job 3.

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md and AGENTS.md first.
Use the approved DreamCodeLab path as the model. Write real lessons for the next unfinished division in data/dreamco_training/division_curricula/. Do one division per draft pull request.
Teach what that division is for and the problems it solves. Do not swap names in another division's text. For money, health, or legal topics, add the limit already stated in the path and a source for each fact.
Finish with: the division name, what passed, and what a human expert should review.
```

### Job 5: a distillation plan for every model

Added 2027-01-01 at the owner's request. It can run alongside jobs 1 to 4, on its own branch.

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md and AGENTS.md first.
Goal: every model in config/bot-training-courses.json (121 courses: 65 MasterBots, 55 divisions and DreamBiotech) gets a distillation plan, and one path runs for real.
Read these first and reuse them. Don't write a second version of any of them:
- docs/BUDDY_DISTILLATION_EXCELLENCE_STANDARD.md (the method) and docs/BUDDY_DISTILL_CONTRACT.md with config/buddy-distill-contract.json (the gate)
- stages/05_model_foundry/distillation_losses.py, stages/05_model_foundry/on_policy_distillation.py, scripts/arena_teacher_distill.py
- tools/starter_model/ (the starter model, courses.py and the method contest) and docs/FLEET_TRAINING_ROADMAP.md
1. Write tools/starter_model/build_distillation_plan.py. It generates config/distillation-plan.json with one entry per course. Each entry lists:
   - the student: that course's checkpoint, grown from the starter model
   - teachers in three groups:
     (a) DreamCo's own models: the best starter checkpoint and the best sibling course by held-out score. These are always allowed.
     (b) open-weight models whose license allows training a student. Record the license name and link.
     (c) hosted API teachers (ChatGPT, Grok, Claude, Gemini). Mark each one "blocked" until the contract's teacher_terms_check for that exact model and use says permitted: true and the owner approves.
   - the method for each teacher: soft-target (logit) distillation only where the teacher's weights or logits are really available; fine-tuning on checked outputs for text-only teachers; on-policy distillation where answers can be checked automatically (code, arena challenges, learn-by-doing jobs)
   - a frozen held-out test set: the course's held-out split and unseen versions of its practice job
   - the pass rule: the student beats its own baseline on held-out text and passes the safety gate. A regulated course keeps its "Research and simulation only" limit.
2. Make one path run end to end on CPU: add a "distill" command to tools/starter_model/courses.py that teaches a course's student from DreamCo's own best checkpoint with soft targets, using the existing TinyLM. Record the score before and after, and keep only the best checkpoint, as courses.py already does.
3. Tests: every course has a plan; no hosted teacher is usable without a permitted terms check; tools/check_buddy_distill_gate.py still passes; the distill command improves a small synthetic case and never saves a worse checkpoint.
Do not use any AI service's answers as training data until its terms check for that model and use is recorded as permitted. API access alone is not permission. Several providers' terms, including OpenAI's, limit using outputs to build competing models, so check and record instead of assuming.
Do not claim any model is distilled or trained beyond what the reports show. Do not merge.
Finish with: how many courses have plans, which teachers are allowed and which are blocked (with the reason), the before and after score of the real run, and what you did not test.
```

### Job 6: reverse engineer what's missing

Added 2027-01-01 at the owner's request. Start it after job 5's pull request is open.

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md and AGENTS.md first.
Use DreamCo's own method in docs/DREAMCO_REVERSE_ENGINEERING_PLAYBOOK.md and the code in reverse_engineer/ (policy_gate.py, clean_room_gen/, spec_builder/, parsers/). Don't write a second reverse-engineering system.
Part A: finish the missing readers, in the order the playbook lists them: Python bytecode (.pyc), Windows resources and signatures, Go and Rust build details, debug symbols, iPhone app packages, firmware, packet captures, then machine code turned into readable steps. One reader per draft pull request.
- Add it to reverse_engineer/parsers/ and, where the playbook has a browser version, to website/reverse-reader.js. Both must give the same answer on the same file.
- Check it against a standard tool on real sample files, the way the playbook's "Checked on 2026-12-30" section checked nm and readelf, and add your numbers to that section.
- Read files only. Never run a file, watch a live program, or connect to anything.
Part B: build what the documents promise but the code lacks. config/generated/markdown-implementation-gap-audit.json counts 1,780 missing implementation references and 214 missing tests.
- Group them by capability and pick the ten capabilities named in the most documents.
- For each one, follow the playbook's loop: record who owns the reference and what you're allowed to study, pin the exact version, write a behavior spec, then write original code and tests from the spec. Use only DreamCo's own code, open-source code whose license allows it, or public standards and documentation.
- Regenerate the audit afterward and report how much the count fell.
Rules: never bypass locks, copy protection, license keys or encryption. Never copy someone else's source code; write the behavior spec first, then original code, as clean_room_gen/ requires. Stop and ask if a target's permission is unclear.
Do not merge.
Finish with: each reader or capability, the file it was checked on and the result, the audit count before and after, and what you did not test.
```

## Grok

### Job 1: finish the competitor table

```text
Open docs/COMPETITOR_COMPARISON.md in github.com/DreamCo-Technologies/Dreamcobots.
Replace every "Not checked" with a fact from the company's own website. Add columns for languages, voice delay, cloning minutes needed, commercial rights on the free plan, certificates, and app connections. Use "Does not apply" where it fits.
Give a link and today's date for every fact. If you cannot find it, write "Could not confirm". Do not guess and do not use a review site when the company's page has the answer.
Return the finished Markdown table.
```

### Job 2: find sources for the trainer paths

```text
Open website/data/dreamco-institute-programs.json in github.com/DreamCo-Technologies/Dreamcobots. Use only entries whose kind is "masterbot".
For each focus area, find one free, reliable source: official documentation, a government site, or an open textbook. Check that the link opens.
Return CSV columns: masterbot, focus_area, source_title, link, publisher, license, date_checked. Write "Could not confirm" instead of guessing. Do ten MasterBots at a time.
```

### Job 3b: find human college textbooks the bots may train on

Added 2027-01-01 at the owner's request.

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md, config/human-college-sources.json and config/buddy-college-curriculum.json first.
For each of the 34 college subjects, find up to three college-level textbooks or courses written by people whose exact license allows commercial use: public domain (for example US federal government works or Project Gutenberg), CC0, or CC BY. CC BY-SA is allowed only if you flag it for a share-alike review.
Good places to look: Open Textbook Library, LibreTexts (use each book's Detailed Licensing page), Wikibooks, US federal agencies' education pages, Project Gutenberg.
Don't list OpenStax, MIT OpenCourseWare or Khan Academy: they are non-commercial, so the bots can only study them for lesson planning, not train on them. Don't list Coursera, edX, Udemy or YouTube.
For each title give: id, title, subject (an id from buddy-college-curriculum.json), url of a plain HTML or text version, license (CC0-1.0, CC-BY-4.0, CC-BY-3.0 or public-domain-us), the page that proves the license, attribution text, and path as data/human_college/<id>.txt. Set owner_approved to false.
Send it back as the "titles" list for config/human-college-approved-titles.json. The owner approves each title; Claude checks the licenses before anything is downloaded.
```

### Job 3: check free training limits

```text
Find the current free GPU limits for Kaggle and Google Colab from their official pages: hours a week, longest session, GPU type, and rules on commercial use. Also find the official licenses for MOSS-TTS-Nano, Qwen3-TTS, LibriTTS-R, LJSpeech, and VCTK.
Return a table with links and today's date. Quote the exact license sentence.
```

## Google

Google works from files, so Claude prepares a folder for each job. Upload one folder, then paste its `PASTE_THIS.txt`.

1. **Own voice:** make DreamCo's voice model able to learn speech, then prepare a free GPU trial.
2. **Broken references:** find the right file for 207 references in 76 documents.
3. **Trainer lessons:** write lessons for the 65 MasterBot trainer paths, five at a time.

Send back the whole changed files or a zip. Claude checks and adds them.

## Claude

1. Build the unfinished parts of [the production plan](PRODUCTION_READINESS_PLAN.md). Progress is in [the kickoff results](PRODUCTION_READINESS_KICKOFF.md#build-progress).
2. Check every result from the other helpers before it reaches `main`.
3. Prepare Google's next folder and update this page.

## Main Actions buttons

GitHub can pin up to five workflows to the top of the Actions page. Open a workflow, choose the "..." menu, then "Pin workflow". Nothing gets deleted.

| Pin this | Use it to |
|---|---|
| Deploy Buddy Website | Publish the website |
| Buddy Actions Test Lab | Test the project |
| Full System Certification | See what is not ready |
| Buddy Sandbox Bootcamp | Test the bootcamp safely |
| CodeQL Security Scan | Look for security problems |
