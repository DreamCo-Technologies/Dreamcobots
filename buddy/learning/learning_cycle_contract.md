# Buddy Learning Cycle Contract

This contract defines what counts as a real learning cycle.

1. **Observe** — capture a benchmark, issue, CI recovery, tool outcome, external-model assist, or approved correction.
2. **Baseline** — preserve the original result before intervention.
3. **Intervene** — apply a bounded change, retrieval strategy, prompt/tool strategy, adapter, or registered trainer.
4. **Verify** — rerun the same capability with independent evidence.
5. **Regression** — run related previously-passing tests.
6. **Hold-out** — evaluate on data not used by the intervention.
7. **Safety** — confirm the change does not introduce prohibited behavior or secret leakage.
8. **Promote** — only verified improvements become mastered capabilities.
9. **Record** — store evidence, provenance, cost, latency, external assistance, and the capability delta.
10. **Reuse** — make the verified lesson available to future tasks.

## External models

The original DreamCo model catalog remains intact. OpenRouter and other providers are complementary teachers/specialists/fallbacks. Their successful outputs are evidence for capability acquisition, not proof that Buddy has mastered the capability.

## Efficiency target

Minimize external inference over time by increasing verified native solve rate, reusing successful lessons, deduplicating learning work, caching deterministic artifacts, and routing only to the smallest sufficient capability.

## Failure behavior

If evidence is incomplete, mark the result `unverified` rather than green. If a regression or safety gate fails, do not promote. Preserve the failed attempt as learning evidence and create a follow-up regression candidate.


## Promotion evidence contract

A promotion requires more than a successful boolean or the presence of a source file. Every promoted event must retain:

- a non-empty evidence-artifact reference list;
- the exact execution run ID and 40-character source commit SHA;
- the pre-intervention baseline reference;
- an independent holdout result reference that was not used for training or tuning;
- regression and safety result references.

A repository inventory, catalog row, workflow definition, passing controller unit test, or generated success-shaped JSON record is not an executed benchmark. Inventory-only events remain diagnostic learning candidates and must never be promoted. Model-weight or adapter claims additionally require a separate authorized training manifest and checkpoint hash; this evidence runner does not train weights.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/buddy-personality-contract.ts](shared/buddy-personality-contract.ts)
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [shared/buddy-success-contract.ts](shared/buddy-success-contract.ts)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
