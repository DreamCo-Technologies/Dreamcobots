# Generated Artifact Refresh Evidence — 2026-12-14

## Scope

- Repository: `DreamCo-Technologies/Dreamcobots`
- Source base: `344fdf110a5af0a9bb39ea3b66559f91f0b7535d`
- Review branch: `automation/refresh-generated-data-49363165572`
- Review PR: [#19443](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19443)

This is a generated-artifact proposal. It is not a training receipt, production certification, merge, or deployment.

## Root causes addressed

1. The Buddy fleet quality root index and nine division-group shards were stale relative to the canonical fleet catalog.
2. The Buddy Success resource inventory counted generated Command Center data as source material. The inventory now excludes the generated `command-center` tree so its own generated outputs cannot change the next source-file count.
3. The safe generated-data workflow previously attempted to stage ignored local/private Actions health artifacts. Those ignored files are no longer staged; only the tracked public Actions prospectus and website data are included.

## Source and generated changes

- Updated `tools/generate_buddy_success_program.ts` to exclude `command-center` from the resource source scan.
- Updated `tests/generate_buddy_success_program.test.ts` to lock that exclusion.
- Refreshed `config/master_bot_registry.json`.
- Refreshed `config/generated/buddy_fleet_quality_program.json` and `config/generated/buddy_fleet_quality_program/division-group-01.json` through `division-group-09.json`.
- Refreshed Buddy Success JSON, website projection, and report.
- Refreshed the tracked Actions prospectus and Command Center data projections.

## Executed verification

Workflow run [49364895535](https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/49364895535) completed successfully. Its job executed and passed:

- `npx tsx tools/generate_bot_fleet_catalog.ts`
- `python3 tools/generate_buddy_bot_calculators.py`
- `node --import tsx tools/generate_buddy_fleet_quality_program.ts`
- `npx tsx tools/generate_buddy_success_program.ts`
- `python3 tools/generate_buddy_bot_calculators.py --check`
- `node --import tsx tools/generate_buddy_fleet_quality_program.ts --check`
- `npx tsx tools/generate_buddy_success_program.ts --check`
- `npm run buddy:fleet`
- `git diff --cached --check`

The workflow updated this existing review branch and did not merge or deploy.

## Remaining review gates

- PR checks must pass on the latest PR head; earlier failures on older heads are not evidence for the updated head.
- The prior link-check finding reported that `.github/workflows/full-system-certification.yml` is classified as `read_only` while its workflow token grants write capability. This PR does not alter permissions. Least-privilege review and any permission change remain an owner-controlled decision.
- No claim is made that the 120 model targets have trained, that model weights improved, or that all production runtime and live-service evidence exists.
