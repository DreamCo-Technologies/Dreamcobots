# DreamCo Division Resource Readiness

## Objective

Give every canonical MasterBot a complete, auditable resource blueprint so a division can progress from discovery to a tested specialist model without inventing resources or claiming unbuilt infrastructure.

## Scope

The generated map contains 65 MasterBot resource bundles and 55 domain-profile routes. Forty-five domain profiles reuse their explicitly proposed MasterBot resource bundle; the ten unassigned domain profiles receive their own standalone discovery/resource bundle without inventing an owner mapping. Each bundle defines:

- **Databases:** an isolated logical namespace, shared PostgreSQL/pgvector/full-text platform options, SQLite sandbox, object storage, migrations, tenant controls and lineage tables.
- **Datasets:** one taxonomy-driven discovery lane, subject queries, permitted source classes, provenance, rights, privacy, quality, split-hash and holdout requirements.
- **Teacher models:** Buddy's teacher-coordinator role plus capability-matched Hugging Face seed-model candidates. Candidates are not connected, licensed, benchmarked or approved merely by being listed.
- **Machine learning practice:** 30 practice areas from data design and classical ML through transformers, multimodal learning, distillation, evaluation, MLOps, privacy and serving.
- **Reverse engineering:** an authorization-first workflow for user-owned or explicitly authorized systems, followed by clean-room specifications and independent compatibility tests.
- **Distillation:** pinned teacher/student lineage, output-use rights, filtered examples, protected holdouts, reproducible training and independent evaluation.
- **Model routing:** division/task fit, certified DreamCo-first preference, privacy and consent gates, quality, latency, reliability, availability and cost.
- **Compute and operations:** free-first capacity planning, explicit paid-compute approval, run metering, observability, checkpointing, rollback and per-division dashboards.
- **Benchmarks:** domain, general capability, retrieval, tool-use, safety, privacy, robustness, regression and cost/latency suites.

## Per-division model strategy

The canonical fleet is **120 independent full-weight models**: 65 stable MasterBot identities plus 55 separate domain-specialist models. Every model targets exactly **54,342,144 measured trainable parameters** using the approved 384-hidden / 19-layer / 8-head / 1,536-intermediate / 512-vocabulary architecture. Each model requires its own immutable identity, version, tokenizer, rights-cleared dataset lineage, train/validation/private-holdout split, training run, optimizer/checkpoint lineage, independent benchmark suite, endpoint identity and release record. Shared infrastructure, data tooling and approved teacher models may be reused; shared trainable weights or adapter-only substitutes do not count as independent models. Training remains blocked until lane-specific rights, compute approval, isolated execution, owner authorization and independent evaluation evidence exist.

## Resource routing

`buddy/resources/division_resource_router.py` produces a policy-only route plan. It refuses external provider routing for sensitive data, requires explicit consent and paid-use approval for premium routes, and excludes providers that are not configured and implemented. It never makes provider calls itself. Actual dispatch requires a separately tested adapter and runtime evidence.

## Reverse engineering and distillation

Reverse engineering is limited to authorized inputs. It may map observable interfaces, workflows, APIs and data models, then create an independently authored implementation. It must not bypass access controls, extract credentials, circumvent DRM or copy protected code or weights without permission.

Distillation is only allowed when the exact teacher/provider terms permit use of the outputs. The pipeline pins teacher/student revisions, records provenance, separates private holdouts, evaluates student and teacher on identical tasks, and rejects regressions. Some providers explicitly restrict training/distillation; their outputs must not be used for this purpose unless terms expressly authorize it.

## Crosswalk owner review

As of 2026-12-11, the owner-approved 55-domain crosswalk preserves **45 exact-name primary mappings and 10 explicit collaborator mappings**. Collaborator mappings do not replace primary ownership or merge model identities. MasterBot IDs 46–65 remain 20 shared-platform identities, separate from the 55 domain-specialist models. This mapping approval establishes identity and routing relationships only; it does not prove runtime implementation, health checks, benchmark passes, training, or production readiness. The 65-division readiness audit still reports the 20 shared-platform profiles without independently certified runtime/health/benchmark mappings.

## Truth and rollout

All 65 bundles currently say `requirements_defined_not_provisioned`. This means the required resources and evidence are defined, not that databases, GPUs, models, providers or endpoints are already provisioned. Promotion states are requirements-defined, configured, connected, validated and certified; each transition needs real integration evidence.

## Validation

```bash
python tools/build_division_resource_readiness_map.py
python -m unittest tests.test_division_resource_readiness
python tools/build_division_resource_readiness_map.py --check
```

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/resources/division_resource_router.py](../../buddy/resources/division_resource_router.py); focused test: [tests/test_division_resource_router.py](../../tests/test_division_resource_router.py).
