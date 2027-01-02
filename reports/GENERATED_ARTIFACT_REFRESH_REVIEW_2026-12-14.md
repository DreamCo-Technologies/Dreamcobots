# Generated Buddy Artifact Refresh — 2026-12-14

## Purpose

This review branch exists to run the repository's guarded generated-artifact refresh job against its current source contracts. The job is intentionally restricted to an authorized pull-request branch and does not write to `main`.

## Required generated outputs

- Canonical Buddy fleet registry and catalog
- Browser routing index and per-division fleet shards
- Fleet prospectus
- Buddy calculator JSON, website projection, and report
- Buddy fleet-quality index, division shards, website projection, and report

## Verification requirements

The refresh job must run the canonical generators and then pass:

- `npm run buddy:fleet`
- `npm run buddy:calculators`
- `npm run buddy:fleet-quality`
- `python3 -m unittest tests.test_buddy_bot_calculators`
- `node --import tsx --test tests/bot-fleet-catalog.test.ts tests/fleet-quality-program.test.ts`

A generated commit is review material, not certification. The resulting PR must still pass the required exact-head repository, security, Code Trust, Fleet Runtime Truth, and Full System Certification gates.

## Safety boundary

No generator or gate is weakened. No stale workflow artifact is copied into the branch. Missing runtime evidence remains missing, and no model is represented as trained by generated catalog output. No production deployment or public Pages publication is authorized by this refresh.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/refresh_buddy_technology_radar.py](tools/refresh_buddy_technology_radar.py)
- [tools/validate_generated_artifact_pr.py](tools/validate_generated_artifact_pr.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
