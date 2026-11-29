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
