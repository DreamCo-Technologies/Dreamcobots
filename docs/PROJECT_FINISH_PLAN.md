# DreamCo finish plan

This is the one place to see what is done, what is next, and who does it. Last updated 2026-12-29. GitHub is right if it disagrees with this page.

The working method is in [the care playbook](BUDDY_REPOSITORY_CARE_PLAYBOOK.md).

## Order of work

| # | Job | State |
|---|---|---|
| 1 | Fix failures and merge old pull requests | In progress. 23 old pull requests are merged, 6 more are in #21106, and about 75 are left. |
| 2 | Finish placeholders and drafts | Next. The audit below is the starting list. |
| 3 | Make every document visible on Google | Built and tested. It needs one owner setting to go live. |
| 4 | Finish the bootcamp as a college | Started. All 120 study paths exist; most lessons still need to be written. |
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

One helper owns each job, so two helpers never edit the same files. Every helper starts from the newest `main`, uses its own branch, opens a draft pull request, and follows the playbook.

### ChatGPT

1. Merge `main` into #21091, resolve the conflicts by keeping both sides, and rerun its checks.
2. Keep owning GitHub Actions and test failures.
3. Write original lessons for the 55 division paths, one division per pull request. Follow the [lesson template](../buddy/bootcamp/templates/original-lesson.md).

Copy this to start:

> Work in DreamCo-Technologies/Dreamcobots. Read AGENTS.md, docs/PROJECT_FINISH_PLAN.md and docs/BUDDY_REPOSITORY_CARE_PLAYBOOK.md. Do the first unfinished ChatGPT job. Use your own branch and a draft pull request. Do not merge. Do not weaken tests. Finish by listing what passed, what failed, and what you did not test.

### Grok

1. Check the facts and links in the 65 trainer paths, and list a reliable public source for each focus area.
2. Draft lesson outlines for the 20 shared MasterBots, one per pull request.
3. Look at the 121 broken document references and suggest the right file for each.

Copy this to start:

> Work in DreamCo-Technologies/Dreamcobots. Read AGENTS.md, docs/PROJECT_FINISH_PLAN.md and docs/BUDDY_REPOSITORY_CARE_PLAYBOOK.md. Do the first unfinished Grok job. Use your own branch and a draft pull request. Cite a source for every fact, and do not copy text from other courses. Do not merge. Finish by listing what you checked and what you could not confirm.

### Claude

1. Merge the old pull requests in small tested groups.
2. Finish placeholders and drafts, starting with the 121 broken references.
3. Maintain the public library and the Institute pages.

### Gemini

1. After the site is published, open pages from both sitemaps and report any that fail to load.
2. Review Institute pages on a phone, with a screen reader, and by keyboard only.

## The college today

The [DreamCo Institute](../website/dreamco-institute.html) has five colleges, a course catalog, and a registrar. Each of the 120 programs has seven stages, from orientation to a capstone. The 55 divisions have a hands-on track. The 65 MasterBots have a trainer track, where they practice routing, coaching, and grading. People, AI agents, and robots each see how to study and what proof to keep.

These are study plans. DreamCo is not an accredited school, and no model or robot has completed a program.
