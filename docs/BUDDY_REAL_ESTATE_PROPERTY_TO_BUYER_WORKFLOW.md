# Buddy Property-to-Buyer Evidence Workflow

## Purpose

This offline workflow connects the property-only Watchtower signal normalizer, the owner-scoped buyer buy-box registry, and conservative deal underwriting into one deterministic review path.

It is an evidence orchestration layer, not a live lead-generation or transaction service.

## Processing sequence

1. Validate and minimize a supplied source record with `stages/09_watchtower/real_estate_signals.py`.
2. Reject prohibited personal-life-event signals. Only property or explicitly marketed transaction facts are eligible.
3. Require source provenance, source terms review, explicit marketing for sale, verified seller/representative authority, and an approved jurisdiction workflow before buyer matching.
4. Hold missing, stale, future-dated, or unverified source evidence. The default freshness window is seven days; callers may select one to thirty days.
5. Match the property against the authenticated owner's own active buy boxes. Buyer proof must be operator-reviewed, unexpired, not future-dated, terms-reviewed, and consented to deal summaries.
6. Bind only the returned opaque buyer IDs and evidence flags to the underwriting input.
7. Run conservative underwriting without writing a GPS ledger event. A qualifying result is only a human-review candidate.

## Human and privacy boundaries

- No owner names, personal contact details, family relationships, or sensitive life circumstances are echoed or stored by the workflow.
- No skip tracing, seller outreach, buyer outreach, deal-packet delivery, offer submission, negotiation, escrow, or external write is performed.
- Buyer IDs remain opaque. Cash-capacity proof is an operator-reviewed assertion with a vault reference, not independent bank verification.
- Buyer match is not an offer, commitment, proof of funds availability, or transaction approval.
- A zero-upfront-cash result is not guaranteed; deposits, inspections, title, legal, access, and termination obligations may still create cost or liability.
- State/jurisdiction approval is a required input and must be reviewed for the exact workflow by qualified counsel. The code does not provide legal advice.

## Evidence and limitations

The function returns source freshness, normalized property-only evidence, buyer match evidence, underwriting output, and explicit side-effect flags. Repeated evaluation is side-effect-free and does not append GPS ledger events. An owner-approved later lifecycle action must create its own auditable event and must not infer that this review result authorized an external action.

No MLS, county, auction, tax, title, or third-party buyer feed is connected by this module. Source records are supplied by a caller that has separately verified collection rights and terms. No live source connection or production transaction capability is claimed.

## Tests

Run:

```bash
python3 -m unittest tests.test_property_to_buyer_workflow
```

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/real-estate-buyer-storage.ts](server/real-estate-buyer-storage.ts)
- [buddy/hustles/property_to_buyer_workflow.py](buddy/hustles/property_to_buyer_workflow.py)
- [tools/build_buddy_pages_mastery_evidence.py](tools/build_buddy_pages_mastery_evidence.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_property_to_buyer_workflow.py](tests/test_property_to_buyer_workflow.py)
