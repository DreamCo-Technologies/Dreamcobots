# Teacher/student benchmarking

Use `tools/run_teacher_student_benchmarks.py` with a separately signed evaluation manifest. The manifest's `holdout_benchmarks` category must contain rows with `prompt`, `expected` (or `required_terms`), and optional `scoring` (`exact`, `contains`, or `all_terms`). The verifier reads only the deterministic holdout split. Never reuse benchmark rows as training examples.

Set `DREAMCO_BENCHMARK_API_KEY` in the worker environment, then pass student and teacher OpenAI-compatible endpoint URLs/model IDs. The output includes per-example score, output hashes, latency, aggregate score delta, and a conservative promotion recommendation. The API key is never written to the report.

This is a baseline comparison harness, not a claim of independent certification. For a genuinely independent result, freeze the benchmark before training, keep private holdouts inaccessible to the training team, publish evaluator code/version and model revisions, and have an independent reviewer reproduce the run. Add division-specific graders, safety/prompt-injection tests, uncertainty scoring, confidence intervals, throughput, and inference cost before any release decision.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
