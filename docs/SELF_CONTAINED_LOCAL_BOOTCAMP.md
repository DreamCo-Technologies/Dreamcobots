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

- one shared foundation/backbone where the selected architecture and license allow it;
- one isolated specialist adapter and dataset boundary per division;
- separate division-level train, validation and private holdout records;
- independent benchmark, safety and regression evidence;
- no automatic promotion, packaging for sale, or commercial approval.

The curriculum mapping is a shared foundation template, not a completed domain-authored course. Division-specific lessons, examples, labs and answer keys still require authored and reviewed source content. The planner does not create fake training examples, weights, loss values, benchmark scores, or signed evidence.

## Lane authorization

Optional local-only lane authorizations may be stored in `config/local-bootcamp-authorizations.json`. Keep this file untracked and keep private keys, bearer tokens, customer data and holdout answers outside Git. The schema is `dreamco.local_bootcamp_authorizations.v1`.

Every lane must have local references for its signed dataset manifest, dataset signature, policy public key, recipe, tokenizer directory, run ticket, ticket signature, ticket public key and teacher policy. A lane also needs an approved rights review and explicit compute budget.

A lane marked `READY_FOR_FOUNDRY_PREFLIGHT` means only that the referenced local inputs exist and the local review/budget fields are present. It is **not** cryptographic verification. The existing Model Foundry verifier remains authoritative for Ed25519 signatures, hashes, license permissions, split isolation, run-ticket bindings and the exact source commit. The actual trainer must perform its own preflight before any optimizer step.

No blanket approval authorizes all 65 divisions. Each division needs a correctly bound authorization and budget. The planner never launches training.

## Training integration and current limitation

The canonical training owner remains `stages/05_model_foundry/train_weights.py`, with its signed-manifest and run-ticket controls. Use that existing path rather than introducing a second weight-update system.

**Important dependency boundary:** the current Model Foundry trainer imports the Transformers runtime and uses its model-loading APIs. This new offline planner is independent of those packages, but it does not yet replace the Foundry training runtime with a native PyTorch/MLX implementation. Therefore the repository does not yet satisfy a literal guarantee that the *entire weight-training stack* can run with the `huggingface_hub` package absent. That is a separate engineering milestone and must be completed and tested before making that broader claim.

The optional Hugging Face publisher, if enabled in a future release workflow, must remain a separate lazy-loaded export plugin. It must never be imported by the core planner, local dataset builder, trainer, evaluator or local release packager.

## Release truth

A local readiness plan is not a trained checkpoint. A checkpoint is not a passed holdout. A passed holdout is not commercial clearance. Release packaging must consume actual checkpoint hashes, independent evaluation attestations, complete SBOM/license evidence and human release approval.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_buddy_self_bootcamp.py](tools/build_buddy_self_bootcamp.py)
- [server/buddy-local-chat-adapter.ts](server/buddy-local-chat-adapter.ts)
- [server/buddy-self-improvement-policy.ts](server/buddy-self-improvement-policy.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-local-chat-adapter.test.ts](tests/buddy-local-chat-adapter.test.ts)
- [tests/buddy-self-improvement-policy.test.ts](tests/buddy-self-improvement-policy.test.ts)
