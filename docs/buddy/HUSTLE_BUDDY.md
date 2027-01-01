---
title: Hustle Buddy, helping a person make money safely
category: buddy-money
summary: How Buddy finds paid work a person is willing to do, starts and runs a business with them, and does as much of the work as is safe, with every outside step approved by the person.
sources:
  - buddy/hustle_buddy/
  - config/hustle_buddy/money_paths.json
  - money/buddy_hustle_engine.py
  - buddy/hustler_rnd/risk_gate.py
  - buddy/gps/hustle_ledger.py
---

# Hustle Buddy

Hustle Buddy is the part of Buddy that helps its person make money. It asks what the
person is good at and willing to do, shows the best ways for them to earn, and then
works alongside them to start and run it. Buddy does the research, drafting, planning,
pricing and follow-up drafts. The person approves every step that reaches the outside world.

It builds on what DreamCo already had:

| Existing piece | What Hustle Buddy uses it for |
|---|---|
| `money/buddy_hustle_engine.py` | Score for each opportunity, blended into the ranking |
| `buddy/hustler_rnd/risk_gate.py` | Fail-closed approval gate for every outside step |
| `buddy/gps/hustle_ledger.py` | Tamper-evident ledger behind the revenue tracker |
| `money/hustle_catalog.yaml` principles | No guaranteed income, approval for material actions |

## 1. Getting to know the person

`intake()` asks 12 plain questions (`INTAKE_QUESTIONS`): skills, interests, hours,
remote or local, area, vehicle, starting budget, risk comfort, what they will and won't
do, a monthly money goal, and the bigger goal. It refuses to collect ID numbers, bank
details or passwords.

## 2. Matching money paths

`match()` ranks the paths in `config/hustle_buddy/money_paths.json`. The categories are gigs, freelance,
local services, reselling, content, small businesses and DreamCo's own sellable services.

Each path is scored on:

- estimated hourly value
- start-up cost against the person's budget
- days to the first dollar
- skill fit
- risk fit
- the existing engine score

Paths that need work the person won't do, or in-person work when they asked for remote,
or a vehicle or skill they don't have, are left out, with the reason shown. Every match comes with a
first-week task list that says who does each step.

All money figures are ranges marked as estimates, never promises.

DreamCo services may be offered only once they are verified as sellable
(evidence stage `sandbox_verified` or higher).

## 3. Starting and running the business

`start_business()` builds a plan with:

- an idea check of 7 questions, including "ask 5 real people before building"
- a simple plan with the earning estimate
- pricing from `price_floor()`: costs plus the person's time plus platform fees
- first-customer steps
- a task queue: the first week, then daily and weekly tasks

`daily_queue()` splits each day into Buddy's work and the person's work.
`RevenueTracker` logs sales and expenses on the ledger. Only money the person marks as
received counts as earned. Buddy's expected sales are kept apart as estimates.

## 4. The autonomy ladder

| Level | Name | Buddy may, without asking first |
|---|---|---|
| 0 | watch | Research and draft, only when asked |
| 1 | helper (start) | Research, draft, plan, price and analyze on its own |
| 2 | assistant | Also keep the task queue and schedule its own drafting and follow-up drafts |
| 3 | partner | Run the whole local workflow for that job |

A job type moves up one level only after 20 verified results averaging 90% or more.
Each new level needs fresh proof. Poor results (below 75%) move it down.

**At every level**, these always need the person's one-time approval:

- spending money or paying for a tool
- signing up for accounts
- sending messages or contacting customers as the person
- posting or publishing
- accepting terms
- moving money
- applying for credit or bids

The approval is tied to the exact action: change the amount or the recipient and it no longer counts.
It expires, and it must be confirmed by the host. Flags inside the request can't approve anything.
The words of a message or post are part of the approved action, so editing a draft after approval needs a new approval.
An approval works once: using it again is refused. A host can pass `consume_approval` so single use also holds across restarts.
Details can't change what kind of action it is: `action_type` and `job_type` always come from Buddy's own call.

Trading and investment advice are blocked completely. Unknown actions are blocked.

## 5. Honesty rules

`check_draft()` runs on every piece of text in an outside step, wherever it sits, before the step can reach the approval queue. Line breaks can't hide a claim. It blocks:

- promises of guaranteed income
- fake reviews or pretending to be a customer
- spam or bought contact lists
- fake urgency
- investment tips

It also warns when an affiliate link isn't disclosed or a draft makes health or legal claims.
Buddy suggests a professional for legal, tax and insurance details, and follows each platform's rules.

## 6. How Buddy talks

Buddy talks like a warm, honest friend (`TONE_RULES`). It:

- remembers the person's goals
- celebrates real wins with real numbers
- is straight about slow weeks
- respects the person's limits and encourages rest

Every fifth session it points the person toward real people: mentors, local business groups, free classes, friends and family. Buddy is meant to be a great helper in someone's life, not their only one.

## Tests

`tests/test_hustle_buddy.py` checks intake, matching, plans, the tracker, honesty,
the ladder and the approval gates. It tries to get past the gates with payload flags,
changed amounts, expired or unverified approvals, top-level trust, and trading. Every attempt must fail.
CI runs it in `.github/workflows/hustle-buddy.yml`.
