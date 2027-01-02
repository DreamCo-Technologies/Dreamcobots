# Benchmark runner truth boundary

The lightweight benchmark runner is a deterministic execution/reporting scaffold. Its configured baseline score and optional `--score` override are not outputs from a model, task evaluator, independent reviewer, or held-out test.

The runner therefore labels results as simulated threshold outcomes and always records:
- `simulation_only: true`;
- `mastery_awarded: false`;
- `mastery_eligible: false`;
- `mastery_state: discovered`; and
- a result type distinguishing a configured placeholder from an explicit score override.

The numeric `passed` field and aggregate `pass_rate` remain for compatibility, but the report states that they are simulated threshold rates, not measured model pass rates. Real benchmark adapters must supply reproducible task inputs, evaluator versions, execution traces, result artifacts, independent holdout evidence, and regression results before a mastery workflow can promote a capability.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/datasets/benchmark_runner.py](buddy/datasets/benchmark_runner.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_benchmark_runner_mastery_truth.py](tests/test_benchmark_runner_mastery_truth.py)
- [tests/test_buddy_benchmark_runner_main_postcss_vite_audit_actions_health_optional.py](tests/test_buddy_benchmark_runner_main_postcss_vite_audit_actions_health_optional.py)
- [tests/test_foundry_benchmark_runner.py](tests/test_foundry_benchmark_runner.py)
