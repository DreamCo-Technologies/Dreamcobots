# Public Telemetry & Radar — Glass Box Contract

## Goal

Expose sanitized system facts that help collaborators and automated reviewers understand DreamCo's structure, recent CI health, benchmark evidence and data provenance without exposing proprietary model assets or private operational data.

The public projection is intentionally narrower than the internal system. It does not read internal SQLite databases or arbitrary JSONL files. It consumes canonical JSON registries, GitHub's public workflow-run metadata, and two explicitly designated aggregate-only telemetry inputs under `artifacts/telemetry/public-radar/`.

## Feeds and schemas

| Feed | Purpose | Source |
|---|---|---|
| `fleet_health.json` | Commit identity, latest workflow status and catalog counts | GitHub Actions run metadata + canonical registries |
| `model_leaderboard.json` | Model tier, target parameter count, lifecycle status and measured aggregate metrics | 120-model registry + commit-pinned aggregate benchmark JSONL |
| `data_factory_stats.json` | Sample counts, deduplication and overlap summaries, license classes | Privacy-reviewed aggregate-only JSON |
| `capability_catalog.json` | Specialist repository inventory and model-target IDs | Specialist repository catalog + 120-model registry |

Schema contracts are versioned under `public_radar/schema_contracts/`. Existing architecture references are `ARCHITECTURE.md` and `docs/ARCHITECTURE.md`. A canonical `api_design.md` and `dreamcoin_protocol.md` were not present in the inspected main tree, so Public Radar does not invent or publish those specifications; they remain cataloguing gaps until authoritative source contracts are added.

## Holdout integrity

A holdout metric is displayed only as an aggregate record tied to:
- the exact model revision;
- the evaluation commit SHA;
- the explicit holdout status;
- an evidence SHA-256.

No holdout prompt, answer, expected output, hidden task, or generated completion is exported. A missing or absent record means `NOT_MEASURED` / `not_run`, not a zero score or a pass. This projection does not certify holdout independence; the evaluator and dataset-lineage controls remain authoritative.

## Model and router metrics

The current exporter publishes only aggregate model benchmark evidence when the dedicated allowlisted JSONL exists, including per-suite pass-rate/score summaries and p50/p95/p99 latency. It also projects the reviewed external model catalog, 23 model artifact sources, 23 inference-provider records, 7 weight-access classes, 29 capability areas and the 23-connector free/premium routing policy without secret references. Amazon Ergo is distinguished as an open-weight checkpoint family; Amazon Bedrock hosted inference is separately shown as paid and approval-gated. Router confusion matrices, escalation/fallback rates, p50/p95/p99 latency and memory metrics remain `NOT_REPORTED` until a dedicated aggregate-only producer emits pinned model/provider versions and task-suite identifiers. No metric is inferred from model catalogs or planned benchmarks.

## Provenance and curriculum

The initial data-factory feed is `NOT_REPORTED` until reviewed aggregate counters are supplied. Do not publish source rows, n-gram samples, curriculum lesson text, private skill mappings, or source URLs that have not passed license review. The capability feed exposes the 14 specialist repository records, 1,051 canonical bot profile IDs/divisions/categories, and 120 model-target IDs/statuses. Bot profiles are marked `CATALOGUED` because that is the evidenced registry state; dependency lists remain null rather than asserting that no dependencies exist.

## Publication boundary

The workflow runs tests, creates feed JSON and uploads the files as a bounded-retention artifact. It does not publish to Pages, write to the default branch, or merge a PR. A reviewed PR is required before making generated JSON part of a public static feed. This keeps the existing Command Center as the operational status surface and avoids treating a static public page as a live control plane.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/export_public_radar.py](tools/export_public_radar.py)
- [shared/action-risk-radar-contract.ts](shared/action-risk-radar-contract.ts)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
