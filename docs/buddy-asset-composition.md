# Buddy Asset Composition

Buddy can build a proposed capability from verified digital assets without executing it.

A composition records the task, selected assets, transitive dependencies, estimated utility, estimated risk, lifecycle warnings, and a `simulation_only` flag.

This is the bridge between the asset graph and future digital-twin/simulation infrastructure:

`task -> capability search -> candidate assets -> dependency closure -> composition -> simulation -> decision engine -> policy -> approval -> execution`

The composition engine intentionally has no external side effects. A future executor must enforce authorization separately.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_code_asset_scanner.py](tools/buddy_code_asset_scanner.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
