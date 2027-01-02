# Motivated-Seller and Property-Status Signal Policy

## Purpose

Add lawful, privacy-preserving property opportunity evidence to Buddy Watchtower.
This is a property-status and transaction-listing feature, not a system for
profiling vulnerable people or asserting that a particular owner is motivated.

## Supported property-level evidence

- Verified foreclosure filing and foreclosure auction notice.
- REO listing.
- Explicit estate-property listing or court-ordered property-sale listing, only
  when the property is marketed for sale and the seller/representative authority
  is verified.
- Stale listing, price reduction, as-is/cash-only listing, verified vacancy and
  verified code-violation status.

A foreclosure filing, estate listing, or court notice is not proof that an owner
wants to sell, that the property is available, that the record is current, or that
a transaction can legally be assigned.

## Excluded personal-life-event targeting

Death, deceased-owner status, probate status, wills, inheritance, divorce,
separation, bankruptcy, illness, disability, age and financial hardship are not
eligible seller-motivation scores. Buddy must not build or rank lists of people
based on these circumstances. If an estate representative explicitly lists a
property for sale, Buddy may process the property listing as a transaction record
after authority, source terms and jurisdiction review are verified. Divorce-
related property is treated the same way: only an explicitly marketed property
sale or court-ordered property disposition is eligible, never the person's
relationship status.

## Evidence gates

Every signal must have a stable property identifier, jurisdiction, source name,
source record identifier, HTTPS source URL and timezone-aware observation time.
The adapter must record source provenance and terms/licensing review. Before
points are awarded, the property must be explicitly marketed for sale, the
seller/representative authority must be verified, and the jurisdiction workflow
must be approved. Missing evidence means zero points and a visible hold reason.

The normalizer uses an allowlist and does not retain owner names, personal phone
numbers, personal email addresses, family relationships or sensitive narrative
text. It does not contact anyone.

## Human controls

- Human review before outreach, offers, contract execution, marketing or closing.
- Respect consent, do-not-contact requirements, opt-outs, platform terms and
  source licenses.
- No automated calls, texts, emails, offers, signatures, bids or payments.
- Never advertise a property as owned/controlled by Buddy when the user only has
  contractual rights; legal review must determine permitted assignment marketing.
- No promise of zero cash, guaranteed profit, or a successful closing.

## Implementation boundary

`real_estate_signals.py` is an offline normalizer and evidence scorer. It does
not fetch public records, MLS data or court records. Each real provider adapter
must be separately implemented for an authorized API/feed, have documented
terms and credentials managed outside the repository, and pass contract tests.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/hustles/daily_real_estate_digest.py](buddy/hustles/daily_real_estate_digest.py)
- [buddy/hustles/real_estate_flipper.py](buddy/hustles/real_estate_flipper.py)
- [server/real-estate-buyer-storage.ts](server/real-estate-buyer-storage.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_daily_real_estate_digest.py](tests/test_daily_real_estate_digest.py)
- [tests/test_real_estate_flipper.py](tests/test_real_estate_flipper.py)
