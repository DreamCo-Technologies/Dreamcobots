# Universal Model Benchmark Schema

This schema is intended to cover every current and future model in the DreamCo research registry.

## Identity

- lab/company
- model
- version/revision
- modality
- license
- source/evidence URL
- evaluation date

## Capability profile

- reasoning
- mathematics
- coding
- planning
- tool use
- agents
- retrieval
- memory
- vision/audio/multimodal capability where applicable
- multilingual capability
- safety/reliability

## Resource profile

- parameter count when known
- active parameters when applicable
- precision/quantization
- model storage
- VRAM
- RAM
- KV-cache/context footprint
- tokens/sec
- time-to-first-token
- compute/GPU-hours when known
- energy/cost when measurable

## Experiment profile

- benchmark suite/version
- task fixture
- baseline
- technique under test
- reasoning budget
- tool configuration
- random seed where applicable
- environment
- result
- uncertainty
- regression result
- reproducibility state

## Decision

`keep | modify | combine | distill | reject | blocked | stale | needs_review`

## No fabricated data

Unknown values remain unknown. Reported claims and independently reproduced results are stored separately.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/model-benchmark-policy.ts](server/model-benchmark-policy.ts)
- [shared/model-benchmark-targets.ts](shared/model-benchmark-targets.ts)
- [tools/build_model_benchmark_scorecard.py](tools/build_model_benchmark_scorecard.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/model-benchmark-policy.test.ts](tests/model-benchmark-policy.test.ts)
