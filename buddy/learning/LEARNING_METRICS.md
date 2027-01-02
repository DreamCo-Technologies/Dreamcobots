# Buddy Learning Metrics

Buddy should reduce dependence on external models by demonstrating verified native capability, not by deleting its model fleet.

## Primary signals

- `native_solve_rate`: verified tasks solved without external assistance.
- `external_assistance_rate`: verified tasks requiring external assistance.
- `verified`: total verified learning events.
- `promoted`: capabilities promoted after policy gates.

## Decision rule

A capability is eligible for promotion only after the repository's mastery policy is satisfied. External-model success is retained as useful teaching evidence but does not count as native mastery.

## Fleet preservation

The original DreamCo model catalog remains intact. OpenRouter and other providers remain available as supplemental teachers/fallbacks until native parity is demonstrated and regression-protected.

## Interpretation

Improvement means native solve rate rises while external assistance rate falls on comparable benchmark cohorts. A lower model count by itself is not evidence of learning.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_conversation_learning_policy.py](tools/buddy_conversation_learning_policy.py)
- [tools/buddy_failure_learning.py](tools/buddy_failure_learning.py)
- [tools/buddy_learning_economics.py](tools/buddy_learning_economics.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_conversation_learning_policy.py](tests/test_buddy_conversation_learning_policy.py)
- [tests/test_buddy_failure_learning.py](tests/test_buddy_failure_learning.py)
- [tests/test_buddy_learning_economics.py](tests/test_buddy_learning_economics.py)
