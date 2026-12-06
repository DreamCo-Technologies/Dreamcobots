# Self-contained local Buddy Bootcamp

## Core guarantee

The local readiness planner and its CLI use only the Python standard library. They do not import `huggingface_hub`, Transformers, or any model-hosting client; they do not make network calls, download datasets, fetch model weights, or publish artifacts. The default mode is `self_contained_local`.

Run the offline readiness inventory:

```bash
python scripts/run_local_bootcamp.py
python -m unittest discover -s tests -p 'test_local_bootcamp_orchestrator.py' -v
```

The result is written to `local_bootcamp_artifacts/local_bootcamp_readiness.json` and contains exactly the 65 canonical MasterBot divisions from `config/masterbot-65-registry.json`. Each lane also receives a shared curriculum foundation mapped from the DreamCo-owned `config/dreamco-universal-capability-taxonomy.json`: capability domains, learning modules, exercises, projects, assessments and actor modes.

## 65-lane architecture

The planner follows the existing `config/division-model-productization.json` policy:

- 65 distinct, independently initialized full-weight 45M models under the current canonical model policy;
- one isolated dataset, tokenizer, run-ticket, checkpoint and holdout boundary per division;
- shared trainer code is permitted, but shared trainable weights and adapter-only substitutes do not satisfy the independent 45M model contract;
- separate division-level train, validation and private holdout records;
- independent benchmark, safety and regression evidence;
- no automatic promotion, packaging for sale, or commercial approval.

The curriculum mapping is a shared foundation template, not a completed domain-authored course. Division-specific lessons, examples, labs and answer keys still require authored and reviewed source content. The planner does not create fake training examples, weights, loss values, benchmark scores, or signed evidence.

## Lane authorization

Optional local-only lane authorizations may be stored in `config/local-bootcamp-authorizations.json`. Keep this file untracked and keep private keys, bearer tokens, customer data and holdout answers outside Git. The schema is `dreamco.local_bootcamp_authorizations.v1`.

Every lane must have local references for its signed dataset manifest, dataset signature, policy public key, recipe, tokenizer directory, run ticket, ticket signature, ticket public key and teacher policy. For the canonical Foundry workflows, place the manifest and authorized data under `$HOME/DreamCo-private-data` on both the preparation and GPU runners, or configure `DREAMCO_AUTHORIZED_DATA_ROOT` to the runner-local root. A lane also needs an approved rights review and explicit compute budget. Keep the manifest, source corpus, private holdout answers, and signing keys out of Git.

A lane marked `READY_FOR_FOUNDRY_PREFLIGHT` means only that the referenced local inputs exist and the local review/budget fields are present. It is **not** cryptographic verification. The existing Model Foundry verifier remains authoritative for Ed25519 signatures, hashes, license permissions, split isolation, run-ticket bindings and the exact source commit. The actual trainer must perform its own preflight before any optimizer step.

No blanket approval authorizes all 65 divisions. Each division needs a correctly bound authorization and budget. The planner never launches training.

## Training integration and current limitation

The canonical training owner remains `stages/05_model_foundry/train_weights.py`, with its signed-manifest and run-ticket controls. Use that existing path rather than introducing a second weight-update system.

**Native runtime status:** the v2 scratch recipe path now uses `stages/05_model_foundry/local_scratch_trainer.py` through `train_weights.py --backend local_torch`, with no Transformers/PEFT dependency. The protected ticketed workflows generate the 65 lane recipes, build local byte tokenizers and token shards, and run training/holdout commands inside verified Linux network namespaces. The legacy v1 Transformers path remains separate and is not the canonical 65-model trainer.

This establishes the training execution path, not actual trained models. The local readiness planner still never launches training, and no lane may train until its rights-cleared data, signed manifest, tickets, budget, protected runner, and human approval are present.

The optional Hugging Face publisher, if enabled in a future release workflow, must remain a separate lazy-loaded export plugin. It must never be imported by the core planner, local dataset builder, trainer, evaluator or local release packager.

## Release truth

A local readiness plan is not a trained checkpoint. A checkpoint is not a passed holdout. A passed holdout is not commercial clearance. Release packaging must consume actual checkpoint hashes, independent evaluation attestations, complete SBOM/license evidence and human release approval.
