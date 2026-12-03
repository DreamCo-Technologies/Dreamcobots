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


## Independent 45M model policy gate

The readiness planner checks the canonical model-training policy and generated division resource map before evaluating any lane. The policy must require exactly 45,000,000 parameters and all-model-parameters full-weight training; adapter-only models cannot qualify. The resource map must describe 65 independent full-weight models and reject shared trainable weights or adapter-only substitutes. If either source conflicts with that requirement, all 65 lanes remain blocked. This gate prevents benchmark readiness from silently legitimizing a different model architecture.
