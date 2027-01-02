# Buddy Real-Estate Buyer Workspace

## Location

The private buyer workspace is part of \`website/buddy-command-center.html\` and \`website/buddy-command-center.js\`, under the heading **Buyer Registry & Deal Matching**.

## Capabilities

- Create or update an opaque buyer ID in the required `buyer-...` namespace and investment buy box.
- Set target states, ZIP prefixes, property types, purchase-price range, maximum repairs, and maximum combined purchase-plus-repairs LTV.
- Record an operator's review of cash-capacity proof, a vault reference, verification time, and expiry.
- Record source/provider terms review and buyer consent to receive deal summaries.
- Deactivate a buy box or revoke deal-summary consent by updating the same buyer ID.
- List the authenticated owner's own buy boxes.
- Match a property against current, active, consented buy boxes using the server clock.

## API

- \`GET /api/buddy/real-estate/buyers\`
- \`PUT /api/buddy/real-estate/buyers\`
- \`POST /api/buddy/real-estate/buyers/match\`

The API derives ownership from the verified OAuth session, requires same-origin writes, uses PostgreSQL RLS, and returns opaque buyer IDs only. The browser uses same-origin credentials and never sends owner or tenant IDs.

## Operating rules

- Do not enter buyer names, email addresses, phone numbers, bank account numbers, or personal circumstances.
- Cash-capacity review is an operator assertion with a proof reference. It is not independent validation of balances or funds.
- Expired or future-dated proof, missing review, missing consent, or unreviewed terms block matching.
- A match is not an offer, agreement, proof of currently available funds, or buyer commitment.
- No outreach, packet delivery, negotiation, offer submission, escrow, or other external action is performed.
- Human review is required before transaction-specific sharing or action.

## Validation boundary

The UI, API, schema, and migration are committed. Browser interaction tests, PostgreSQL owner-isolation integration tests, migration execution, and exact-head CI must pass before the feature can be considered verified. No live MLS, county, auction, or third-party buyer feed is connected by this workspace.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/real-estate-buyer-storage.ts](server/real-estate-buyer-storage.ts)
- [website/buddy-workspace.html](website/buddy-workspace.html)
- [website/buddy-workspace.js](website/buddy-workspace.js)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-workspace.test.mjs](tests/buddy-workspace.test.mjs)
