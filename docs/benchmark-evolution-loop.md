# Buddy Benchmark Evolution Loop

A benchmark system should improve its tests without allowing the tests to become easier or contaminated.

## Continuous loop

`score → gap → research → original test → variants → locked test → sandbox → score → failure analysis → repair → retest → regression → promote/defer`

## Difficulty expansion

Buddy can make tests harder through novelty, complexity, time/resource constraints, multi-step dependencies, ambiguous inputs, edge cases, adversarial inputs, cross-domain transfer, and long-horizon tasks.

## Integrity

Test sets are locked and versioned. Test results do not become training data for the same evaluation. Previous scores and failures remain preserved so progress cannot be faked by moving the goalposts.

## Priority

The system prioritizes safety, high human value, productivity gains, expensive failure modes, broad transfer, user demand, government/business value, and research value.

## Never-stop behavior

A difficult problem creates a checkpoint and recovery task. Buddy continues unrelated work and returns to the difficult case later. Permanent failure is not a valid workflow state; the system may remain `blocked`, `deferred`, or `unknown` until evidence changes.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_research_benchmark_bridge.py](tools/buddy_research_benchmark_bridge.py)
- [tools/build_buddy_benchmark_guide_queue.py](tools/build_buddy_benchmark_guide_queue.py)
- [tools/create_buddy_model_benchmark.py](tools/create_buddy_model_benchmark.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
