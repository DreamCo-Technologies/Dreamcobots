# DreamCo Fast-Track Knowledge Index and Router Baseline

## Included

- Deterministic SHA-256 deduplication across curriculum, AI College, configuration, evidence, and resource text/JSON sources.
- BM25 lexical retrieval with source-file provenance.
- Independent Naive Bayes heads for execution mode, division, college, specialist repository, and primary-route labels where source records provide those fields.
- Strict train, holdout, and retrieval-only separation.
- Rights-aware training: restricted records are excluded; unknown-rights records may be indexed for private retrieval but are not used to fit the router.
- Fail-closed certification with a 100% default holdout threshold and a minimum sample size.

## Run

    python scripts/fast_track_mastery.py
    python -m unittest discover -s tests -p test_fast_track_mastery.py

Outputs are written to artifacts/fast_track_brain/ and evidence/buddy_fast_track_mastery.json.

## Limits and honest status

This is not a 45-million-parameter model trainer and does not modify neural weights. It is a CPU-friendly indexing and routing baseline. The separate experimental 45M-class trainer and curriculum contracts are tracked in PR #18937; synthetic curriculum templates are not a substitute for rights-reviewed subject-matter data.

A holdout pass certifies only each available routing head in the tested lexical routing baseline on the supplied independent holdout records. It does not certify every fact, every resource route, every modality, or every specialist repository. No sub-5ms latency or 70% ingestion reduction is claimed without repeatable benchmarks.

The script indexes text-based files already present in the repository. It does not download or transcribe videos, books, PDFs, or model weights. Media and document extraction should be implemented as separate adapters with provenance and rights checks.

A zero-dollar result is not guaranteed. GitHub Actions usage may consume included plan quotas or incur charges depending on account and runner configuration. The evidence records cost as unmeasured instead of assuming $0.00.
