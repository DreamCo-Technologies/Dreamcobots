# Buddy GitHub CPU Training Proof and Production Training Path

## Purpose

This adds a small, real PyTorch training exercise that can execute on a standard GitHub-hosted CPU runner. It verifies that GitHub Actions can install a CPU training runtime, execute optimizer steps, change model parameters, reduce training and validation loss, save a checkpoint, reload it, and retain a SHA-256 integrity receipt plus a SQLite evidence row.

Run locally:

```bash
python -m pip install "torch>=2.4,<3"
python tools/run_buddy_github_training_proof.py --output-dir artifacts/buddy-github-training-proof --epochs 60
python -m unittest tests.test_buddy_github_training_proof -v
```

Run in GitHub Actions using the **Buddy GitHub CPU Training Proof** workflow. It runs for relevant pull requests, main-branch changes, manual dispatch, and a weekly scheduled check. It uploads the checkpoint and evidence as a workflow artifact.

## Exact scope and non-claims

This is a tiny educational GRU next-token model trained on programmatically generated synthetic modular-successor sequences. It is intentionally not one of the canonical 120 targets, is not the exact 54,342,144-parameter architecture, and is not suitable for sale or production use. It proves a real optimizer-driven model update can execute on GitHub-hosted CPU infrastructure; it does not prove that GitHub provides a GPU or that the 54M model has trained.

The script rejects non-finite loss, requires changed parameter hashes, requires training and validation loss improvement, verifies checkpoint SHA-256, reloads the saved weights and checks that the reloaded model reproduces the same holdout metrics. It records an integrity receipt and SQLite row. The receipt is SHA-256 integrity evidence, not an Ed25519 signature or an independent certification.

## Production division training remains separate

The canonical fleet is 120 independent training targets: 65 MasterBots plus 55 domain models. Their independent full-weight, tokenizer, dataset, optimizer, checkpoint, and private holdout requirements remain unchanged. The 54,342,144-parameter configuration is a starting architecture, not a permanent model-size ceiling. Larger architecture families require their own recipe, hardware, memory, training-cost, rights, and benchmark validation.

Do not run the supplied reference-solution fallback as model output, do not create placeholder adapter files when the trainer is missing, do not treat a missing holdout as a 100% pass, and do not execute arbitrary generated Python in a temporary directory as though that were an isolated sandbox. The production loop must use the existing Foundry pipeline:

1. Select a canonical division from `config/generated/canonical-120-division-catalog.json`.
2. Resolve its independently owned dataset, tokenizer, train/validation/private-holdout splits and signed rights manifest.
3. Require a per-division signed run ticket, protected approval, compute approval and budget limit.
4. Run the native Foundry tokenizer/packing and `stages/05_model_foundry/train_weights.py` pipeline on an approved isolated worker.
5. Verify optimizer steps, actual tensor updates, full parameter count, checkpoint and tokenizer hashes, and resume state.
6. Evaluate on the separately authorized private holdout with baseline/regression/safety checks.
7. Record an independently verifiable evidence receipt; promote only after human release approval.

The ticketed GPU workflow intentionally targets a protected self-hosted GPU runner. GitHub-hosted CPU runners are for tests, orchestration, and small proof workloads; they are not a free GPU-training entitlement. The current signed authorization manifest is empty, so canonical division weight updates remain blocked until eligible data and explicit approvals exist.

## Bootcamp loop and sandbox rules

Bootcamp lesson completion, code exercises, and model-weight training are separate evidence types. A learner can pass a sandbox exercise without the model weights changing. A training run can change weights without proving specialist mastery. Both require their own evidence.

Candidate code must run in the existing sandbox executor with filesystem, process, network, CPU, memory, timeout, and output limits. A temporary directory alone is not a security boundary. Reference solutions are grading material, never silently used as the candidate model's output. An empty holdout is a hard failure, never a perfect score.

SFT records must be source-reviewed, rights-cleared, deduplicated and tied to the selected division. DPO pairs require independently sandbox-verified chosen and rejected candidates plus grader attestations. Generated candidates remain review-pending until approved. Private user data remains private by default and is not shared across users or divisions.

## Dataset creator marketplace

DreamCo Model Studio and Marketplace already defines dataset source and marketplace listing contracts. Dataset sales should be a first-class marketplace product, separate from permission to train. Every dataset listing must show creator identity, ownership/authority, exact version and content hash, source provenance, license, allowed operations (view, download, commercial use, fine-tune, redistribution), exclusions, PII/sensitive-data review, retention, update cadence, pricing, and dispute/takedown path.

A purchase grants only the rights explicitly listed. Dataset ownership does not automatically grant training, redistribution, sublicensing, or commercial-use rights. Keep buyer access and seller payout records tenant-scoped. Never publish raw private/user data by default; require explicit authority and consent, review, and a rights manifest. Dataset purchases must not silently enroll data into DreamCo's own training corpus.

## Completion status

- GitHub CPU micro-model training proof: implemented by this change; actual success is pending the exact-head Actions run.
- Canonical 120-model training: blocked pending per-division rights-cleared datasets, signed tickets, protected worker availability, and real full-weight runs.
- Bootcamp curriculum: broad curriculum and queues exist; lesson authoring, sandbox practice, independent holdout and regression evidence must be measured per capability and division.
- Dataset marketplace: product architecture exists; production listings, payments, seller onboarding, access delivery, payouts and takedown must be verified before launch.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/run_buddy_github_training_proof.py](tools/run_buddy_github_training_proof.py)
- [buddy/easy_github/buddy_easy_github.py](buddy/easy_github/buddy_easy_github.py)
- [buddy/easy_github/buddy_easy_github_test.py](buddy/easy_github/buddy_easy_github_test.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
