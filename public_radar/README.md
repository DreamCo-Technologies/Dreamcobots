# DreamCo Public Radar

Public Radar is a deliberately small, fail-closed projection of DreamCo's public-safe system metadata. `index.html` is a dependency-free local viewer for the four generated feeds.

## Generated feeds

- `fleet_health.json`: current commit, latest public workflow status per workflow, rolling success/failure counts, aggregate open-issue counts, bot production-ready counts, runtime-connection verified/declared counts and catalog counts.
- `model_leaderboard.json`: the 120-model catalog with explicit lifecycle state. Score, pass rate, latency percentiles, memory and holdout fields remain null until a commit-pinned aggregate benchmark record exists. Measured data is grouped by suite (coding, reasoning, math, tool use, or another explicitly named suite).
- `data_factory_stats.json`: approved aggregate sample, deduplication, overlap and division-coverage counts. Missing input is `NOT_REPORTED`, never zero.
- `capability_catalog.json`: sanitized specialist repository metadata, all 1,051 canonical bot profile IDs/divisions/categories, and all 120 model-target IDs/statuses. Bot lifecycle is limited to `CATALOGUED`; dependencies remain null where no authoritative dependency data exists.

The matching JSON Schemas are in `schema_contracts/`.

## Refresh

Run:

```bash
python3 tools/export_public_radar.py --root . --output public_radar
```

For workflow status, pass a JSON response containing GitHub Actions `workflow_runs`:

```bash
gh api "repos/DreamCo-Technologies/Dreamcobots/actions/runs?branch=main&per_page=100" > /tmp/workflow-runs.json
python3 tools/export_public_radar.py --root . --output public_radar --workflow-runs-json /tmp/workflow-runs.json
```

The `Public Radar Sanitized Telemetry Preview` workflow runs on relevant pull requests, pushes to main, a daily schedule, and manual dispatch. It validates schemas and sensitive-value patterns, then uploads the viewer, schemas, and generated feeds as a 14-day workflow artifact. It does not push generated telemetry directly to `main`, publish a GitHub Pages site, or bypass PR review. The generated JSON can be reviewed and published as a normal PR when the owner chooses. No GitHub Pages deployment or automatic public publication is enabled.

## Supplying aggregate measurements

Only create these files after the source pipeline has performed privacy review:

- `artifacts/telemetry/public-radar/model-aggregates.jsonl`: one JSON object per aggregate benchmark result. Allowed keys are exactly `model_id`, `benchmark_id`, `suite`, `score_percent`, `latency_ms`, `memory_mb`, `evaluated_at`, `commit_sha`, `model_revision`, `holdout_status`, and `evidence_sha256`. Each record pins a full commit SHA and has no raw prompt, answer, response, dataset row, or user information.
- `artifacts/telemetry/public-radar/data-factory-aggregates.json`: aggregate counts and reviewed license-class counts only. It may contain `sample_count`, `accepted_count`, `rejected_count`, `max_ngram_overlap_percent`, `deduplication_rejection_rate_percent`, `division_coverage_percent`, and `provenance_counts`. Each provenance item contains only `license`, `count`, and `permission_class`.

The exporter rejects unknown fields and known sensitive field names. This is an additional guardrail, not a replacement for upstream privacy, rights, security, and human review.

## Never publish

- Model weights, checkpoints, tokenizer files, private SFT/DPO JSONL rows, prompts, completions, hidden holdout examples, or raw benchmark logs.
- SQLite databases, raw event streams, user/customer records, account identifiers, secrets, tokens, API keys, webhook URLs, environment dumps, or private source locations.
- Raw exception text, stack traces, runner logs, actor identities, or arbitrary workflow payloads.

Workflow health is derived from public GitHub Actions metadata only; it is not deployment health. Registry presence is not a live integration. A model target is not a trained model. A holdout score is only valid when its aggregate record identifies the model revision, evaluation commit, holdout state and evidence hash. No feed value can promote a model or mark a division production-ready.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/export_public_radar.py](tools/export_public_radar.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
