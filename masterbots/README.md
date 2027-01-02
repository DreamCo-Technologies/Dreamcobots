# MasterBot packages

This directory defines the package boundary for the 65 canonical MasterBots.

- Canonical mission and package manifests: `config/masterbot-65-mission-contracts.json`
- Shared schema: `config/schemas/masterbot-65-mission-contracts.schema.json`
- Validator: `tools/validate_masterbot_mission_contracts.py`
- Shared runtime: `buddy/fleet_runtime/`
- Learning stages: `config/buddy-division-masterbot-learning-paths.json`
- Mastery/evidence policy: `config/dreamco-universal-division-mastery-contract.json`

Each contract has a stable `package.path` and `package.entrypoint`. This is a manifest-first package layout: MasterBots share the governed runtime and do not fork 65 separate executors. Package status remains `SPEC_ONLY` until implementation, tests, integrations, and evidence are independently verified. The first 15 priority contracts are ordered in the manifest; the other 50 remain in the canonical registry and must not be treated as completed packages.

Run validation with:

```bash
python tools/validate_masterbot_mission_contracts.py
python -m unittest tests.test_masterbot_mission_contracts
```

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
