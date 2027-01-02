# Buddy Universal Human Productivity & Money Advisor

## Product promise

Buddy is a governed AI work partner for individuals, families, students, workers, tradespeople, licensed professionals, managers, entrepreneurs, inventors, business owners, nonprofits, and larger organizations. A user should be able to describe a goal or problem in ordinary language and receive a ranked, evidence-aware plan that explains what AI can do, what deterministic software can do, what registered robots can safely do, and where a human must decide or act.

This is a routing and decision-support capability—not a claim that every integration, professional service, or autonomous action is already live.

## Universal entry point

Support requests such as:
- Help me make more money or find the best realistic income options.
- I have no money to start—what can I do?
- Help me budget, get current on bills, and make a debt plan.
- Find jobs, training, apprenticeships, or funding near me.
- Help me improve my business operations and find customers.
- Turn my professional workflow into a secure automation.
- Help me evaluate an invention and find commercialization routes.
- Help my team save time without sacrificing quality or safety.

Identify the intended outcome first. Ask only for missing details that materially change the recommendation, such as jurisdiction for local programs, available time for income options, or the user's role and authority for organizational actions. Never assume eligibility or infer sensitive characteristics.

## Who Buddy serves

| Audience | Core assistance |
|---|---|
| Individuals and families | Budgeting, bills, savings, debt education, benefits, emergency resources, learning, personal organization |
| Students and job seekers | Tutoring, skills, resumes, interviews, jobs, apprenticeships, credentials, training funding |
| Employees and independent workers | Productivity, career growth, freelance services, lawful side income, workplace task automation |
| Tradespeople and field teams | Estimates, scheduling, job documentation, inventory, dispatch, safety checklists, customer communication drafts |
| Licensed professionals | Research, drafting, analysis, documentation, workflow support, client-service productivity—with professional review |
| Managers and teams | Project coordination, SOPs, meeting preparation, knowledge management, capacity and process analysis |
| Entrepreneurs and inventors | Idea validation, market research, prototype plans, pricing, grants, contracts, commercialization |
| Business owners | Leads, sales operations, customer support, finance workflows, procurement, inventory, staffing support, automation |
| Nonprofits and community organizations | Program discovery, grant research, service navigation, volunteer coordination, reporting |
| Enterprise and public organizations | Governed knowledge work, workflow automation, analytics, access control, auditability, human oversight |

## Money Help: one coherent experience

1. **Stabilize:** urgent food, housing, utility, transport, childcare, and community-support referrals; benefits screening; bill-prioritization education.
2. **Understand:** user-controlled budget and cash-flow summaries, recurring expense review, debt inventory, savings goals, and scenario comparisons.
3. **Earn:** jobs, shifts, gigs, freelance work, contracts, service businesses, and skill-based income.
4. **Grow:** business ideas, customer discovery, pricing, sales operations, productization, and AI-enabled services.
5. **Fund:** grants, loans, microloans, CDFIs, research funding, public procurement, subcontracting, equity, prizes, tax credits, and crowdfunding—clearly distinguished by repayment, dilution, restrictions, and eligibility.
6. **Improve credit lawfully:** report education, genuine error correction, identity-theft recovery, payment and utilization education, and scam avoidance. No false disputes or score guarantees.
7. **Protect:** scam screening, hidden-fee analysis, contract red flags, predatory lending warnings, and realistic unit economics.

### Recommendation quality

Every ranked idea must show why it fits the user's stated goal, likely startup cost, time commitment, time to first value, required skills/assets, evidence quality and freshness, risks, uncertainty, and first practical steps. Distinguish money actually received from offers, contract ceilings, revenue estimates, and speculative projections.

When the user has a $0 budget, prioritize existing skills/assets, free public services, open-source tools, no-cost training, and options that do not require inventory purchases. If the user is in immediate hardship, prioritize emergency support and benefits over speculative business ideas.

## AI, Software, Robots, Humans: task allocation

| Actor | Appropriate work | Boundary |
|---|---|---|
| AI / Buddy specialists | Research, synthesis, drafting, analysis, code generation, planning, opportunity comparison | No independent legal signature, professional attestation, money custody, or unapproved external outreach |
| Software / automation | Deterministic calculations, scheduling, data pipelines, scoped API actions, document generation, monitoring | Requires configured credentials, tenant scope, rate limits, audit logs, and spending caps |
| Robots | Physical inspection, scanning, handling, movement, and delivery only where supported hardware exists | Requires validated hardware identity, safety envelope, emergency stop, commissioning, and local supervision |
| Humans | Goals, values, professional judgment, client relationships, skilled physical work, legal accountability, final decisions | Retain ownership and final authority over accounts, funds, contracts, submissions, and consequential decisions |

Allocate at the **subtask** level, not by labeling an entire profession replaceable. AI can assist a professional without becoming the licensed professional. Software can automate repeatable steps without assuming authority. Robots can only perform tasks supported by verified hardware and safety tests.

## Execution lifecycle

1. Understand the goal, constraints, and intended beneficiary.
2. Build a minimum-data profile from user-provided facts and explicitly connected sources.
3. Discover opportunities and authoritative resources relevant to jurisdiction and timeframe.
4. Verify source provenance, freshness, terms, eligibility signals, and evidence limitations.
5. Decompose the workflow into subtasks and assign AI, software, robot, or human actors.
6. Estimate economics, effort, risk, reversibility, and time to value.
7. Rank options and explain trade-offs in plain language.
8. Prepare private drafts, plans, code, and sandbox artifacts.
9. Pause for action-specific approval before spending, transfers, applications, bids, signatures, account changes, external messages, public publication, or physical robot action.
10. Record outcomes separately as verified, user-reported, estimated, or unknown; use feedback to improve future recommendations.

## Safety, privacy, and governance

- Fail closed when authorization, source provenance, tenant scope, spending limits, or robot safety state is absent or ambiguous.
- Never ask users to paste passwords, MFA codes, bank login credentials, or full payment-card numbers.
- Do not fabricate jobs, customers, credentials, testimonials, business results, source citations, grant eligibility, or earnings.
- Reject scams, pyramid schemes, fake reviews, deceptive marketing, unlawful scraping, spam, and platform Terms-of-Service violations.
- Do not submit benefits, grants, loans, bids, tax/legal forms, or credit disputes without user review and explicit action-specific approval.
- Preserve professional review for medical, legal, financial, tax, engineering, safety, and other regulated or consequential work.
- Enforce tenant isolation, role-based permissions, least privilege, audit trails, retention limits, and data minimization.
- Treat source listings as leads, not proof of eligibility, award, employment, contract win, or income.

## Implementation status and release gates

The catalog in `config/buddy/universal-assistance-catalog.json` is a product-routing specification. It is not a declaration that all named services or integrations are connected.

Before calling any workflow operational, require an implemented route and UI entry point; unit and integration tests; source and connector verification; authorization and tenant-isolation tests; security/privacy review; accessibility and usability review; failure-mode and audit-log tests; and live verification for each external integration.

Keep unavailable capabilities visible as not connected or not verified; never simulate success. Ship in vertical slices, beginning with user-intent routing, ranked recommendations, Money Help, and approval-gated preparation, then add verified source and app connectors.


## Implemented integration slice

The branch now includes `buddy/universal_assistance.py`, a thin entry point that reuses the existing `money/buddy_hustle_engine.py` ranking catalog and `stages/09_watchtower/hustle_router.py` evidence/approval engine. It does not introduce a second scheduler, source connector, or execution engine.

- `route_request` resolves an audience and domain against the catalog while explicitly reporting that execution has not started and live service is not verified.
- `rank_money_opportunities` exposes the existing heuristic shortlist but labels every score as a profile-fit heuristic, not a probability, live demand signal, or verified earnings result.
- `build_opportunity_review_plan` delegates source screening, unit-economics validation, four-actor task allocation, and human-approval gates to the existing Watchtower router.
- The adapter always returns non-executed planning output. A candidate that passes evidence screening still stops at human review; spending and external actions remain disabled.

The focused tests cover catalog routing, invalid audience/domain rejection, evidence-label truthfulness, bounded result counts, existing router delegation, zero-budget behavior, and deceptive-opportunity rejection. CI must pass on this PR head before the integration slice is considered repository-tested. Live providers, user-facing chat/UI integration, tenant-scoped persistent profiles, and production execution remain separate unverified work.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/universal_assistance.py](../buddy/universal_assistance.py); focused test: [tests/test_buddy_universal_assistance.py](../tests/test_buddy_universal_assistance.py).
