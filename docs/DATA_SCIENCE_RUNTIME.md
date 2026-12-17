# DreamCo Data Science Runtime

## Offline dataset quality profiler

The reusable generic CSV profiler is implemented in `buddy/data_science/quality.py` and exposed through `python -m buddy.data_science.quality`.

```bash
python -m buddy.data_science.quality --csv data.csv --contract data-quality-contract.json --output quality-report.json
```

Contract schema: `dreamco.data_quality_contract.v1`. A safe example is provided at `config/data-science-quality-contract.example.json`. It declares required columns, a composite primary key, numeric fields/ranges, sensitive columns, completeness/duplicate thresholds and optional timezone-aware freshness rules.

The report includes source and contract SHA-256 pins, row/column counts, redacted per-column profiles and explicit checks. Run its regression suite with `python -m pytest -q tests/test_data_science_quality.py`. It never emits raw cell values or sample rows. Sensitive-looking columns are automatically redacted by name; owners should also declare sensitive columns explicitly because header heuristics cannot detect every sensitive field.

Limits are intentional: UTF-8 CSV only, 50 MiB maximum source, 500,000 data rows and 500 columns. The profiler is offline and read-only. It does not infer causality, fit or promote models, or write to a data warehouse.

## Existing specialized gates remain authoritative for their domains

- `tools/score_data_package_dataset.py`: O*NET synthesis-package QA against a pinned O*NET reference. It is not replaced by the generic profiler.
- `tools/license_provenance_gate.py`: rights/provenance and sale-scope gate.
- `tools/validate_buddy_dataset_splits.py`: privacy-minimized split-manifest structural preflight only.
- `tools/build_sellable_data_package.py`: package structure and sellable-release refusal gate.
- `tools/build_dreamco_training_catalog.py`: indexes repository resource manifests; does not ingest source content or train models.

## Status boundary

A passing quality report means only that the declared data-quality checks passed for the exact hashed CSV and contract. It does not establish ownership, license, consent, privacy approval, training authorization, independent holdout custody, model quality, production integration or commercial rights.

## Data Scientist agent

The current profile is `bots/data-scientist.md`. The implemented profiler covers one offline data-quality capability; all seven other declared capabilities still need separately tested adapters and evidence.

The Data Scientist profile remains `Production ready: False` until every declared capability has independent sandbox evidence, approved adapters, authentication/authorization, audit receipts, deployment telemetry and owner review. This profiler supplies one local/offline capability only; it is not a production runtime by itself.
