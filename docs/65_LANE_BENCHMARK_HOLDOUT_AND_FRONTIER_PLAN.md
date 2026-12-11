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

Before any lane can enter owner review, the planner checks both the canonical division model-training policy and the generated division resource map. The policy must target exactly 45,038,208 parameters, require all-model-parameters full-weight training, and explicitly state that adapter-only models do not qualify. The resource map must describe 65 independent full-weight models and reject shared trainable weights/adapter-only substitutes. If either source still describes the older shared-base/adapter strategy, all 65 lanes remain blocked. This prevents a benchmark plan from silently legitimizing a training strategy that conflicts with the approved product requirement.


The global policy gate also requires a division-owned native byte-fallback tokenizer (vocabulary 512) fitted only on that lane's training split. A shared tokenizer runtime or shared fitted vocabulary is not accepted as the initial 65-model release contract.

## Independent 45M model policy gate

The readiness planner checks the canonical model-training policy and generated division resource map before evaluating any lane. The policy must require exactly 45,038,208 parameters and all-model-parameters full-weight training; adapter-only models cannot qualify. The resource map must describe 65 independent full-weight models and reject shared trainable weights or adapter-only substitutes. If either source conflicts with that requirement, all 65 lanes remain blocked. This gate prevents benchmark readiness from silently legitimizing a different model architecture.
