# Buddy Fleet Quality Program

This report separates repository contract evidence from live end-to-end and competitor evidence. It does not claim permanent rankings, perfection, or production readiness without deployed proof.

## Coverage

- Bot build plans: 1051
- Unique bot learning paths: 1051
- Unique competitor benchmark suites: 1051
- Capability benchmark plans: 8408
- Repository capability contracts passed: 8408
- Live competitor benchmarks completed: 0
- Live end-to-end profiles passed: 0
- Production-ready profiles evidenced: 0

## Release Pipeline

| Phase | Evidence gate |
| --- | --- |
| catalog_and_route | Profile schema, stable ID, Buddy route, and governed runtime evidence exist. |
| repository_contract | Every declared capability passes its repository-controlled fixture. |
| dependency_closure | Manifests, lockfiles, imports, licenses, runtime versions, and vulnerabilities are checked. |
| adapter_contract | Every required API has a mock, failure, timeout, retry, idempotency, rate-limit, and secret-handling test. |
| open_source_parity | Relevant lawful open-source and vibe-coding alternatives have been discovered, license/security checked, and parity status recorded. |
| live_end_to_end | Authenticated staging proves the full user flow without production writes. |
| competitor_baseline | Up to 30 current relevant competitors/substitutes per capability are discovered where the market supports it; selected candidates run the same approved fixtures with cost/version evidence. |
| measured_gap_parallel_sprint | Measured gaps fan out to non-overlapping builder lanes and every completed repair has retest evidence. |
| release_candidate | Build, tests, accessibility, security, performance, guardrails, and regression checks pass on a review branch. |
| owner_review | A human owner reviews scope, evidence, cost, permissions, rights, and rollback before merge. |
| production_observation | Deployment health, errors, latency, costs, user value, and rollback are verified after release. |

## Continuous Improvement Boundary

Buddy may prepare evidence, issues, review branches, and draft pull requests. It may not self-merge, silently change models, spend money, or perform production actions without the configured approval gate.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/generate_buddy_fleet_quality_program.ts](tools/generate_buddy_fleet_quality_program.ts)
- [website/data/buddy-fleet-quality-program.js](website/data/buddy-fleet-quality-program.js)
- [tools/build_buddy_fleet_execution_map.py](tools/build_buddy_fleet_execution_map.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
