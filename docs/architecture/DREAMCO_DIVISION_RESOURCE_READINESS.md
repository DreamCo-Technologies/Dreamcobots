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

Every division must have its own immutable model identity, version, lineage, logical endpoint/auth scope, benchmark suite and release record. The required target is 120 independently trained 45,038,208-parameter full-weight models: one per each of 65 MasterBots and 55 domain profiles. Each model has its own complete trainable parameter set, run, checkpoint lineage, benchmark suite, endpoint identity and release record. Shared infrastructure, data tooling and approved teacher models may be reused; shared trainable weights or adapter-only substitutes do not count toward the 65. Training remains blocked until lane-specific rights, compute approval, isolated execution and independent evaluation evidence exist.

## Resource routing

`buddy/resources/division_resource_router.py` produces a policy-only route plan. It refuses external provider routing for sensitive data, requires explicit consent and paid-use approval for premium routes, and excludes providers that are not configured and implemented. It never makes provider calls itself. Actual dispatch requires a separately tested adapter and runtime evidence.

## Reverse engineering and distillation

Reverse engineering is limited to authorized inputs. It may map observable interfaces, workflows, APIs and data models, then create an independently authored implementation. It must not bypass access controls, extract credentials, circumvent DRM or copy protected code or weights without permission.

Distillation is only allowed when the exact teacher/provider terms permit use of the outputs. The pipeline pins teacher/student revisions, records provenance, separates private holdouts, evaluates student and teacher on identical tasks, and rejects regressions. Some providers explicitly restrict training/distillation; their outputs must not be used for this purpose unless terms expressly authorize it.

## Crosswalk owner review

The crosswalk contains **45 exact-name proposals awaiting GitHub identity attestation**, **20 shared-platform MasterBots (IDs 46–65)**, and **10 unassigned domain profiles**. The 20 shared-platform MasterBots are cross-domain services, not unresolved primary domain owners. All 55 domain profiles have resource routes: 45 reuse an explicitly proposed MasterBot bundle, while the 10 unassigned profiles receive separate domain-scoped bundles pending owner review. Similar names are not treated as evidence. An authorized owner must provide the mapping and supporting evidence before the canonical crosswalk changes.

## Truth and rollout

All 65 bundles currently say `requirements_defined_not_provisioned`. This means the required resources and evidence are defined, not that databases, GPUs, models, providers or endpoints are already provisioned. Promotion states are requirements-defined, configured, connected, validated and certified; each transition needs real integration evidence.

## Validation

```bash
python tools/build_division_resource_readiness_map.py
python -m unittest tests.test_division_resource_readiness
python tools/build_division_resource_readiness_map.py --check
```
