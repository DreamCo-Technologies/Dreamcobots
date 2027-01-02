# Buddy-first revenue operations and collaborative work

## Product direction

Buddy should prepare as much legitimate, safe and authorized work as possible before asking a person to act. The Hustler & R&D extension currently stages opportunity plans, local product-page drafts, research hypotheses and collaboration proposals. It does not itself deploy products, execute customer work, monitor markets continuously or claim realized revenue.

Revenue is recognized only when receipts, refunds, fees, costs and cash settlement are evidenced in the canonical Watchtower records.

## Three operating arrangements

1. **Buddy-led preparation:** Buddy researches, scores opportunities, prepares product and software specifications, drafts content and organizes evidence. Actual purchases, account access, public release, legal signatures and other human gates remain separate.
2. **Owner + Buddy:** Buddy prepares repeatable work; the owner supplies authority, expertise, relationships, physical presence or decisions where genuinely required. A plan must state why a human is needed.
3. **Multi-user collaboration proposal:** Buddy may propose a collaborator only when a defined task requires expertise not available in the current plan. It stages an exact work plan, approved data scopes and optional revenue-share proposal for participant review. It does not invite people, share files or activate a team automatically.

## Revenue collaboration contract

The module `buddy/hustler_rnd/collaboration.py` implements deterministic Buddy-first task assignment, collaborator expertise matching, scope checks and accounting-only net distribution.

- Collaborator data scopes require a trusted host authorization callback. The default denies access.
- Plan activation requires a trusted participant identity/signature verifier for every participant's acceptance of the exact plan digest. The default denies activation.
- Every collaborator must be assigned at least one task requiring their expertise. Unused collaborators are rejected.
- Revenue shares are integer basis points and must total exactly 10,000 (100%). They remain proposals until every human participant accepts the same plan digest.
- Refunds, platform fees and explicitly approved expenses are deducted before calculating proposed distributions. A negative net result is recorded as an unrecovered loss, not a payout.
- The module never signs contracts, moves money, creates legal partnerships, promises income or decides tax treatment. Actual payment execution, written agreements and tax/legal review remain separate human-authorized steps.
- Cross-user data access is denied by default. A collaborator receives no other user's files, credentials, customers or private Buddy memory through this module.

## Operating loop

Discover demand → verify source authorization and rights → estimate costs and downside → select Buddy-led or owner-assisted work → allocate only necessary tasks → stage a sandbox deliverable → test and verify → obtain owner/participant approval → deliver through separately authorized systems → reconcile receipts/refunds/costs → calculate proposed shares → separately authorize any payout.

## Metrics and reporting requirements

The canonical Watchtower feed should keep opportunities discovered, evidence-complete opportunities, validated unit economics, staged builds, accepted collaboration plans, active human tasks, owner time requested, verified revenue receipts, refunds, fees, approved costs, net distributable revenue and paid-out receipts as separate measures. Forecasts and unsigned proposals must never be displayed as realized income. The collaboration metrics are reporting requirements; a complete Command Center view is not claimed by this extension.

## Boundaries

No spam, deception, fake reviews, pyramid schemes, guaranteed-return claims, unauthorized scraping, unapproved purchases, live trades, customer outreach, legal filings, medical claims, unsafe lab actions or unapproved publishing. Provider quotas, commercial rights, privacy, security, jurisdiction and human approvals are mandatory gates.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/hustler_rnd/collaboration.py](../buddy/hustler_rnd/collaboration.py); focused test: [tests/test_buddy_hustler_collaboration.py](../tests/test_buddy_hustler_collaboration.py).
