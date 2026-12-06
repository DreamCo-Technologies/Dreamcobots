# MasterBot packages

This directory defines the package boundary for the 65 canonical MasterBots.

- Canonical mission and package manifests: `config/masterbot-65-mission-contracts.json`
- Shared schema: `config/schemas/masterbot-65-mission-contracts.schema.json`
- Validator: `tools/validate_masterbot_mission_contracts.py`
- Shared runtime: `buddy/fleet_runtime/`
- Learning stages: `config/buddy-division-masterbot-learning-paths.json`
- Mastery/evidence policy: `config/dreamco-universal-division-mastery-contract.json`

Each contract has a stable `package.path` and `package.entrypoint`. This is a manifest-first package layout: MasterBots share the governed runtime and do not fork 65 separate executors. The mission contract remains a specification; implementation evidence is recorded separately in `masterbots/<slug>/manifest.json`, validated by `config/schemas/masterbot-package-manifest.schema.json` and HMAC-signed with `DREAMCO_PACKAGE_ATTESTATION_KEY`. The package manifest binds the exact mission-contract digest, generated fleet-manifest digest, runtime slug, and test/attestation evidence. Without a valid signature and a `SANDBOX_VERIFIED` package status, the runtime bridge refuses dispatch. The first 15 priority contracts are ordered in the manifest; the other 50 remain in the canonical registry and must not be treated as completed packages. No verified package manifests are present yet, so all 65 remain non-dispatchable.

Run validation with:

```bash
python tools/validate_masterbot_mission_contracts.py
python -m unittest tests.test_masterbot_mission_contracts
```
