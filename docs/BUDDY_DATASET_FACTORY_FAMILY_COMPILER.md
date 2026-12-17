# Buddy Dataset Factory: family compilation

## Purpose

`tools/compile_dataset_families.py` is a deterministic family-and-division
compilation layer over the existing `tools/build_training_dataset.py`
rights validator and `config/dreamco-dataset-factory.json` family registry.
It is additive: it does not replace the canonical curriculum schema,
authorized-training manifest, model-foundry authorization checks, or existing
mixture compiler.

## Run

```bash
PYTHONPATH=. python tools/compile_dataset_families.py \
  --input data/training/approved_records.jsonl \
  --output-dir artifacts/dataset-factory
pytest -q tests/test_dataset_family_compiler.py
```

Repeat `--input` for additional JSONL sources. Inputs must satisfy both
contracts: the existing training-record rights validator and every field in
the factory config's `record_requirements`. The compiler additionally checks
field types and controlled states for mastery level, authoring method,
approval, privacy review, UTC timestamp, content hash, and rights references.
A factory configuration that omits or duplicates its required-field list is
rejected rather than silently weakening validation.

## Outputs

- One JSONL file per populated family and division.
- `compile_receipt.json` with input/config/output hashes, exact compiler and
  rights-validator hashes, counts, duplicate suppression, rejection reasons,
  and a truthful training-status boundary.
- No empty placeholder datasets are emitted.

The compiler is deterministic for identical input bytes and configuration.
It does not put wall-clock timestamps into outputs or receipts. Content identity includes family, domain, division, learning objective,
difficulty, prompt/completion, verification test, and rights/provenance
attributes (source kind/reference, owner evidence, source hash, permissions,
rights references, authoring method, and reviewer). Identical educational
text with different ownership or licensing evidence is therefore retained as
separate governed records. An unmapped/rejected record does not reserve its
record ID and suppress a later valid record. Recompilation removes stale files only when they are explicitly listed
in a prior compiler receipt with validated in-family paths; untracked files
are never swept. Rejection entries retain the source filename and input line.
The CLI exits nonzero when no eligible records remain, while still writing the
receipt for diagnosis. The receipt hash scope is explicitly recorded and covers the canonical receipt
before its own hash field is added. The receipt also reports per-domain,
per-division, difficulty, source-kind, and commercial-permission counts;
configured domains and divisions without records are explicit. It does not
silently imply full fleet coverage. The compiler does not assign train,
validation, or holdout splits; downstream training must create and verify
separate leakage-resistant splits.

## Data-quality and governance checks

Records are rejected when required factory metadata is missing, values have
the wrong type, a mastery level is outside G0-G6, the authoring method is not
one of the contract's supported values, approval is not `APPROVED`, privacy
review is not `PASSED`, or the recorded timestamp is not timezone-aware UTC.
The existing rights validator independently requires explicit training
permission, source provenance, owner evidence, source hash, and AI-training
permission. Commercial-use permission is recorded as a separate boolean; a
false value does not block non-commercial training, and this compiler never
asserts commercial rights.

The compiler preserves the original record fields and adds a deterministic
content identity. Output writes reject symlinked destination paths and
symlinked parent directories to prevent family output from escaping the
configured output directory. Malformed JSON enum values are rejected rather
than allowed to crash validation. It does not claim that the declared content
hash is a cryptographic signature or independently prove the accuracy of
source attestations. Human review and signature verification remain separate gates.

## Rights and training boundary

A record is emitted only when the existing validator accepts its source kind,
rights status, training permission, AI-training permission, owner evidence
reference, source hash, division, and synthetic-data requirements where
applicable, and the factory record contract is satisfied.

Compilation is not rights approval. This tool does not sign receipts, change
`config/authorized-training-datasets/manifest.json`, authorize a weight
update, establish that a model has trained, or claim mastery. A separate
owner-controlled authorization and evaluation process remains mandatory.

## Current coverage and limitations

The seven families in the existing factory config are the authoritative
family taxonomy. The compiler routes only domains explicitly listed there.
It does not infer division-to-family mappings, invent examples, fetch external
sources, scrape repositories, or consume private/customer data automatically.
Unmapped domains and invalid records appear in the rejection report.

The 65-division routing is per record's already validated `division_id`.
This is not a declaration that all 65 divisions have training-ready data.
The 120-target model fleet remains governed by its existing independent
target registry and evidence gates; this compiler does not collapse targets
or create training eligibility for any target.

## Mainline integration audit (2026-12-16)

The canonical `config/authorized-training-datasets/manifest.json` currently
contains an empty `datasets` array. Therefore this PR does not produce a
production training dataset from mainline records; its tests use isolated
fixtures only.

The Google-proposed direct imports
`buddy.finance.capital_funding_engine`,
`buddy.advisory.multi_domain_advisory_engine`,
`buddy.compliance.ai_law_compliance_engine`, and
`buddy.world.global_intelligence_hub`, plus the proposed
`data/training/self_healing_lessons.jsonl` and
`data/training/user_bug_lessons.jsonl`, were not found at the audited
mainline paths. They must not be imported or treated as available sources
until their implementation is merged and independently verified.

When those source modules land, each should provide an explicit adapter that
maps its verified output into the existing approved-record contract. Adapters
must preserve jurisdiction/source freshness, citations, source rights,
safety-review state, and repair-verification evidence; they must not
manufacture approvals or turn illustrative examples into observed facts.
