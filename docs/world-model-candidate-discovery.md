# Continuous World-Model Candidate Discovery

Buddy should not rely on a fixed list of world-model projects. It should continuously discover new candidates, review provenance and licensing, rank their usefulness, and convert promising techniques into original benchmarks.

## Candidate lifecycle

`search → metadata → provenance/license review → relevance ranking → technique extraction → original benchmark → sandbox → evidence → regression → candidate promotion`

## Ranking

A candidate is valuable when it contributes measurable progress toward Buddy's capability gaps. Popularity alone is not a ranking criterion.

Signals include benchmark relevance, evidence quality, openness, reproducibility, capability diversity, maintenance, hardware feasibility, license compatibility, and novelty.

## Independence

The candidate registry is a teacher registry, not a dependency registry. Buddy should use projects to learn concepts and evaluation methods, then build original implementations wherever practical.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_continuous_value_discovery_backlog.py](tools/build_continuous_value_discovery_backlog.py)
- [buddy_os/intelligence/branching_world_model.py](buddy_os/intelligence/branching_world_model.py)
- [buddy_os/intelligence/world_model.py](buddy_os/intelligence/world_model.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_branching_world_model.py](tests/test_branching_world_model.py)
- [tests/test_world_model.py](tests/test_world_model.py)
- [tests/test_world_model_confidence.py](tests/test_world_model_confidence.py)
