# Bot production readiness

## What “production ready” means here

DreamCo separates **profile completeness**, **documentation/curriculum readiness**, and **runtime production**. These are different states and must never be presented as interchangeable.

| Layer | Meaning |
|-------|--------|
| **Profile complete** | `App_bots` JSON has required fields; `bots/<slug>.md` exists; tools, learning, tasks, system prompt, sample sandbox test present |
| **Documentation/curriculum ready** | The canonical division and bot goals/course Markdown exists, maps to the shared G0–G6 ladder, and passes the curriculum/HQ CI checks described in `docs/PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md` |
| **Runtime production** | Adapters configured, sandbox checks pass, auth scoped, deployment telemetry verified, and applicable security/operations/recovery gates pass |

The fleet generator historically sets `production_ready: false` until evidence exists. This toolkit does **not** flip that flag without checklist evidence. A documentation/curriculum pass must not flip runtime production status.

## Required `App_bots` fields

From `config/bot-accounting-placement-program.json`:

- `slug`
- `displayName`
- `category`
- `description`
- `capabilities`
- `status`

## Production pack (added when missing)

- `tier`, `revenueModel`, `targetUsers`, `priceRange`
- `toolsNeeded`
- `benchmarks`
- `learningPlan`
- `tasks`
- `systemPrompt`
- `sample_test_prompt`
- `production` object with gate + checklist

## Specialty markdown

Each bot should have `bots/<slug>.md` with mission, capabilities, tools, learning, tasks, and system prompt. The Bootcamp goals/course definition must also identify the canonical bot ID, division mapping, G0–G6 goals, courses, prerequisites, projects, assessments and evidence. Reuse a canonical bot document when multiple divisions legitimately share the same bot; do not create duplicate identities.

## How to run

```bash
# Fill gaps and write markdown
python3 tools/ensure_bots_production_ready.py

# Audit only
python3 tools/ensure_bots_production_ready.py --check
```

Or: **Actions → Bot Production Readiness → Run workflow** (`apply` or `check`).

## Outputs

- `reports/BOT_PRODUCTION_READINESS.md`
- `config/generated/bot-production-readiness.json`

## Evidence boundary

This profile/curriculum toolkit does not prove that a bot is trained, that real datasets or model weights exist, that continuous training has run, or that a runtime is live. Those claims require the separate artifacts, exact-SHA run evidence and independent evaluations in the canonical production-readiness contract.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_production_readiness_evidence_manifest.py](tools/build_production_readiness_evidence_manifest.py)
- [tools/dreamco_production_readiness.py](tools/dreamco_production_readiness.py)
- [tools/production_readiness_gate.py](tools/production_readiness_gate.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_production_readiness.py](tests/test_dreamco_production_readiness.py)
- [tests/test_production_readiness_gate.py](tests/test_production_readiness_gate.py)
