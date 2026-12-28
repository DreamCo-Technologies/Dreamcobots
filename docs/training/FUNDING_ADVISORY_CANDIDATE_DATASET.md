# Funding and Advisory Candidate Dataset

## Generate

Run:

```bash
PYTHONPATH=. python scripts/export_funding_advisory_lessons.py
```

The default output is data/training/candidates/funding_advisory_mastery.candidate.jsonl. The current catalog generates one Q&A candidate per funding instrument, one per high-risk financing/scam pattern, and one per advisory domain.

## Candidate-only state

Every generated record is explicitly marked:
- PENDING_HUMAN_REVIEW
- privacy NOT_REVIEWED
- rights NOT_VERIFIED
- training_permission false
- commercial_use_permission false
- training_eligible false
- SPECIFIED_NOT_TRAINED

The exporter is deterministic and writes atomically. It does not write to the authorized training manifest, the approved dataset path, or any model checkpoint.

## Promotion requirements

Before a candidate can be compiled into an approved family dataset, the owner must verify source rights, training permission, commercial-use permission separately, factual and legal currency, privacy, source provenance and hashes, target/division mapping, difficulty, reviewer identity, UTC review receipt and explicit approval. The existing tools/compile_dataset_families.py and authorized-training manifest remain the authoritative downstream gates.

A generated Q&A record is not a trained model, a weight update, evidence of mastery, or permission to train any of the 120 independent model targets.
