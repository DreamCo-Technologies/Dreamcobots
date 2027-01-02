# Reasoning techniques & learning strategies

Discover, test, select, and package (sell) the full DreamCo catalog.

## Commands

```bash
# Run structure tests (default)
python3 buddy/learning/reasoning_and_learning_registry.py

# Discover all IDs
python3 buddy/learning/reasoning_and_learning_registry.py discover

# Search
python3 buddy/learning/reasoning_and_learning_registry.py search evidence failure

# Select for a task
python3 buddy/learning/reasoning_and_learning_registry.py select "debug failing CI"

# Marketplace packs
python3 buddy/learning/reasoning_and_learning_registry.py sell

# LP-STRATEGIES versioned export (catalog_sku only; all gates stay false)
python3 buddy/learning/reasoning_and_learning_registry.py lp-export

# Unit tests
python3 -m unittest buddy.learning.reasoning_and_learning_registry_test
# or from this directory:
cd buddy/learning && python3 reasoning_and_learning_registry_test.py
```

## Catalogs

| File | Contents |
|------|----------|
| `reasoning_techniques_catalog.json` | 20 techniques (CoT, ToT, ReAct, evidence-first, …) |
| `learning_strategies_catalog.json` | 20 strategies (spaced repetition, error analysis, continuous cycle, …) |

## Sell (honest)

`lp-export` emits `LP-STRATEGIES-v{catalog.version}` with an ungraduated evidence stub. Bootcamp graduation, marketplace listing, and Path D allowlist are three separate gates; this command flips none of them.

Marketplace packs are **catalog SKUs**, not automatic mastery:

- free / pro / enterprise / elite tier packs
- complete library pack

Each pack lists technique IDs, strategy IDs, price hints, and inclusions. Production promotion still needs sandbox evidence + owner approval (see `continuous_learning_policy.md`).

## Integration

- Buddy task routing can call `select_for_task(user_text)` for recommended techniques
- Bootcamp lessons can reference strategy IDs
- Bot `learningPlan` entries can cite strategy IDs
- Failure learning should prefer `error_analysis` + `failure_memory`

## Truth boundary

Catalogued ≠ production-proven. Tests verify structure, uniqueness, selector, and search — not that every bot runtime executes every technique live.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/reasoning_and_learning_registry.py](buddy/learning/reasoning_and_learning_registry.py)
- [buddy/learning/reasoning_and_learning_registry_test.py](buddy/learning/reasoning_and_learning_registry_test.py)
- [tools/generate_buddy_learning_strategies.py](tools/generate_buddy_learning_strategies.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
