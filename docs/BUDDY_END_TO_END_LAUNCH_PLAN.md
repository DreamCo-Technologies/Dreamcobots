# Buddy end-to-end launch plan

Built by `tools/build_end_to_end_plan.py` from `config/end-to-end-plan-source.json` on 2026-12-30, at commit 205dc77. Change the source and rerun the tool; never edit this page by hand.

## The short version

The repository has 2,236 Markdown files. Grouped into 14 product areas, 0 are real end to end, 11 are partly built, 2 are only written plans, and 1 contradicts itself.

Nothing is ready for a paying stranger yet. The fastest honest route to money is three services a person checks before delivery. Each one uses parts that already work and costs nothing to run.

## Where each area stands

| Area | Markdown files | State | Why | Evidence |
|---|---|---|---|---|
| Website and Buddy chat | 8 | PARTIAL | Pages and chat work locally and pass tests. GitHub still publishes the top folder, so most addresses are missing on the live site until the owner switches Pages to GitHub Actions. | `website/buddy.html`, `website/buddy.js`, `website/nav.js`, `.github/workflows/deploy-buddy-pages.yml` |
| Sign-in, privacy, terms, consent and safety | 53 | PARTIAL | Sign-in code, consent gates and policy pages exist and their tests pass. Sign-in providers are not configured, the policies have not had a legal review, and there is no account-deletion or incident page a user can find. | `server/oauth-login.ts`, `tests/oauth-login-policy.test.mjs`, `website/privacy.html`, `website/terms.html`, `tests/test_media_consent_gate.py` |
| Payments and pricing | 17 | PARTIAL | Checkout code and tests exist and pass. Checkout is switched off until the Stripe keys, webhook and database are set. The pricing page promises 45 divisions and autonomy that are not live. | `server/stripeClient.ts`, `server/billing-auth.ts`, `tests/stripe-checkout-policy.test.ts`, `website/pricing.html` |
| Revenue engines and Money OS | 42 | SPEC-ONLY | Plans, accounting rules and staged drafts. Nothing sells, delivers or records real revenue yet, by design. | `money_os`, `buddy/hustler_rnd/collaboration.py`, `docs/BUDDY_FIRST_REVENUE_AND_COLLABORATION.md` |
| Real estate and industry playbooks | 74 | PARTIAL | Calculators and playbooks for 21 industries are built and tested on draft pull request #21169, not merged. Answering industry questions in chat is a parked branch with 11 known calculator bugs. | `buddy/hustles/real_estate_flipper.py` |
| Bots, divisions and MasterBots | 1139 | PARTIAL | 1,122 bot pages compile and run offline through shared engines, and the division smoke tests pass. Most bots produce template output, not finished customer work. | `buddy/fleet_runtime/executor.py`, `tests/test_fleet_divisions.py`, `config/masterbot-65-registry.json` |
| Buddy bootcamp and DreamCo Institute | 157 | PARTIAL | 120 study paths and seven stages exist. The 330 division lessons are outlines from one pattern, so nobody can learn a full subject yet. | `website/dreamco-institute.html`, `website/buddy-bootcamp.html`, `data/dreamco_training/division_curricula`, `buddy/bootcamp` |
| The 120 models and training | 50 | SPEC-ONLY | None of the 120 models is trained. The approved-data list is empty, so training is blocked by design. The weekly GitHub job trains a tiny proof model. The 65-lane job writes plans only, and the self-play job is skipped every day because it needs a self-hosted runner. | `data/training/source_registry.json`, `.github/workflows/foundry_fast_train.yml`, `.github/workflows/buddy-github-cpu-training-proof.yml` |
| Voice, image and cloning | 4 | PARTIAL | Consent, permissions, labels and audio checks work and are tested. The voice and picture models are designs that have never been trained, so nothing can clone a voice yet. | `docs/VOICE_AND_IMAGE_STATUS.md`, `media_studio`, `tests/test_hollywood_consent_vault.py` |
| Music, beats, videos and content | 23 | PARTIAL | Studio pages exist. Taste-based beats, music videos and playlists are being built on the unmerged branch claude/buddy-media-studio. | `website/music-studio.html`, `website/content-desk.html`, `website/hollywood-studio.html` |
| Vibe coding, app and game builder, 4D | 19 | PARTIAL | The word-to-game maker, phone game builder and 4D simulation work and pass tests on the unmerged branch claude/buddy-own-tools. A model-backed app builder is being built on claude/buddy-app-builder. | `website/vibe-maker.js`, `website/game-builder.js`, `website/space-4d.js`, `tests/buddy-game-and-4d.test.mjs` |
| Reverse engineering | 4 | PARTIAL | DreamCo's own reader and study method work and pass tests on the unmerged branch claude/buddy-own-tools. It cannot decompile programs or watch running ones. | `reverse_engineer/native.py`, `website/reverse-engineer.html`, `tests/reverse-engineer.test.mjs`, `tests/test_reverse_engineer_native.py` |
| GitHub Actions and checks | 36 | CONTRADICTORY | 335 workflows, and 231 can start on one pull request. That burns the hourly API limit and fails checks that found nothing. Several checks stay red on purpose because they truthfully report untrained models. | `.github/workflows`, `CLAUDE.md` |
| Competitors and research | 52 | PARTIAL | A ten-competitor table exists. Most cells still say Not checked. | `docs/COMPETITOR_COMPARISON.md` |
| Everything else | 558 | Not grouped | Bot pages, reports and notes that fit no area | |

## The three money paths

### 1. Deal and business reports

The calculators and 21 industry playbooks are built and tested (#21169). Numbers can be checked by tests, a person can review each report, and it costs nothing to run.

Minimum to launch:

- Merge #21169
- Order form and report export (T11)
- Honest offer page (T10)
- Payment Links until checkout is on
- Refund rule and terms (T05)

A stranger can rely on it when every number in the report comes from a tested calculator, the report says it is not financial or legal advice, and a person checked it before it went out.

### 2. Small-business websites

Buddy's game maker and app builder already produce working pages in the browser, and a website is easy to check: it opens on a phone or it does not.

Minimum to launch:

- Merge the app builder (T01)
- Hand-over, preview and accessibility check (T13)
- Client questionnaire (T14, T15)
- Security review (T09)

A stranger can rely on it when the site passes phone and accessibility checks, the client owns every file, and nothing is copied from another site.

### 3. Creator content kits

Artists the owner knows want content help now. Original beats, beat-synced promo videos and a posting plan need no voice or face cloning, so they are safe to sell first.

Minimum to launch:

- Merge and review the media studio (T16)
- Offer and posting template (T17)
- Platform rules check (T18)

A stranger can rely on it when every beat and video is original, nothing imitates a named artist, and the kit says how it was made.

## Trust and safety gates

These must hold before any stranger pays.

- **Security:** no high findings open (T09). Secrets stay in the host's settings, never in the repository.
- **Privacy:** collect only what an order needs. Users can delete their data (T07). No tracking scripts.
- **Consent:** no real person's voice or face without their signed consent. Nobody under 18, and no public figures.
- **Content rules:** no copying another product, artist or website. Reverse engineering only for things you own, have a license for, or have permission to study.
- **Abuse:** sign-in and rate limits on every form. A person reviews every order before delivery.
- **Honest labels:** each page says what works today (T08), using Planned, Documented, Implemented, Repository-tested, Sandbox-tested, Integration-tested, Live-verified or Production-ready.
- **Incidents:** a public status page (T07). Complaints get an answer within 2 days. A wrong claim is fixed and written up.
- **Already-explained failures:** the table in `CLAUDE.md` stays true. The checks that report untrained models stay red until models are trained. Nobody forces them green.

## How each step is proven

| Milestone | Proof |
|---|---|
| M0 | Website JS tests and focused Python suites pass on main; the live site serves every sitemap address; no API-limit failures on three pull requests. |
| M1 | Deletion and status tests; security review with no high findings; a friend who has never seen Buddy signs in, reads the terms and deletes their data without help. |
| M2 | Calculator tests for every number in a report; three sample reports checked by the owner; one paid test order and refund in Stripe test mode. |
| M3 | Five sample sites pass phone and accessibility checks; one real client delivery. |
| M4 | Audio and video measurement tests; one artist uses a kit and says it saved time. |
| M5 | Ten users for two weeks; the targets below, measured weekly. |
| M6 | Lesson checks, a held-back test score for the first model, and voice gates measured before any voice is sold. |

Pilot targets:

- Every order delivered within the promised time: at least 9 of 10.
- Refunds under 10% of orders.
- No complaint about personal data or a wrong claim left unanswered for more than 2 days.
- Every delivered report's numbers match the calculator tests.
- Every delivered website passes the phone and accessibility checks.
- Zero uses of a real person's voice or face without recorded consent.

## Work queue

Do the tasks in order. A task starts only when the tasks it waits for are done.

### M0: Clean main and switch on the basics

Everything finished so far is merged, the live site shows it, and checks are calm.

| Task | Helper | Size | Waits for | Do | Done when |
|---|---|---|---|---|---|
| T01 | Claude | M | Nothing | Merge the finished branches in this order: #21169 industries, claude/buddy-own-tools, then each of claude/buddy-app-builder, claude/buddy-media-studio, claude/voice-clone-ready and claude/buddy-247-training after its own review. Rebuild the search index after each. | All merged with merge commits; website JS tests and the focused Python suites pass on main. |
| T02 | Copilot | M | Nothing | Calm GitHub Actions (ChatGPT job 2 in docs/AI_HELPER_PACKAGES.md moves to Copilot): combine the duplicate workflows, starting with the two CodeQL ones, without losing a check. | A table of every combined check, the same checks still covered, and no 'API rate limit exceeded' on the next three pull requests. |
| T03 | Gemini | M | Nothing | Fix the 121 broken file references in documents. Claude prepares the folder. | The gap audit shows 0 broken references after regeneration. |
| T04 | Copilot | S | Nothing | Make the pricing page honest: list only features that work today and mark the rest Coming later. | Every listed feature links to a working page; a test fails if a Coming-later item is shown as included. |

### M1: Trust before strangers

A stranger can sign in, read honest terms, delete their data, and see what Buddy can and cannot do.

| Task | Helper | Size | Waits for | Do | Done when |
|---|---|---|---|---|---|
| T05 | ChatGPT | M | Nothing | Rewrite the privacy policy, terms and AI terms in plain words for the three services, including refunds, data deletion, AI limits and consent for any voice or face. | Under 1,500 words each, reading age about 12, every promise matches real code; marked 'needs a lawyer's review'. |
| T06 | Grok | S | Nothing | Research what a US sole trader must show customers when selling AI-made reports, websites and music: refund law basics, FTC AI and endorsement rules, sales tax on digital services in the owner's state, and music licensing basics. Links and dates for every fact. | A sourced table; anything unclear says 'ask a lawyer or accountant'. |
| T07 | Claude | M | T05 | Add a 'Delete my data' flow and a public status and incident page that reads the real health check and the honest status labels. | Tests prove deletion removes the user's rows and session; the status page shows 'off' for anything not configured. |
| T08 | Copilot | S | T07 | Put 'What Buddy can and can't do' on the Buddy chat page and every service page, generated from this plan's area table. | One shared component; a test checks it matches the generated plan. |
| T09 | Claude | M | T07 | Security review before strangers arrive: dependency audit, secret scan review, sign-in, rate limits, file uploads and the public pages. | No high findings open; each fix has a regression test. |

### M2: First money: deal and business reports

A paying customer gets a human-checked report built from Buddy's calculators.

| Task | Helper | Size | Waits for | Do | Done when |
|---|---|---|---|---|---|
| T10 | ChatGPT | M | T05 | Write the deal-report and business-plan-report offers: what the buyer gets, an example report, price ideas, delivery time and the refund rule. | A one-page sales page and one sample report a stranger would understand. |
| T11 | Copilot | M | T01, T10 | Add an order form that sends the customer's inputs to the owner's queue, and a report export (PDF or print page) from the calculators. | An order produces a report from the real calculator; tests cover the numbers and the empty-field cases. |
| T12 | Grok | S | Nothing | Price check: what five competitors charge for real-estate deal analysis and simple business plans, with links. | A sourced price table. |

### M3: Second money: small-business websites

A paying customer gets a working one-page website built with Buddy's app builder and checked by a person.

| Task | Helper | Size | Waits for | Do | Done when |
|---|---|---|---|---|---|
| T13 | Claude | L | T01, T09 | Harden the app builder for paid client work: project hand-over as a zip, a preview link, an accessibility check, and a human review step before delivery. | Five sample small-business sites built end to end; each passes the accessibility and phone checks. |
| T14 | ChatGPT | S | T05 | Write the website service offer, a client questionnaire and the hand-over guide. | A sales page, a 10-question brief and a one-page guide. |
| T15 | Gemini | S | T14 | Build the client questionnaire as a Google Form feeding a Google Sheet the owner controls. | A test entry lands in the Sheet; the form links to the privacy page. |

### M4: Third money: creator content kits

An artist gets original beats, a beat-synced promo video and a posting plan, with no voice or face cloning.

| Task | Helper | Size | Waits for | Do | Done when |
|---|---|---|---|---|---|
| T16 | Claude | M | T01 | Review the media studio branch for paid use: audio quality numbers, export formats, and that nothing imitates a named artist or uses a real likeness. | A written pass or fail for each check, with fixes merged. |
| T17 | ChatGPT | M | T16 | Write the creator content kit offer and a 30-day posting plan template for artists and small brands. | A sales page, a sample kit and a template. |
| T18 | Grok | S | Nothing | Check the current rules for uploading original AI-assisted music to the main streaming services and short-video apps, with links. | A sourced table of what each allows and what labels they need. |

### M5: Pilot with 10 real users

Ten people use it for two weeks; the numbers decide what comes next.

| Task | Helper | Size | Waits for | Do | Done when |
|---|---|---|---|---|---|
| T19 | Copilot | M | T08, T11 | Add privacy-respecting pilot measures: orders, completions, refunds, complaints, time to deliver, stored on our own server, no tracking scripts. | A dashboard shows the numbers; tests prove no personal data is stored in the measures. |
| T20 | Gemini | S | T19 | Weekly pilot summary from the exported measures and the complaint log into a Google Sheet. | One sheet per week with the targets below marked pass or fail. |
| T21 | Claude | S | T20 | Read the pilot results and decide what to keep, fix or stop. Update this plan. | This plan regenerated with the decision written in. |

### M6: Grow the long-term engines

Real lessons, the first trained model, and voice cloning only after its gates pass.

| Task | Helper | Size | Waits for | Do | Done when |
|---|---|---|---|---|---|
| T22 | ChatGPT | L | T02 | Finish one full bootcamp path, DreamCodeLab (ChatGPT job 3), then one division per job. | Six real lessons with answer keys, a phone page and a study runner, all tested. |
| T23 | Gemini | L | Nothing | Write lessons for the 65 MasterBot trainer paths, five at a time. | Each batch passes the lesson checks and Claude's review. |
| T24 | Grok | S | Nothing | Find openly licensed training data for the first three division models, quoting the exact license sentence, plus current free GPU limits (Grok job 3). | A sourced table the owner can approve into data/training/source_registry.json. |
| T25 | Claude | M | T24 | Run the first real training trial on approved data and replace the 40-week estimate with a measurement. | One model trained, scored on a held-back test, with a receipt. |
| T26 | Copilot | M | T09 | Fix the four design gaps in the own voice model listed in docs/VOICE_AND_IMAGE_STATUS.md before any GPU time. | Tests prove order, timing and pitch now change the output, and the vocoder has a training script. |
| T27 | Grok | S | Nothing | Fill the competitor table (Grok job 1). | No 'Not checked' cells left; every fact has a link and date. |

## Sharing the work so no helper runs out

Sizes count as S = 1, M = 2, L = 4 units.

| Helper | Best at | Units | Share | Keep in mind |
|---|---|---|---|---|
| Claude | Hard multi-file engineering, security review, merging, checking other helpers' work | 15 | 31% | Most expensive use. Save it for review, merges and hard fixes. |
| Copilot | Small in-repo edits as pull requests, test fixes, wiring | 10 | 20% | Included in the paid GitHub plan. One issue per task. |
| ChatGPT | Writing: lessons, policies in plain words, help pages, sales pages, emails | 11 | 22% | Send one writing job at a time. |
| Grok | Current facts: prices, competitors, laws by state, licenses, with links | 5 | 10% | Research only. No repository edits. |
| Gemini | Reading large folders of files at once, Google Search Console, Sheets and Forms | 8 | 16% | Works from uploaded folders. Returns files or a zip. |

Send each helper one task at a time. Claude checks every result before it reaches `main`.

## First prompt for each helper

### Claude

```text
Work in DreamCo-Technologies/Dreamcobots. Read CLAUDE.md, AGENTS.md and docs/BUDDY_END_TO_END_LAUNCH_PLAN.md. Do task T01: review and merge the finished branches in the listed order with merge commits, rebuilding the search index after each. Do not weaken a test. Finish with what passed, what failed and why, and what you did not test.
```

### Copilot

```text
Read CLAUDE.md, AGENTS.md and docs/BUDDY_END_TO_END_LAUNCH_PLAN.md. Do task T04: make website/pricing.html list only features that work today, marking the rest 'Coming later', and add a test that fails if a Coming-later item is shown as included. Open a draft pull request.
```

### ChatGPT

```text
Work in DreamCo-Technologies/Dreamcobots. Read docs/BUDDY_END_TO_END_LAUNCH_PLAN.md. Do task T05: rewrite website/privacy.html, website/terms.html and website/ai-terms.html in plain words for three services (deal reports, small-business websites, creator content kits). Cover refunds, data deletion, what AI can get wrong, and written consent for any voice or face. Under 1,500 words each. Only promise what the code does. Mark them 'needs a lawyer's review'. Open a draft pull request.
```

### Grok

```text
Do task T06 from docs/BUDDY_END_TO_END_LAUNCH_PLAN.md in github.com/DreamCo-Technologies/Dreamcobots. For a US sole trader in [STATE], selling AI-assisted reports, websites and original music: refund rules, FTC rules on AI and endorsements, sales tax on digital services, and music licensing basics. Give a link and today's date for every fact. Write 'ask a lawyer or accountant' where it is unclear. Return a table.
```

### Gemini

```text
I'm uploading a folder with the document gap audit and the documents it names. Do task T03: for each broken file reference, find the file it should point to in the folder list, or say 'no match'. Return the changed Markdown files as a zip, plus a table of old path, new path and reason.
```

## Only the owner can do these

- [ ] Settings > Pages > Source: GitHub Actions, then run the Pages workflow on main.
- [ ] Add the site to Google Search Console and submit sitemap.xml and library-sitemap.xml.
- [ ] Create a Stripe account in test mode, then add STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET and DATABASE_URL to the server host. Switch to live keys only after a full test purchase and refund.
- [ ] Until checkout is on, take the first payments with Stripe Payment Links or invoices you create yourself.
- [ ] Register a Google or GitHub sign-in app and add its keys and exact callback URL.
- [ ] Have a lawyer read the privacy policy and terms before the first stranger pays.
- [ ] Approve each training data source in data/training/source_registry.json.
- [ ] Review the secret-scan exceptions in #21091 and approve or reject them.
- [ ] Allow GitHub Actions to open pull requests, or leave that job red.
- [ ] Add BUDDY_HEALER_TOKEN and BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY, or turn those workflows off.
- [ ] Decide the prices and the refund rule.
- [ ] Get signed consent from every person whose voice or face is used.

## Not yet

- Selling voice or face cloning. The models are untrained and the consent flow is not live.
- Autonomous money-making bots that act without a person approving each step.
- Training all 120 models at once. Approved data comes first, and then one model, measured.
- Paid AI subscriptions or GPU rental. Everything stays on free tiers.
- New divisions, bots or study paths before the first three services make money.
- Claims of production-ready, certified, accredited or Hollywood-ready without measured evidence.

This plan is not legal, tax or financial advice.
