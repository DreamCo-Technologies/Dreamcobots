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

Repeat `--input` for additional JSONL sources. Inputs must already use the
record contract enforced by `tools.build_training_dataset.validate_record`.
Each accepted row must also carry a `domain` present in exactly one family
in `config/dreamco-dataset-factory.json`.

## Outputs

- One JSONL file per populated family and division.
- `compile_receipt.json` with input/config/output hashes, counts, duplicate
  suppression, rejection reasons, and a truthful training-status boundary.
- No empty placeholder datasets are emitted.

The compiler is deterministic for identical input bytes and configuration.
It does not put wall-clock timestamps into records or receipts. Content
identity is based on family, domain, division, prompt, and response, so
identical examples are deduplicated even if their record IDs differ.

## Rights and training boundary

A record is emitted only when the existing validator accepts its source kind,
rights status, training permission, AI-training permission, owner evidence
reference, source hash, division, and synthetic-data requirements where
applicable. Missing or pending rights fail closed.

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
