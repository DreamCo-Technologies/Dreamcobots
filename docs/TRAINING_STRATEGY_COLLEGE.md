# DreamCo Training Strategy College

**Status:** architecture contract; implementation and benchmark status must be recorded separately.  
**Owner:** DreamCo Technologies  
**Canonical integration repository:** `DreamCo-Technologies/Dreamcobots`  
**Implementation environments:** Python, C, Rust, and Swift specialist repositories  
**Canonical model targets:** 65 independent MasterBots plus 55 separate domain models (120 total)

## 1. Purpose and non-negotiable rules

The Training Strategy College is a governed portfolio of interchangeable learning strategies, not a Python-only package and not a collection of algorithm names presented as completed implementations.

Every strategy must declare its task type, data contract, supported runtimes, hardware requirements, training/evaluation behavior, checkpoint format, and evidence requirements. A registry entry is not an implementation. A compiled binary is not a correct implementation. A passing unit test is not a completed benchmark. A benchmark winner is not automatically approved training data.

The Markov-chain learner remains College 0's inexpensive statistical reference. It is a baseline, not a universal quality gate: not every task has a meaningful perplexity score, and lower-is-better metrics must not be compared using a higher-is-better delta formula.

## 2. Seven colleges

| College | Academy | Scope | Representative strategies | Graduation evidence |
|---|---|---|---|---|
| 0 | Classical & Statistical Baselines | Count models, probabilistic graphical models, linear/kernel methods, trees, retrieval, clustering, compression and symbolic baselines | Markov/n-gram, HMM/CRF, Kneser-Ney, BM25, TF-IDF, SVM, GBDT, k-NN, HDBSCAN, PCA | Correctness, task-appropriate quality, calibration, latency, memory and deterministic baseline receipt |
| 1 | Foundation & Pretraining | Representation learning and general-purpose pretraining | Causal LM, MLM, span corruption, Prefix-LM, contrastive learning, multi-token prediction | Held-out loss/BPB, recall, data lineage, convergence and compute profile |
| 2 | Supervised & Parameter-Efficient Adaptation | Task-specific supervised learning | Full SFT, LoRA, QLoRA, DoRA, AdaLoRA, Prefix/Prompt Tuning, IA3, mixture-of-adapters | Verified target labels, holdout quality, trainable-parameter accounting, adapter integrity and reproducibility |
| 3 | Alignment & Preference Optimization | Preference learning and behavior alignment | PPO/RLHF, DPO, GRPO, ORPO, KTO, SimPO, RLAIF/Constitutional AI | Preference-set isolation, safety and refusal measurements, win-rate with uncertainty and regression checks |
| 4 | Distillation & Compression | Teacher/student transfer and deployment efficiency | Synthetic-data, logit/KL, feature/hidden-state and self-distillation; QAT and structured pruning | Teacher/student lineage, retention, held-out quality, throughput, memory and artifact reproducibility |
| 5 | Autonomous & Reinforcement-Learning Agents | Sequential decisions, tools and sandboxed interaction | Bandits, Q-learning, DQN, SARSA, actor-critic, SAC, MCTS, sandbox self-play, execution-guided rewards | Isolated environment receipts, task completion, reward integrity, safety constraints and generalization |
| 6 | Continual & Evolutionary Learning | Lifelong updates and model combination | EWC, replay/rehearsal, SLERP/TIES/DARE, evolutionary merging, federated averaging, genetic algorithms and CMA-ES | Forgetting/transfer metrics, privacy controls, merge compatibility, rollback and reproducible lineage |

The numbering is College 0 through College 6: seven academies total.

## 3. Strategy contract: common lifecycle, typed capabilities

Do not force every algorithm into a classifier-shaped `fit(X, y)` / `predict_proba(X)` API. That shape is suitable for some supervised estimators, but is wrong for language-model training, retrieval indexes, clustering, state estimators, bandits, and episodic RL.

All strategies implement the same lifecycle contract conceptually:

1. `validate_config()` — reject unsupported or unsafe configurations.
2. `prepare_data(train_manifest)` — consume only an authorized training split.
3. `train_step(batch)` — perform one bounded update or an explicitly non-gradient fit step.
4. `evaluate(eval_manifest)` — evaluate against a separately bound evaluation split.
5. `export_checkpoint(destination)` — write an immutable, hash-addressed artifact.
6. `load_checkpoint(artifact)` — restore and verify the exact artifact.
7. `report_capabilities()` — declare task types, runtime, hardware, precision and unsupported combinations.

The cross-language contract is language-neutral and versioned. Each runtime provides idiomatic implementations:

- Python: research/reference implementation, experiment orchestration and supported PyTorch/MLX bridges.
- C: native kernels, parsers, embedded execution, memory-sensitive inference and supported numeric primitives.
- Rust: safe high-throughput services, concurrency, native kernels and inference/runtime components.
- Swift: Apple-native runtime, Accelerate/Metal/Core ML/MLX integrations where available, device preflight and client execution.

A runtime may delegate a capability to a documented native library, but must disclose that dependency and include it in the reproducibility manifest. Do not label a Swift/C/Rust wrapper around a Python subprocess as an independent native implementation.

### 3.1 Typed capability interfaces

Use capability-specific interfaces that extend the lifecycle:

- `PredictiveEstimator`: `fit`, `predict`, optional `predict_proba`.
- `SequenceModel`: `score_sequence`, `generate`, optional `token_loss`.
- `Retriever`: `index`, `query`, `delete`, `rebuild`.
- `Clusterer`: `fit`, `assign`, `cluster_quality`.
- `StateEstimator`: `update`, `estimate`, `uncertainty`.
- `BanditPolicy`: `select_action`, `observe_reward`, `policy_snapshot`.
- `RLAgent`: `act`, `observe_transition`, `learn`, `evaluate_episode`.
- `GenerativeTrainer`: `train_step`, `generate`, `token_loss`.

A strategy must declare exactly which capabilities it implements. Unsupported methods must not be represented by empty stubs or fake outputs.

## 4. College 0: the 100 classical/statistical strategy catalog

The initial 100-method portfolio is a catalog to implement and benchmark in stages. These entries are not claims that all methods already exist. The catalog is organized by mathematical task, not by a requirement that every method live in one monolithic module.

### 4.1 Sequence and graphical models (1–15)

1. First-order Markov chain.
2. Higher-order n-gram Markov chain.
3. Variable-order Markov model / context tree.
4. Hidden Markov model.
5. Maximum Entropy Markov Model.
6. Conditional Random Field.
7. Semi-Markov Conditional Random Field.
8. Markov Decision Process — College 5 capability.
9. Partially Observable Markov Decision Process — College 5 capability.
10. Markov Random Field.
11. Bayesian Belief Network.
12. Dynamic Bayesian Network.
13. Kalman filter.
14. Extended and Unscented Kalman filters.
15. Particle filter / sequential Monte Carlo.

### 4.2 Language smoothing, compression and suffix structures (16–25)

16. Kneser-Ney smoothing.
17. Modified Kneser-Ney smoothing.
18. Witten-Bell smoothing.
19. Jelinek-Mercer interpolation.
20. Stupid Backoff.
21. Prediction by Partial Matching.
22. Context Tree Weighting.
23. Burrows-Wheeler / suffix-automaton predictor.
24. LZ78 / LZW dictionary learner.
25. BPE / unigram language-model tokenizer.

### 4.3 Linear, generalized linear and kernel methods (26–40)

26. Ordinary Least Squares / Ridge.
27. Lasso / ElasticNet.
28. Logistic regression / maximum entropy classifier.
29. Multinomial Naive Bayes.
30. Gaussian / Bernoulli Naive Bayes.
31. Complement Naive Bayes.
32. Linear SVM.
33. Kernel SVM (RBF / polynomial).
34. Support Vector Regression.
35. Perceptron / averaged perceptron.
36. Passive-Aggressive classifier.
37. SGD linear learner.
38. Linear Discriminant Analysis.
39. Quadratic Discriminant Analysis.
40. Gaussian Process Regression.

### 4.4 Trees, ensembles and rule learners (41–55)

41. CART.
42. C4.5 / ID3.
43. Random Forest.
44. ExtraTrees.
45. Gradient-Boosted Decision Trees.
46. XGBoost.
47. LightGBM.
48. CatBoost.
49. AdaBoost.
50. Isolation Forest.
51. RIPPER.
52. CN2 rule induction.
53. M5 model trees.
54. Hoeffding tree.
55. Mondrian forest.

### 4.5 Instance-based and retrieval learners (56–65)

56. k-Nearest Neighbors.
57. Distance-weighted k-NN.
58. Locality-Sensitive Hashing.
59. HNSW.
60. KD-tree / Ball-tree.
61. BM25.
62. TF-IDF with cosine similarity.
63. Case-Based Reasoning.
64. Learning Vector Quantization.
65. LOESS / LOWESS.

### 4.6 Clustering, topic models and matrix factorization (66–78)

66. k-Means / k-Means++.
67. Mini-Batch k-Means.
68. DBSCAN.
69. HDBSCAN.
70. Gaussian Mixture Models with EM.
71. Agglomerative clustering.
72. Spectral clustering.
73. Latent Dirichlet Allocation topic model.
74. Non-Negative Matrix Factorization.
75. Truncated SVD / Latent Semantic Analysis.
76. Principal Component Analysis.
77. Independent Component Analysis.
78. Apriori / FP-Growth.

### 4.7 Bandits, tabular RL and search (79–90)

79. Epsilon-greedy multi-armed bandit.
80. UCB1.
81. Thompson sampling.
82. LinUCB contextual bandit.
83. Tabular Q-learning.
84. SARSA.
85. Dyna-Q.
86. Monte Carlo control.
87. TD(lambda) with eligibility traces.
88. Value iteration / policy iteration.
89. Monte Carlo Tree Search / UCT.
90. A* / beam search with a learned heuristic.

### 4.8 Symbolic, reservoir and evolutionary methods (91–100)

91. Echo State Network.
92. Liquid State Machine.
93. Hyperdimensional computing / vector symbolic architectures.
94. Bloom Filter / Count-Min Sketch.
95. Genetic Algorithms.
96. Genetic Programming / symbolic regression.
97. CMA-ES.
98. Inductive Logic Programming.
99. Bayesian program synthesis / PCFG.
100. Active Inference.

Methods 8–9 and 79–90 are agent/RL methods and belong to College 5; methods 91, 95–100 belong to College 6 where they are evolutionary/continual methods. The remaining classical estimators, sequence models, retrieval, compression, clustering and graphical methods belong to College 0. This prevents the misleading classification of all 100 methods as Markov-chain algorithms.

## 5. Additional neural and agent strategy families

College 1 must cover causal LM, MLM, span corruption, Prefix-LM, contrastive InfoNCE/CLIP and multi-token prediction.

College 2 must cover full SFT, LoRA, QLoRA, DoRA, AdaLoRA, Prefix/Prompt Tuning, IA3 and mixture-of-adapters. DoRA must implement magnitude-direction decomposition and prove actual magnitude, direction and low-rank optimizer updates. AFT assistant-label masking must be applied in the actual dataset loader, collator and loss calculation; context and padding are not targets, and tool output is not automatically an assistant target.

College 3 must cover PPO/RLHF, DPO, GRPO, ORPO, KTO, SimPO and RLAIF/Constitutional AI with preference provenance and safety evaluations.

College 4 must cover black-box synthetic data, white-box logit/KL, feature/hidden-state, self-distillation, QAT and structured pruning. Teacher and student identities, revisions, tokenizer compatibility and training-only data manifests are mandatory.

College 5 must cover sandboxed agent learning. Untrusted code must run only in a separately provisioned, network-disabled, resource-limited sandbox. A temporary directory is not a security boundary.

College 6 must cover EWC, replay/rehearsal, SLERP, TIES, DARE, evolutionary merging and federated averaging with privacy and forgetting evaluations.

## 6. Fair benchmark and certification contract

A competition is valid only when all contenders share:

- The same immutable challenge definition and version.
- The same input corpus and SHA-256.
- The same expected output and boundary fixtures.
- The same correctness oracle and numeric tolerance.
- The same hardware/OS/architecture/toolchain profile.
- The same warm-up, repetition, timeout and resource-limit policy.
- Pinned source commits and source hashes.
- A clean, isolated execution environment.

Keep CPU, NVIDIA, AMD, Apple Silicon, and other accelerator profiles separate. A result on Linux x86_64 is not an Apple Silicon result. A native macOS measurement is not an untrusted-code sandbox. Missing memory/energy/toolchain measurements are `null`/unavailable, never zero.

Record at least compile/build time, cold and warm execution latency, median and tail latency, throughput, peak RSS/accelerator memory, artifact size, energy where available, correctness, numerical deviation, toolchain versions, host identity, source commit, input hash, environment digest and raw output. Use repeated samples and confidence intervals; report noise and failed runs.

### 6.1 Metric direction and baseline comparisons

Every metric declares `direction = minimize | maximize | target_range`, units, tolerance and aggregation. Calculate improvement using direction-aware normalization. Never apply `candidate_score - baseline_score > 0` blindly: lower perplexity, loss, latency, memory and energy are improvements; higher accuracy, recall, throughput and task completion are improvements.

Markov perplexity is comparable only to a compatible sequence-scoring task with the same tokenization and evaluation split. It is not a universal pass/fail floor for clustering, retrieval, RL, or binary decoding. Each task has a suitable baseline and an explicit quality threshold. Speed cannot compensate for failed correctness or unacceptable quality regression.

### 6.2 Promotion states

Use separate states: `SPECIFIED`, `IMPLEMENTED`, `COMPILED`, `CORRECTNESS_TESTED`, `SANDBOX_TESTED`, `BENCHMARKED`, `INDEPENDENTLY_VERIFIED`, `TRAINING_APPROVED`.

A candidate becomes a challenge winner only after correctness passes and comparable measurements exist. Training ingestion requires a separate provenance, license, clean-room, privacy and human approval process. No winner may automatically alter model weights.

## 7. Integration with the 120-target model registry

The college may be applied to all 120 independent targets, but a target's configuration, readiness, training and evaluation status remain separate. Preserve 65 MasterBots and 55 independent domain models. Never collapse them into one record or reuse another target's artifact path, optimizer state, checkpoint, dataset split, or evidence.

Every run records target ID, division identity, strategy ID/version, runtime/language, base model/revision, dataset manifest and split ID, tokenizer/template, DoRA/AFT configuration where relevant, optimizer, seed, hardware, source commit, checkpoint hash and evaluation receipt.

## 8. Required repository integration

The central repository owns the versioned challenge/strategy contracts, task definitions, fair benchmark rules, provenance gates and evidence schema. Each specialist repository owns its implementation, build system, unit tests, native fixtures and source-level evidence.

The four specialist repositories are:

- Python: `DreamCo-Technologies/dreamco-language-labs`
- C: `DreamCo-Technologies/dreamco-c-embedded`
- Rust: `DreamCo-Technologies/dreamco-rust-runtime`
- Swift: `DreamCo-Technologies/dreamco-swift-platform`

A central runner may orchestrate pinned native implementations; it must not silently replace missing implementations with a Python reference. Reference kernels are correctness oracles only and must be labelled as such.

## 9. Current known reconciliation items (2026-12-15)

- The central Arena contract currently recognizes RE-BIN-001 and VC-INDEX-001 as four-language implemented; eight other challenge families remain specification-only with Python reference kernels.
- The central workflow pins Swift at `6b059f628438d48d408ff0afd5fa7d1a7487199a`, while the current Swift default-branch README describes additional Arena submissions. The pinned revision and current branch must be reconciled before those newer submissions are counted as CI evidence.
- The Swift default-branch package README explicitly states that it is not yet a local model executor and does not download weights or launch inference. Do not claim Swift model-training or inference support from the preflight package.
- Current latest specialist push commits have successful CI summaries for Swift, Python, C and Rust; this is repository CI evidence, not proof that every challenge or training strategy is implemented.
- The central Dreamcobots commit `69ac5a3b913eaec9e205d28a71f49352582f9d5d` has multiple failed workflow runs. Those failures must be tracked and fixed independently; this architecture document does not close them.

## 10. Acceptance criteria for this architecture

1. The strategy registry covers the seven colleges and all 100 classical/statistical entries.
2. Each strategy declares a valid task-specific capability interface and metric direction.
3. No strategy is called implemented until its native source, tests and pinned commit exist.
4. Python, C, Rust and Swift can compete on the same applicable fixtures without hidden language-specific input differences.
5. All measurements are environment-scoped and reproducible.
6. Correctness and quality are hard gates before performance ranking.
7. Training approval remains separate from benchmark victory.
8. All 120 target identities and artifact lineages remain independent.
9. DoRA and AFT are verified in the actual training path, not just listed in configuration.
10. Production deployment remains separately human-authorized.


## 10. Current implementation truth and runtime boundaries

The current executable central implementation contains a Python `TrainerStrategy` lifecycle, a College 0 higher-order n-gram Markov baseline, a direction-aware certification contract, a 120-target bake-off orchestration harness, and dataset split binding. The 120-target test uses an injected fixture loader and test candidate; it verifies independent orchestration and evidence formatting, **not 120 real model-training runs**. No model weights or trained status are created by that test.

The 100-method catalog is metadata until each strategy receives a real implementation, native tests, benchmark fixtures, and evidence. The per-runtime matrix records the higher-order n-gram Markov strategy as Python, C, and Rust `implemented_unverified` on their open PR branches, and Swift `verified` on its exact PR test commit. The other 99 classical methods remain planned. DoRA, AFT assistant-label masking, neural pretraining, preference optimization, distillation, and RL are not implemented by this initial Markov strategy.

Python, C, Rust, and Swift are equal implementation environments. This central Python package is not a substitute for native implementations in `dreamco-language-labs`, `dreamco-c-embedded`, `dreamco-rust-runtime`, and `dreamco-swift-platform`. A Python wrapper that launches another language does not count as that language's independent implementation. Each language must implement the same applicable contract, run the same fixtures, and produce commit-pinned evidence. The Swift native baseline is proposed in [dreamco-swift-platform PR #18](https://github.com/DreamCo-Technologies/dreamco-swift-platform/pull/18); its `Swift Platform CI` passed on exact commit `9e24be960b315eaa865511ff52e42231f87c41e3`, but the PR remains unmerged. Native C and Rust baselines are proposed in [dreamco-c-embedded PR #15](https://github.com/DreamCo-Technologies/dreamco-c-embedded/pull/15) and [dreamco-rust-runtime PR #16](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/pull/16); both passed exact-head repository CI on their current unmerged PR commits. The central Python certification hardening in this PR remains under exact-head CI.

### Current Arena reconciliation

The central Arena contract currently documents two executable challenges, RE-BIN-001 and VC-INDEX-001, implemented across all four languages. The Swift default-branch README additionally describes VC-LOG-001, but the central workflow still pins Swift commit `6b059f628438d48d408ff0afd5fa7d1a7487199a`. Reconcile the exact Swift source revision and run the central workflow against that revision before counting VC-LOG-001 as an integrated four-language challenge.

The Arena's existing RSS documentation also says unavailable RSS is represented as zero while simultaneously instructing readers to treat it as missing. That is an evidence-schema ambiguity: a measured zero and an unavailable measurement must be represented distinctly (prefer nullable value plus an explicit measurement status). Until corrected, do not rank candidates using unavailable memory measurements.

The Swift package README explicitly says the package is not yet a local model executor and does not download weights or launch inference. Do not infer Swift model-training or inference readiness from Arena fixtures or compute preflight.

### Cross-language implementation rule

The shared contract is language-neutral; each runtime implements idiomatic, typed capability interfaces. Not every algorithm supports `fit(X, y)` and `predict_proba(X)`: RL agents, retrieval indexes, clustering, state estimators, sequence generators, and language-model trainers need distinct capability interfaces. All strategies share lifecycle, dataset binding, benchmark identity, checkpoint lineage, and evidence requirements without pretending their tasks are identical.



## 8.1 DoRA and assistant-only fine-tuning implementation

The Python reference implementation lives in `training_college/college_2_supervised_peft/dora_aft.py`; its curriculum and gates are in `training_college/college_2_supervised_peft/curriculum_dora_aft.json`.

- **DoRA:** each selected `nn.Linear` freezes its base weight and bias, learns low-rank direction factors, and learns a separate row-magnitude vector. Initialization preserves the original linear output. The optimizer is restricted to adapter parameters.
- **AFT:** token labels are generated only from contiguous, tokenizer-bound `assistant` role spans. System, user, assistant-header, tool, and padding positions are `-100`. The attention mask remains independent from the label mask. Packed examples receive a block-diagonal causal attention mask and reset position IDs at each record boundary, so one record cannot attend into another or inherit another record's position offset.
- **Dataset isolation:** `DoRAAFTStrategy` requires the verified training/private-holdout binding before training. The common `certify_strategy` lifecycle supplies the binding plus the exact verified training and holdout record-ID sets before the first update. Every batch must match the expected dataset ID, split ID, and an allowlisted record ID. Raw record IDs remain in memory only; checkpoints and adapters store a digest of each exact record set alongside the dataset-binding digest.
- **Training evidence:** a step must update at least one adapter parameter; frozen base parameters and buffers are version-checked each step and fingerprinted at checkpoint/restore boundaries. Checkpoints include optimizer and scheduler state, base-model ID/revision, tokenizer SHA-256, configuration, adapter tensors, and data-binding receipt. Restore requires the expected checkpoint SHA-256.
- **Adapter lifecycle:** adapter-only save/load is identity- and hash-bound. Unload restores the frozen base copy. Merge creates a separate model copy and verifies numerical parity before returning it. An optional PEFT backend is explicit and requires `use_dora=True`; it never silently replaces the standalone implementation.
- **College 0 comparison:** evaluation returns assistant-target perplexity, making the metric comparable with the n-gram Markov baseline on the same assistant-token count and exact private holdout. Promotion remains separate and requires strictly positive improvement over the baseline.

The 21 standalone tests exercise real PyTorch optimizer updates, frozen-base preservation, role-span and tokenizer validation, independent attention/label masks, padding, packed-sequence isolation, checkpoint/optimizer/scheduler restore, SHA and identity rejection, adapter load/unload/merge, PEFT configuration, and an end-to-end `certify_strategy` comparison. The local CPU test run passed 20 tests before repository CI. The CI workflow installs the pinned CPU PyTorch dependency and reruns the full contract suite.

**Status boundary:** DoRA/AFT is implemented as an unverified Python strategy pending exact-head repository CI. C, Rust, and Swift DoRA/AFT implementations remain planned. The adapter is not a substitute for any of the 120 independent full-weight model targets, and no production model training is claimed by these tests.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_dreamco_training_catalog.py](tools/build_dreamco_training_catalog.py)
- [tools/build_dreamco_training_examples.py](tools/build_dreamco_training_examples.py)
- [tools/build_dreamco_training_factory.py](tools/build_dreamco_training_factory.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
