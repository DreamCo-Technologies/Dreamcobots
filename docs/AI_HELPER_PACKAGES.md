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

### Job 1: finish #21091

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md and AGENTS.md first.
Finish pull request #21091. Merge the newest main into it with a normal merge commit. Resolve every conflict by keeping both sides' behavior. Rerun its checks.
Keep it a draft. Do not merge it, weaken a test, or approve a secret-scan exception; only the owner can do that.
Finish with: what passed, what failed and why, and what you did not test.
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

1. Merge #21106, then continue the old pull requests in tested groups.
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
