# Buddy-first revenue operations and collaborative work

## Product promise

Buddy should complete as much legitimate, safe, authorized work as it can before asking the user to do anything. It researches, plans, drafts, builds, tests in an authorized sandbox, prepares delivery packets, monitors permitted metrics and repairs failures. It does not claim revenue until receipts, refunds, fees, costs and cash settlement are evidenced.

## Three operating arrangements

1. **Buddy-led:** Buddy performs research, product design, software work, content drafts, analysis, bookkeeping preparation and follow-up preparation. The owner is involved only at genuine human gates such as identity proof, legal signatures, account authorization, physical work, regulated judgment, negotiations and final publication or purchase approval.
2. **Owner + Buddy:** Buddy does the preparation and repeatable work; the user contributes the tasks that require their authority, expertise, relationships, physical presence or decisions. Buddy must show the exact reason a human is needed and minimize the user's time.
3. **Multi-user collaboration:** Buddy can propose a team when a project needs additional expertise, capacity, capital or access. It assigns only the necessary work, keeps each user's data private by default, and stages an exact work plan, scope, ownership and revenue-share proposal for every participant to accept.

## Revenue collaboration contract

The module `buddy/hustler_rnd/collaboration.py` implements deterministic Buddy-first task assignment, collaborator expertise/scope matching and accounting-only net distribution. Collaborator data scopes require a trusted host authorization callback, and plan activation requires a trusted participant identity/signature verifier for every participant's acceptance of the exact same plan digest. Both integrations fail closed by default.

- Collaborators are not added simply to make a team look larger. A task must need their expertise or capacity.
- Revenue shares are integer basis points and must total exactly 10,000 (100%). They are proposals until all human participants accept the same immutable plan digest.
- Refunds, platform fees and explicitly approved expenses are deducted before calculating proposed distributions. A negative net result is recorded as an unrecovered loss, not a payout.
- Buddy never signs contracts, moves money, creates legal partnerships, promises income or decides tax treatment. Written agreements, tax/legal review and actual payment execution remain separate human-authorized steps.
- Cross-user data access is denied by default. A collaborator receives only explicitly approved data scopes. A revenue split does not grant access to another user's files, credentials, customers or private Buddy memory.

## Operating loop

Discover demand → validate source and rights → estimate costs and downside → select Buddy-led/owner-assisted/team mode → allocate tasks → build a sandbox deliverable → test and verify → owner/participant approval → customer delivery → reconcile receipts/refunds/costs → calculate proposed shares → human-authorized payout → monitor and improve.

## Metrics

Command Center should report opportunities discovered, evidence-complete opportunities, validated unit economics, staged builds, accepted collaboration plans, active human tasks, hours requested from the owner, verified revenue receipts, refunds, fees, approved costs, net distributable revenue and paid-out receipts separately. Forecasts and unsigned proposals must never be displayed as realized income.

## Boundaries

No spam, deception, fake reviews, pyramid schemes, guaranteed-return claims, unauthorized scraping, unapproved purchases, live trades, customer outreach, legal filings, medical claims, unsafe lab actions or unapproved publishing. Provider quotas, commercial rights, privacy, security, jurisdiction and human approvals are mandatory gates.
