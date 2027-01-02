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
The workflow runs on GitHub-hosted CPU only and does not provision external GPU resources. The DreamCo repository owner has explicitly approved learning from original repository material in this project request. If the buddy-training-approval GitHub Environment is configured with required reviewers, GitHub will pause the training job for that review; otherwise the signed, time-bound run ticket remains the machine-enforced authorization gate. The ephemeral key proves integrity for that run, not a permanent organizational trust root. The public key and signed manifest are retained as evidence; the private key is deleted before training.

## Honest scope
The first checkpoint is an experimental repository-language baseline, not a replacement for Buddy's general foundation model. The held-out benchmark measures next-character prediction on DreamCo repository text only; it does not certify reasoning, code correctness, safety or production readiness. The checkpoint is never automatically promoted.

The SQLite index is a retrieval substrate. Live Buddy application integration must connect its answer/retrieval service to the \`search\` command; this workflow does not silently grant production Buddy runtime access to repository files.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_conversation_learning_policy.py](tools/buddy_conversation_learning_policy.py)
- [tools/buddy_failure_learning.py](tools/buddy_failure_learning.py)
- [tools/buddy_learning_economics.py](tools/buddy_learning_economics.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_conversation_learning_policy.py](tests/test_buddy_conversation_learning_policy.py)
- [tests/test_buddy_failure_learning.py](tests/test_buddy_failure_learning.py)
- [tests/test_buddy_learning_economics.py](tests/test_buddy_learning_economics.py)
