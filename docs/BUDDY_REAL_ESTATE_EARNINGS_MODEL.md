# Buddy Real-Estate Earnings Model

## Purpose

Provide transparent arithmetic scenarios for the user's real-estate hustle. This
is not a revenue forecast and must never present projected fees as earned income.

## Scenario assumptions

The example planning band is $3,000–$10,000 in collected assignment/co-wholesale
fees per successfully closed transaction. It is a user-editable scenario range,
not a claim about Janesville fees or a guaranteed market outcome. Public industry
fee estimates are self-reported and inconsistent; actual fee data is not
centrally reported. Each deal's fee is constrained by verified buyer economics.

| Closed deals/month | $3,000 fee | $5,000 fee | $10,000 fee |
|---:|---:|---:|---:|
| 0 | $0 | $0 | $0 |
| 1 | $3,000 | $5,000 | $10,000 |
| 2 | $6,000 | $10,000 | $20,000 |
| 4 | $12,000 | $20,000 | $40,000 |

These are gross collected-fee scenarios before partner splits, operating costs,
legal/title/data/marketing expenses, taxes, refunds, and failed transactions.
The Python calculator reports pre-tax operating contribution after the entered
partner split and operating costs. It intentionally does not estimate taxes.

## Realized income policy

Only assignment or co-wholesale fees that have actually settled at closing count
as realized income. Signed contracts, projected assignment spreads, pending
closings, unsigned buyer interest and projected subscription revenue do not.

## Operating rule

Do not use national self-reported averages to set local fees or seller offers.
Calculate each deal from verified comparable sales, repair assumptions, buyer
buy-box and available margin. If the deal cannot support the fee while leaving
the buyer a viable return, reject or renegotiate it.

## Janesville pilot context

The Janesville pilot market remains proposed, not user-confirmed. A local market
snapshot is not a wholesale-fee forecast and does not establish deal volume.
The platform must compare live, authorized property and buyer evidence before
making local opportunity claims.

## Disclosures

This calculator is a business-planning aid, not tax, legal, investment or
financial advice. No-money-down is not guaranteed; deposits, inspections,
title, access, termination and other costs may still arise.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-model-policy.ts](server/buddy-model-policy.ts)
- [server/buddy-model-preferences.ts](server/buddy-model-preferences.ts)
- [server/buddy-model-route-gate.ts](server/buddy-model-route-gate.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-model-policy.test.ts](tests/buddy-model-policy.test.ts)
- [tests/buddy-model-preferences.test.ts](tests/buddy-model-preferences.test.ts)
- [tests/buddy-model-route-gate.test.ts](tests/buddy-model-route-gate.test.ts)
