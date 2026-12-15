# DreamCo Training Strategy College

The Training Strategy College is the shared adapter and evidence layer for seven
progressive training colleges. It complements, and does not replace, the
existing G0-G6 curriculum, 120-target model registry, signed dataset manifests,
five-prerequisite training readiness gate, and native full-weight model foundry.

## Colleges

| College | Focus | Strategy families |
|---|---|---|
| 0 | Classical and statistical baselines | Higher-order Markov n-grams, Kneser-Ney, HMM, TF-IDF/BM25, trees/GBDT |
| 1 | Foundation and pretraining | CLM, MLM, span corruption, Prefix-LM, InfoNCE/CLIP, multi-token prediction |
| 2 | Supervised and parameter-efficient | Full SFT, LoRA, QLoRA, DoRA, AdaLoRA, prompt/prefix tuning, IA3, adapter mixtures |
| 3 | Alignment and preference | PPO/RLHF, DPO, GRPO, ORPO, KTO, SimPO, RLAIF |
| 4 | Distillation and compression | Black-box synthetic data, logit KL, hidden-state matching, self-distillation, QAT, pruning |
| 5 | Autonomous and RL agents | Q-learning, DQN, A2C/A3C, SAC, MCTS, sandbox self-play, execution-guided rewards |
| 6 | Continual and evolutionary | EWC, replay, SLERP/TIES/DARE, evolutionary merging, federated averaging |

The catalog is explicit about implementation status. Only the higher-order
n-gram Markov baseline is implemented by this initial integration; the other
strategies are declared planned and are not represented as runnable.

## Shared strategy contract

Every implemented strategy subclasses TrainerStrategy and implements
prepare_data(raw_records), train_step(batch), evaluate(holdout_records), and
export_checkpoint(destination).

Evaluation returns a MetricResult with a metric name, value, direction,
benchmark suite ID, immutable split ID, sample count, and private_holdout role.
Certification compares metrics only when all comparison identifiers and the
optimization direction match.

## Baseline and promotion rules

The n-gram Markov strategy reports perplexity (lower is better). It is distinct
from buddy_os.learning.markov_engine.MarkovChain, which currently models
first-order discrete workflow-state transitions. Both remain useful, but they
must not be conflated.

A bake-off must use unique stable record IDs, prove train/private-holdout IDs
are disjoint, train baseline and candidate on the same training records,
evaluate both against the same sealed holdout suite and split ID, compare the
same metric with the same optimization direction, and write a candidate
checkpoint with SHA-256 evidence.

The promotion gate normalizes metric direction: improvement is baseline minus
candidate for minimized metrics, and candidate minus baseline for maximized
metrics. A candidate that does not strictly exceed the configured minimum
improvement is rejected.

The data-binding type validates receipt identities, loader split IDs, data-plane
roles, and independently supplied verification flags; it does not itself
cryptographically verify receipt signatures. Production adapters must construct
it only after the repository’s signed-manifest and provenance verifier has
validated the referenced receipts.

The gate only marks a candidate ELIGIBLE_FOR_SEPARATE_REVIEW. It does not
promote a production checkpoint, grant mastery, or authorize training.
Existing dataset-rights verification, signed run tickets, compute
authorization, network isolation, model identity, and full-weight requirements
remain mandatory before any real model training run.

## 120-target integration

The strategy contract accepts a canonical division target identifier. It is
intended to run independently for each of the 65 MasterBot and 55 domain-model
targets. It does not merge identities, share trainable backbones, or treat
adapter-only training as satisfying the independent 45,038,208-parameter
full-weight target requirement.

## Run the contract tests

~~~bash
python -m unittest tests.test_training_strategy_college -v
~~~

No training is started by the test suite or by importing this package.


## Running all canonical targets

Use `run_canonical_bakeoffs()` with a repository-backed `DatasetSplitLoader`, a candidate strategy factory, and a College 0 baseline factory. The runner validates the canonical 65 + 55 catalog, creates a separate candidate checkpoint path for each division, requires the same benchmark `suite_id` across all targets, and requires each target's baseline and candidate to use the same receipt-bound private holdout split. Target-specific dataset IDs and split IDs may differ; the benchmark suite definition must not. The runner stops on the first contract failure and never promotes a checkpoint.

The production loader adapter must call the repository's signed-manifest, provenance, rights, and private-holdout verifiers before constructing `VerifiedDataSplitBinding`. The training college validates the returned receipt identities and record-to-loader split binding; it does not replace those upstream cryptographic verifiers.
