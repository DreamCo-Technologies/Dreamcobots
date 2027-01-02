# DreamCo Model Foundry Run Tickets

## Purpose

A signed dataset manifest proves which source records are authorized. A run ticket adds a short-lived, operation-specific authorization for one exact pipeline invocation. Foundry entrypoints verify both before processing data or updating weights.

## Ticket contract

The canonical JSON payload uses `dreamco.foundry.run_ticket.v1` and binds the exact source commit SHA, dataset-manifest SHA-256, teacher-ledger SHA-256, target model, division, backbone ID and revision, operation-specific run mode, maximum token budget, approved teacher IDs, issue/expiry timestamps, and a non-empty approval reference.

The signature is Ed25519 over sorted, compact UTF-8 JSON. The verifier fails closed on malformed payloads, invalid signatures, stale or overlong tickets, source/hash mismatches, wrong run modes, unapproved teachers, and token-budget excess.

## Entrypoint enforcement

The tokenizer, packer and weight trainer require a ticket, signature, public key, expected commit, model/division/backbone bindings, and caller token-budget ceiling. Their run modes are distinct: `tokenizer_build`, `token_packing`, and `weight_training`.

## Issuer and operations gate

A ticket is only as trustworthy as the key and approval process that issues it. Production workflows must issue tickets only after a protected GitHub Environment approval, using a dedicated policy-controlled signing key or an ephemeral key whose use is gated by required reviewers. A self-generated ephemeral key alone is not owner authorization. Configure required reviewers and restrict bypass before enabling automated optimizer jobs.

## Current scope

This change implements verification and CLI enforcement. Workflow ticket issuance and invocation updates are tracked separately so existing scheduled Foundry jobs are not silently broken or allowed to train without the new approval gate. No GPU provisioning, paid cloud job, or automatic checkpoint promotion is performed here.


## Signed shard handoff and weight training

The ticketed preparation workflow signs the token-shard manifest with the protected run-ticket Ed25519 key after validating it against the source dataset manifest. The weight trainer verifies the source manifest with the source-policy public key and the shard manifest with the separate run-ticket public key. This separation avoids requiring the long-lived source-manifest signing private key on the training runner.

The protected weight-training workflow:
1. downloads a specific preparation artifact by Actions run ID;
2. checks that tokenizer and packing tickets match the requested source commit, model, division, backbone and token budget;
3. verifies the shard manifest and every shard hash;
4. issues a separate `weight_training` ticket after environment approval;
5. requires the configured `dreamco-gpu-worker` runner to expose CUDA;
6. enforces the signed token budget against the total packed training shard tokens before optimizer steps;
7. uploads the checkpoint and ticket evidence without automatic promotion.

For the scratch 54M recipe, the ticket model ID must equal the recipe `run_name`, the division ID must equal recipe `division_id`, the backbone ID must be `dreamco-scratch-llama`, and the backbone revision must equal the exact source commit SHA. For a pretrained backbone, the ticket backbone ID and revision must match the recipe's pinned base-model ID and revision.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/model_foundry.py](buddy/learning/model_foundry.py)
- [website/model-foundry.html](website/model-foundry.html)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_model_foundry.py](tests/test_dreamco_model_foundry.py)
- [tests/test_dreamco_model_foundry_workflow.py](tests/test_dreamco_model_foundry_workflow.py)
- [tests/test_model_foundry.py](tests/test_model_foundry.py)
