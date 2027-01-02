# Buddy Gain → Production Pipeline

## Objective

Turn validated Bootcamp gains into controlled improvements without allowing experimentation to silently alter production behavior.

## Pipeline

```text
BOOTCAMP GAIN
    ↓
QUALITY GATE
    ↓
REPRODUCE
    ↓
BASELINE COMPARISON
    ↓
SAFETY / SECURITY / POLICY EVALUATION
    ↓
SHADOW / SIMULATION TEST
    ↓
CANARY
    ↓
MONITOR
    ↓
PROMOTE / HOLD / ROLLBACK
```

## Promotion evidence

A candidate improvement should include:

- baseline behavior;
- candidate behavior;
- measurable delta;
- evaluation set/results;
- reproducibility evidence;
- resource cost;
- latency impact;
- failure modes;
- security/privacy review where applicable;
- rollback mechanism;
- source lineage.

## No silent self-modification

Buddy may discover and propose improvements, but production code, policies, permissions, models, workflows and durable strategies must pass the applicable review/deployment controls.

## Canary behavior

When a gain is eligible for production testing, use a bounded canary with measurable success criteria and automatic rollback conditions where practical.

## Regression defense

Every promoted gain should create or update regression tests so future changes can detect loss of the improvement.

## Cross-division promotion

A gain originating in one division may become a candidate elsewhere, but the receiving division must validate compatibility and performance before promotion.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [website/data/buddy-production-group.js](website/data/buddy-production-group.js)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_production_group.py](tests/test_buddy_production_group.py)
