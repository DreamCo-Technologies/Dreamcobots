# Buddy DreamCo Repository Learning
The repository worker indexes allowlisted first-party DreamCo files into SQLite FTS5. Search returns source paths, line ranges, commit SHA and chunk SHA-256 so the Buddy answer layer can cite exact evidence. The same indexed snapshot can be exported into a training dataset.

## Pipeline
1. \`ingest\` walks configured first-party roots, excludes generated/dependency/private paths, redacts likely credentials, chunks text and builds FTS5.
2. \`search\` returns citation records such as \`docs/architecture.md#L12-L38\`.
3. \`dataset\` exports approved chunks with stable record IDs and source provenance.
4. \`authorize\` signs a Foundry-compatible dataset manifest with an ephemeral Ed25519 key.
5. \`verify\` calls the existing Model Foundry Ed25519 manifest verifier and verifies dataset bytes.
6. \`train\` trains a small CPU GRU baseline on deterministic train records and evaluates on the isolated holdout split.

## Protection
Configure GitHub Environment \`buddy-training-approval\` with required reviewers and set its \`BUDDY_TRAINING_APPROVAL\` secret to \`APPROVED\` before training can run. Repository indexing runs independently even when the training approval secret is absent. The workflow uses GitHub-hosted CPU only and does not provision external GPU resources. The ephemeral key proves integrity for that run, not a permanent organizational trust root. The public key and signed manifest are retained as evidence; the private key is deleted before training.

## Honest scope
The first checkpoint is an experimental repository-language baseline, not a replacement for Buddy's general foundation model. The held-out benchmark measures next-character prediction on DreamCo repository text only; it does not certify reasoning, code correctness, safety or production readiness. The checkpoint is never automatically promoted.

The SQLite index is a retrieval substrate. Live Buddy application integration must connect its answer/retrieval service to the \`search\` command; this workflow does not silently grant production Buddy runtime access to repository files.
