# Model benchmark scorecard

The existing Benchmark Tracker workflow validates and exports the deterministic model metric scorecard. Its committed public JSON intentionally starts with no independently verified rows. It does not run a model or promote a model to mastered.

Each submitted result identifies a model, benchmark, versioned baseline, task set, protocol and runtime environment via identifiers and SHA-256 fingerprints, positive sample count, and distinct evidence fingerprints. Exact matching benchmark context and sample counts are required. Quality, reliability, and safety are fractions from zero to one for candidates and positive fractions for reference rows (higher is better); speed is elapsed milliseconds and efficiency is tokens per task (lower is better). Baseline-relative ratios are capped at 100%; thresholds use unrounded scores. The weighted composite retains the original 40/20/15/15/10 weighting. No evidence artifact is fetched or executed by the generator.

A result meeting the numerical thresholds means only that **submitted metrics** meet them. A fingerprint is not proof of genuine execution, independent outcome verification or rights. Every row therefore remains pending independent verification with mastery false. Use the existing Buddy benchmark evidence evaluator and separately governed execution for evidence validation; no world-best claim, AGI claim, training or provider access is inferred. Keep confidential inputs and nonpublic evidence outside this public repository. The generated projection excludes raw evidence links and arbitrary submitted fields.

Run `python tools/build_model_benchmark_scorecard.py` to generate the projection and `python tools/build_model_benchmark_scorecard.py --check` to validate it without writes. Invalid or incomparable inputs fail closed. See the Benchmark Tracker page for the public projection.

## Measurement protocol

Following Google's [Benchmark User Guide](https://google.github.io/benchmark/user_guide.html), declare warmup runs separately from measured repetitions. This project requires 3–100 actual timing samples per submission and uses their median; both sides use identical warmup and repetition counts. Three repetitions are a minimum admission check, not statistically significant evidence or proof of speed superiority. For a release comparison, increase repetitions and evaluate variance with [Google's comparison tools](https://google.github.io/benchmark/tools.html). Following [Google's ML dataset split guidance](https://developers.google.com/machine-learning/crash-course/overfitting/dividing-datasets), submit distinct train, validation, and test fingerprints; the evaluated task-set fingerprint must match the test split. Distinct hashes alone cannot prove no duplicated examples; the independent evaluator must check leakage. A named distinct reference model and an evaluation-rights review fingerprint are mandatory, consistent with [gBench's third-party dataset guidance](https://github.com/google-deepmind/gbench/blob/main/docs/THIRD_PARTY_DATASETS.md). No dataset is downloaded, no rights are inferred, and no comparison is independently verified by this scorecard. A measured zero quality/reliability/safety score is a failure, not unavailable evidence. A zero reference denominator is invalid for a relative score.

Both candidate and reference submissions now require distinct immutable model revision SHA-256 fingerprints (checkpoint or exact model artifact manifest, not a floating label). Evidence fingerprints may be reused only for the same exact submitted model, revision, context, metrics, timing, split and rights review; conflicting reuse is rejected. The projection reports repetition count, min/max, median and sample standard deviation for both sides, following the statistics guidance in the [Google Benchmark user guide](https://google.github.io/benchmark/user_guide.html#reporting-statistics). These are submitted descriptive statistics, not confidence intervals or independent proof.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_model_benchmark_scorecard.py](tools/build_model_benchmark_scorecard.py)
- [server/model-benchmark-policy.ts](server/model-benchmark-policy.ts)
- [shared/model-benchmark-targets.ts](shared/model-benchmark-targets.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/model-benchmark-policy.test.ts](tests/model-benchmark-policy.test.ts)
