# Verified APR-021 54.342M MasterBot checkpoint and competitor evidence contract (legacy path)

Every canonical MasterBot uses `checkpoints/buddy-<div_key>-54m/` and must provide three non-empty artifacts:

- `model.safetensors`: parseable safetensors with complete, non-overlapping tensor byte ranges and exactly 54,342,144 parameters.
- `tokenizer.json`: train-split corpus-learned native BPE v3 with 32,000-token vocabulary, 31,732 learned merges and complete UTF-8 byte fallback.
- `evidence_stamp.json`: at least 100 completed steps, a run ID, dataset-manifest and training-config hashes, exact checkpoint/tokenizer hashes, and finite loss observations whose final value is below the initial value.

Run `python tools/verify_45m_checkpoints.py` (legacy script path; validates APR-021 MasterBots). Missing, malformed, mismatched, non-convergent, or incomplete artifacts are BLOCKED. The audit does not create checkpoints, train weights, download competitors, or certify production readiness. A self-authored evidence stamp is structural evidence only and still requires independent audit of the run record and provenance.

External competitor candidates belong in `baselines/competitor_registry.json`. The registry starts empty intentionally. Admission requires an immutable 40-character revision, local checkpoint and tokenizer artifacts with SHA-256 hashes, license-review evidence, and explicit benchmark-permission evidence. Public availability alone is not permission. No baseline is silently substituted.
