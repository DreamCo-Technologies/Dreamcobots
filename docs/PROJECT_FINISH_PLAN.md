# DreamCo finish plan

This is the one place to see what is done, what is next, and who does it. Last updated 2026-12-29. GitHub is right if it disagrees with this page.

The working method is in [the care playbook](BUDDY_REPOSITORY_CARE_PLAYBOOK.md).

## Order of work

| # | Job | State |
|---|---|---|
| 1 | Fix failures and merge old pull requests | In progress. 23 old pull requests are merged, 6 more are in #21106, and about 75 are left. |
| 2 | Finish placeholders and drafts | Next. The audit below is the starting list. |
| 3 | Make every document visible on Google | Built and tested. It needs one owner setting to go live. |
| 4 | Finish the bootcamp as a college | Started. All 120 study paths exist; most lessons are still outlines. |
| 5 | Connect bots, divisions, and documents | Started. Library pages link to related documents and study paths. |

## What the document audit found

The [implementation gap audit](../config/generated/markdown-implementation-gap-audit.json) read 2,083 documents:

- 1,704 describe a feature without naming the code that does it.
- 137 name the code but no test.
- 121 point to a file that does not exist.
- 25 name both code and tests, but nobody has confirmed they match.

Start with the 121 broken references, because they can be checked quickly. A document naming its code still does not prove the feature works.

## Only the owner can do these

1. **Publish the full website.** In the repository, open Settings, then Pages, and set Source to "GitHub Actions". Then open Actions, choose the Pages workflow, and run it on `main`. Until then, 29 of the 36 addresses in the sitemap do not exist on the live site.
2. **Tell Google.** Add the site in Google Search Console and submit both sitemaps: `sitemap.xml` and `library-sitemap.xml`. Google decides what to list and how long it takes.
3. **Cloudflare.** Send the error text from the failed build in the Cloudflare dashboard.
4. **Secret scan.** Review the exceptions list in #21091.
5. **Live services.** Connect the accounts the certification check needs.

## Who does what

One helper owns each job, so two helpers never edit the same files. Every helper starts from the newest `main` and uses its own branch and a draft pull request.

The [helper packages](AI_HELPER_PACKAGES.md) hold the copy-and-paste jobs for ChatGPT, Grok, and Google. Claude plans, checks the results, and merges.

## How long it should take

These are estimates, not promises. They assume the owner sends two or three jobs a day.

| Milestone | Estimate | What it depends on |
|---|---|---|
| One path works for people and AI students | 1 to 2 weeks | ChatGPT job 3 |
| Real lessons for all 55 divisions | 3 to 4 more weeks | One division per job |
| Real lessons for all 65 MasterBots | 3 to 5 weeks, at the same time | Google job 3 and checking |
| First small training trial on a free GPU | 1 to 2 weeks | Approved data and Google job 1 |
| All 120 models trained once | About 40 weeks | 120 runs of 10 hours at about 30 free hours a week |

The training row is arithmetic, not a measurement. The first trial will replace it. More free or donated GPU time shortens it.

An AI model can study lessons and take tests before any new model is trained. That is the first goal.

## Status pages

- [Voice and image cloning: what is real](VOICE_AND_IMAGE_STATUS.md)
- [DreamCo and ten competitors](COMPETITOR_COMPARISON.md)
- [Project map](../CLAUDE.md)

## The college today

The [DreamCo Institute](../website/dreamco-institute.html) has five colleges, a course catalog, and a registrar. Each of the 120 programs has seven stages, from orientation to a capstone. The 55 divisions have a hands-on track. The 65 MasterBots have a trainer track, where they practice routing, coaching, and grading. People, AI agents, and robots each see how to study and what proof to keep.

These are study plans. DreamCo is not an accredited school, and no model or robot has completed a program.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_institute_catalog_build.py](tests/test_dreamco_institute_catalog_build.py)
- [tests/test_dreamco_institute_programs.py](tests/test_dreamco_institute_programs.py)
- [tests/test_dreamco_institute_registrar.py](tests/test_dreamco_institute_registrar.py)
