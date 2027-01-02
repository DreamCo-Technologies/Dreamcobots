# Proposed 65-lane curriculum generator

Generates 65 deterministic manifests: 45 proposed domain divisions and 20 shared MasterBots. Every lane receives M1–M6: occupational foundations, engineering/tool workflows, ML specialization/evaluation, authorized clean-room reverse engineering, knowledge/skill distillation, and autonomous vibe coding/release discipline.

## Canonical repository alignment

The supplied names are stored as a proposed taxonomy. The current canonical `config/masterbot-65-registry.json` uses different names and assignments for IDs 1–65. The generator records both labels and marks mismatches `needs_owner_reconciliation`; it does not rename canonical divisions or silently reroute production bots. Use `--strict-canonical-names` to fail until reconciled.

## Run locally

```bash
python tools/build_all_65_courses.py
python -m unittest tests.test_build_all_65_courses -v
```

Output defaults to `stages/02_curriculum/manifests/`. CI generates the 65 manifests and uploads them as an Actions artifact rather than committing generated files.

## Rights and training boundaries

The curriculum structure is DreamCo-authored; this does not make third-party courses, datasets, transcripts, code, or model outputs exclusively owned by DreamCo. Each source needs item-level provenance, license evidence, attribution handling, privacy/safety review, and the existing Stage 01 policy decision before commercial training.

SHA-256 values are integrity digests, not cryptographic signatures. The generator does not contain signing keys. Manifests do not start training, create checkpoints, certify a 54M-parameter model, or mark benchmarks passed. Foundry still requires approved dataset manifests, human run tickets, compute authorization and independent holdout evaluation.

## CI

The workflow uses a GitHub-hosted CPU runner, validates the catalog and all manifests, and uploads a 30-day artifact. It does not provision paid GPU workers or start weight training.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/build_all_65_courses.py](../tools/build_all_65_courses.py); focused test: [tests/test_build_all_65_courses.py](../tests/test_build_all_65_courses.py).
