# Buddy user-controlled model routing

**Status:** User-facing routing preferences and catalog shortlist filters are implemented in the Model Benchmark Lab. Account-level persistence and runtime dispatch integration are not claimed by this change.

## User choices

- **Automatic quality + efficiency:** rank provider-diverse candidates by task metadata and user-set quality/cost/latency/privacy priorities. Metadata fit is not measured quality.
- **Open-weight / self-host first:** shortlist candidates from relevant provider families. This is a discovery hint only, not a license assertion. The exact model's weights availability, license, commercial permissions, redistribution rights, hosting rights, and data policy must be verified.
- **Frontier models:** prefer paid/freemium candidates. Paid use remains separately gated by explicit per-request approval and configured adapters.
- **Buddy custom intelligence:** prioritize DreamCo/Buddy native candidates; no claim that the local planner is a trained frontier model.
- **My custom model or providers:** narrow to an exact catalogued model name/ID and/or preferred provider names. An unlisted custom model requires registration, adapter verification, and allowlist evidence before use. Arbitrary user-entered endpoints are not contacted.
- **Model council:** compare provider-diverse candidates across available catalog sources.

## Governance

- Existing model catalog allowlist and provider setup controls remain in force.
- No provider call, model training, paid request, or automatic upgrade is triggered by building a shortlist.
- A provider family does not prove that every model it offers is open-weight or open-source.
- Exact model identity, license, endpoint, context, privacy policy, cost, quality, and reliability must be checked before execution.
- If no catalogued candidate matches the user's exact choice, return no match rather than silently substituting another model.
- User priorities may reorder eligible options; they cannot override privacy, safety, rights, capability, quality, or paid-approval gates.

## Remaining production work

1. Persist routing preferences per authenticated user/tenant in the governed settings store (not browser local storage).
2. Pass the saved preference contract into every shared provider dispatch path, including all 120 independent model targets and specialist agents.
3. Add verified model-source/license metadata and exact-model IDs to the registry.
4. Connect the open-weight and custom model adapters with sandbox tests and secret-reference-only configuration.
5. Add task-quality holdouts, per-model token/cost receipts, fallback behavior, and preference-isolation tests.

Until those integrations are complete, the Model Lab feature is a shortlist and choice interface, not proof that every selected model can execute in production.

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
