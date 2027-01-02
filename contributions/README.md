---
title: Help train Buddy
category: contributing
summary: How anyone on GitHub can add lessons, rated answers, jobs, tests and arena code that teach Buddy, and how each one is checked.
---

# Help train Buddy

Buddy learns from what people like you add here. You don't need to know the rest of the
repository. Pick one kind of contribution, copy its example, change it, and open a pull request.
A checker reads your file within a minute and tells you in plain words if anything needs fixing.

## Pick what to add

| Folder | What it is | Copy this example |
|---|---|---|
| `lessons/` | A short lesson in your own words, with practice and a quiz | `contributions/lessons/_example.json` |
| `rated-examples/` | Questions with answers you rate 1 to 5 and say why | `rated-examples/_example.jsonl` |
| `jobs/` | A learn-by-doing job: a goal, steps and how to check it's done | `contributions/jobs/_example.json` |
| `eval-sets/` | Test questions with the right answer or how to judge one | `eval-sets/_example.jsonl` |
| `arena/` | Code that solves a language-arena challenge | `arena/_example-submission/` |

Every file needs a `division_id`: run `python3 tools/check_contributions.py --divisions` to see the list.
Files that start with `_` are examples. Give your file its own name, such as
lessons/pricing-lawn-care.json (planned — not in the repository yet). Keep it under 512 KB.

## Add one in your browser (no install)

1. Open the example file on GitHub and copy its text.
2. Go to the folder, press **Add file > Create new file**, and name your file.
3. Paste, change the text to your own, and press **Commit changes**.
   GitHub makes your own copy (a fork) and offers to open a pull request. Say yes.
4. Wait for the **Beginner PR check**. Green means done. If it's red, open it: each problem
   comes with a fix.

Prefer a full editor? Press **Code > Codespaces > Create codespace**. Everything is already
installed. Run `python3 tools/check_contributions.py` to check your files before you push.

## The rules that keep this fair

- **Your own work, or openly licensed.** Allowed licenses: `own-work`, `CC0-1.0`, `CC-BY-4.0`,
  `MIT`, `Apache-2.0`. Don't paste text copied from websites, books or courses.
- **No one's voice or face here.** Voice, image and video files are refused in this folder.
  A real person's voice or image can only be used if they uploaded it to their own Buddy
  account and approved who may use it.
- **No secrets or personal details.** Keys, passwords, emails and phone numbers are caught and
  refused. Use `name@example.com` if you need an example address.
- **Say what needs a human yes.** Jobs list any step that spends money, sends messages or posts
  publicly in `needs_approval_for`. Buddy never does those on its own.
- **Lessons don't train Buddy until reviewed.** Leave `rights.training_allowed` as `false`.
  A maintainer turns it on after checking the rights.

## What happens after you open the pull request

1. The Beginner PR check runs in a few minutes.
2. A maintainer reviews it. You may get a friendly comment asking for a change.
3. Once merged, your contribution goes into Buddy's training and test sets, and your name stays
   in the file's history.

Stuck? Comment on your pull request, or open an issue with the **Help train Buddy** form.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_train_local.py](tools/buddy_train_local.py)
- [tools/train_buddy_division_model.py](tools/train_buddy_division_model.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_train_buddy_division_model_cli.py](tests/test_train_buddy_division_model_cli.py)
