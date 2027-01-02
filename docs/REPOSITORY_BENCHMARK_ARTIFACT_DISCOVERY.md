# Repository benchmark artifact discovery

Run:

```bash
python -m pytest -q tests/test_repository_benchmark_artifact_scanner.py
python tools/scan_repository_benchmark_artifacts.py --output benchmark-artifact-inventory.json
```

The scanner inventories repository paths containing the word `benchmark`, classifies likely workflows, tests, documentation, configuration, suites, builders, and runtime artifacts, and creates an individual guide/test/evidence work queue.

## Discovery boundary

This first pass is path-name based. It does not parse every source file for textual references, discover benchmark names hidden in unrelated files, or prove that an artifact is an active benchmark. The output is a candidate inventory requiring content review and reconciliation with canonical benchmark IDs.

Every item remains unmeasured. The scanner does not execute tests, benchmarks, models, or workflows and does not claim scores, certification, or mastery.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/certification/repository_discovery.py](buddy/certification/repository_discovery.py)
- [tools/scan_repository_benchmark_artifacts.py](tools/scan_repository_benchmark_artifacts.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
