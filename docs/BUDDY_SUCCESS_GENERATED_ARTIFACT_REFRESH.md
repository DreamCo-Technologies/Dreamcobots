# Buddy Success generated-artifact refresh

The Buddy Success program is generated from the current bot fleet, connector catalog, organization intelligence, shared contracts, and repository source inventory.

## Canonical generation

```bash
npx tsx tools/generate_buddy_success_program.ts
npm run buddy:success
```

The first command writes the three generated outputs. The package script is the read-only `--check` gate.

Generated outputs:
- `config/generated/buddy_success_program.json`
- `website/data/buddy-success-program.js`
- `reports/BUDDY_SUCCESS_PROGRAM.md`

The refresh workflow can commit these files only to the same-repository pull-request branch. It does not write to `main`, merge a PR, deploy the website, or start training.

## Current generated summary

- 1,051 routed bot profiles across 45 divisions
- 4,500 must-have records, 4,500 upgrade records, and 4,500 capability records
- 360 logical daily benchmark worker slots
- 500 model benchmark targets
- 1,147 referenced resource hosts cataloged
- 0 resource hosts verified live
- 0 divisions with complete production evidence
- 5,387 source files scanned for resource references

A referenced URL is not an authenticated integration. Logical worker slots are not running background workers. No production readiness, revenue result, model checkpoint, or benchmark mastery is implied by this generated summary.
