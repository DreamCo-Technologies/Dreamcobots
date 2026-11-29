# Buddy Success generated-artifact refresh

The Buddy Success program is regenerated from the current bot fleet, connector catalog, organization intelligence, shared contracts, and repository source inventory.

Run locally:

```bash
npx tsx tools/generate_buddy_success_program.ts
npm run buddy:success
```

The first command writes the generated outputs; the package script is the read-only `--check` gate.

Generated files:
- `config/generated/buddy_success_program.json`
- `website/data/buddy-success-program.js`
- `reports/BUDDY_SUCCESS_PROGRAM.md`

The Foundry pull-request refresh workflow commits generated outputs only to its own PR branch. It does not write to `main`, merge a PR, deploy the website, or start model training.

Generated metrics are repository-snapshot-specific. Resource references are not authenticated connections; logical worker slots are not running background workers; and generated readiness counts are not production certification.
