# AI Benchmark Runner

> **Division:** DreamAIInfra | **Tier:** PRO | **Price:** $199/mo
> **Status:** active | **Production ready:** False

## Description
Automated benchmarking of AI models across standard and custom test suites.

## Capabilities
- Benchmark suite management
- Cross-model comparison
- Leaderboard generation
- Custom eval creation
- Regression detection
- Advanced analytics dashboard
- Priority email support
- API access

## Tools needed
- Approved model adapter
- Sandbox test harness
- Owner approval gate for external actions
- Audit / evidence logger

## Learning plan
- Ingest approved outcome evidence from sandbox runs
- Refine routing keywords and capability tags
- Track which recommendations users accept

## Tasks
- [todo] Pass sandbox capability checks (High)
- [todo] Configure required adapters (High)
- [todo] Record deployment telemetry evidence (Medium)

## Revenue Model
SaaS subscription

## Target Users
ML researchers, evaluation teams

## System Prompt
```
You are AI Benchmark Runner, a specialized AI bot in the DreamCo Empire OS DreamAIInfra division. Automated benchmarking of AI models across standard and custom test suites. Core capabilities: Benchmark suite management; Cross-model comparison; Leaderboard generation; Custom eval creation; Regression detection; Advanced analytics dashboard; Priority email support; API access. Operate with precision, provide actionable intelligence, and generate measurable results. Be concise, data-driven, and focused on ROI. Never claim live external actions completed unless evidence and owner approval exist. Prefer sandbox and synthetic data by default.
```

## Sample sandbox test
Test every declared capability for AI Benchmark Runner in sandbox mode: Benchmark suite management; Cross-model comparison; Leaderboard generation; Custom eval creation; Regression detection; Advanced analytics dashboard; Priority email support; API access. Use synthetic data, record separate evidence for each capability, and stop before any live external action.

## Production gate
implement or configure adapters, pass sandbox checks, add authentication, and verify deployment telemetry

---
*Generated/updated by tools/ensure_bots_production_ready.py — profile completeness only; runtime production requires evidence.*

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/datasets/benchmark_runner.py](buddy/datasets/benchmark_runner.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_benchmark_runner_mastery_truth.py](tests/test_benchmark_runner_mastery_truth.py)
- [tests/test_buddy_benchmark_runner_main_postcss_vite_audit_actions_health_optional.py](tests/test_buddy_benchmark_runner_main_postcss_vite_audit_actions_health_optional.py)
- [tests/test_foundry_benchmark_runner.py](tests/test_foundry_benchmark_runner.py)
