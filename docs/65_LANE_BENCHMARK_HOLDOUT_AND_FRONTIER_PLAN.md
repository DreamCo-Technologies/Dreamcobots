# 65-MasterBot Benchmark, Holdout and Frontier Readiness

Run:

~~~bash
python tools/build_65_lane_benchmark_plan.py
~~~

The planner reads the canonical 65-MasterBot registry, the existing benchmark adapter map, the verified model inventory, the pinned frontier evidence suite and the current frontier run bundle. It emits one explicit readiness record per MasterBot.

Each lane requires domain/general/safety/privacy/robustness/regression/performance exams, a separate evaluation-only holdout, transfer evaluation and a comparable frontier reference. Holdouts require separate rights, data lineage, distinct training/evaluation hashes, at least three independent runs and independent evaluator attestation.

The comparison policy requires identical task fixtures, prompts, tool permissions, decoding settings and hardware class, with immutable model revisions and license evidence. Quality, safety, latency, memory, cost and reliability are reported separately. A provider-assisted Buddy run is not independent Buddy mastery.

The current repository's verified model inventory is an empty template and the frontier comparison bundle has no runs. The adapter map is marked planned-until-verified. Consequently, the planner must keep lanes blocked rather than manufacturing scores or treating mapped benchmark IDs as executed exams.

This command creates a readiness plan only. It does not call providers, incur costs, execute model exams, use private holdouts, train weights, or grant mastery. Live comparisons remain routed through the existing approval-gated benchmark runner and evidence verifier.


## Evidence validation rules

A frontier comparison is eligible for readiness only when the run's subject ID and immutable model revision match a model in the verified inventory; that inventory entry must be available, license-approved, evaluation-authorized, tied to a review record, and approved for this exact suite. Every run must match the pinned suite ID and SHA-256, carry a valid fixture hash and grader version, record identical conditions, safety and regression passes, a finite 0–1 score at or above the pinned suite threshold, positive latency and memory values, a nonnegative cost, timestamp, run ID, and explicit external-assistance disclosure. The suite's minimum repetition count is enforced using distinct run IDs; one smoke test cannot satisfy the comparison gate.

A division adapter is not counted as verified merely because the global map says verified. Its lane entry must include the adapter identity, source, task generator, sandbox runner, scorer, evidence writer, review record, tested commit, contract-test run, and verification timestamp.

Holdout evidence additionally requires at least three distinct run IDs, distinct SHA-256 training and holdout datasets, approved dataset rights with a review record, evaluation authorization, a pinned model revision, a tested commit, an independent evaluator identity, and a SHA-256 attestation. Even when these records are present, this planner reports evidence completeness only; cryptographic receipt verification and owner review are separate. Its verified lane count fields remain zero because the planner does not execute or independently attest exams.

The frontier bundle's suite hash must match the exact bytes of the pinned suite file. The optional evidence index may be absent; absence means no holdout evidence, not a passing empty record. The generated plan is an artifact and is never treated as a benchmark result.


## Global model-policy prerequisites

The planner requires the owner-approved APR-022 architecture: every one of the 120 models (65 MasterBots and 55 domain models) is a 54,342,144-parameter full-weight model with its own 32,000-token tokenizer and its own resources. Until the canonical policy and generated resource map agree, all lanes are blocked. This remains a planning check and does not authorize training.

## Comparable repetitions and separate holdout evidence

Three distinct run IDs alone are not comparable repeats: reference repetitions must share one exact model revision, fixture, grader, conditions digest, evaluation dataset digest, sample count and assistance flag. Each record also requires independent dataset-rights approval and evaluation authorization. Record identity alone cannot substitute for sample count or licensing.

The independent holdout record must document distinct training, validation and final test dataset hashes, a split-manifest hash, nonzero sample counts for each split, zero cross-split duplicates, and an explicit assertion that the test split was not used for tuning. These are completeness checks on submitted metadata, not cryptographic or content verification. Missing information blocks readiness; verified benchmark counts remain zero.

Methodology references: [Google ML Crash Course: dataset splits](https://developers.google.com/machine-learning/crash-course/overfitting/dividing-datasets); [Google Benchmark: repetitions and comparison](https://google.github.io/benchmark/user_guide.html); [Google DeepMind gBench: third-party dataset rights](https://github.com/google-deepmind/gbench/blob/main/docs/THIRD_PARTY_DATASETS.md). No external dataset is downloaded or redistributed by the planner.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_65_lane_benchmark_plan.py](tools/build_65_lane_benchmark_plan.py)
- [tools/buddy_masterbot_training_lane.py](tools/buddy_masterbot_training_lane.py)
- [tools/scan_frontier_readiness.py](tools/scan_frontier_readiness.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_masterbot_training_lane.py](tests/test_buddy_masterbot_training_lane.py)
