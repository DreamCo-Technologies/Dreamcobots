# Specialist repository federation

## Source of truth

`config/specialist-repository-registry.json` is the central catalog for the 15 specialist repositories. It maps each repository to a stable `repo_*` asset ID, one unique capability ID, a domain, a manifest path, owner divisions from the canonical 47-division roster, and per-repository promotion gates. Evidence state is keyed by the stable asset ID; GitHub verification callbacks receive the repository slug.

Thirteen standalone specialist repositories have refreshed current-main review branches; Data Science's manifest is already merged on main and its bounded signed Buddy adapter is PR #9. Data Science PR #9's Data Science CI passed on current head `25127b14444ac76fb54c832ee7011d7e8f87428b`, including contract-consistency tests. Buddy intake passed on this head through the pull-request path only; it did not execute a dispatched task. The adapter still requires a real authenticated host, persistent replay store, managed HMAC key and sandbox receipt. Industrial Automation's capability manifest is also on main; its bounded interlock-simulator refresh is PR #5. The stale foundation PR #1 branches have been closed with links to their replacements, as have Industrial Automation PRs #2 and #4. All 14 standalone repositories remain at lifecycle state `discovered` with `runtime_verified: false`; passing repository CI is not proof of dispatch, sandbox, integration, live-service, hardware, or production readiness.

| Specialist repository | Current PR |
|---|---|
| dreamco-game-simulation | [#5](https://github.com/DreamCo-Technologies/dreamco-game-simulation/pull/5) |
| dreamco-rust-runtime | [#11](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/pull/11) |
| dreamco-cpp-inference | [#6](https://github.com/DreamCo-Technologies/dreamco-cpp-inference/pull/6) |
| dreamco-c-embedded | [#10](https://github.com/DreamCo-Technologies/dreamco-c-embedded/pull/10) |
| dreamco-swift-platform | [#11](https://github.com/DreamCo-Technologies/dreamco-swift-platform/pull/11) |
| dreamco-kotlin-android | [#6](https://github.com/DreamCo-Technologies/dreamco-kotlin-android/pull/6) |
| dreamco-go-cloud | [#6](https://github.com/DreamCo-Technologies/dreamco-go-cloud/pull/6) |
| dreamco-data-science | [#9](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/9) — adapter review; manifest PR [#8](https://github.com/DreamCo-Technologies/dreamco-data-science/pull/8) merged |
| dreamco-robotics | [#6](https://github.com/DreamCo-Technologies/dreamco-robotics/pull/6) |
| dreamco-gpu-compute | [#6](https://github.com/DreamCo-Technologies/dreamco-gpu-compute/pull/6) |
| dreamco-devops-infrastructure | [#5](https://github.com/DreamCo-Technologies/dreamco-devops-infrastructure/pull/5) |
| dreamco-security-engineering | [#6](https://github.com/DreamCo-Technologies/dreamco-security-engineering/pull/6) |
| dreamco-industrial-automation | [#5](https://github.com/DreamCo-Technologies/dreamco-industrial-automation/pull/5) |
| dreamco-language-labs | [#8](https://github.com/DreamCo-Technologies/dreamco-language-labs/pull/8) |

Media Studio remains `catalogued` and `discovered`; its standalone GitHub repository has not yet been created and it is not dispatchable.

## Lifecycle

Buddy remains the only orchestrator. Specialist repositories are registered as ordinary `DigitalAsset` entries for discovery, but their lifecycle is advanced through the specialist registry in `buddy_os/assets/digital_asset_registry.py`.

Allowed transitions are sequential:

1. `discovered`
2. `configured` — manifest schema evidence
3. `connected` — repository access evidence (or standalone-repository existence for Media Studio)
4. `authorized` — explicit human approval evidence
5. `healthy` — repository CI evidence
6. `sandbox-verified` — every repository-specific sandbox gate
7. `production-verified` — every repository-specific production gate, on the same immutable commit

A caller cannot skip states, change the pinned commit mid-promotion, or promote without all gates. Evidence records require an HTTPS source, full 40-character commit SHA, SHA-256 artifact digest, verifier identity, ISO-8601 verification time, and a passing result. Human approval evidence must explicitly include `approved: true`.

## External evidence verification

The registry intentionally has no permissive default verifier. A production caller must inject a trusted verifier that retrieves and verifies the referenced GitHub Actions artifacts/attestations and human approval record. Without that verifier, `record_evidence` fails closed. Unit tests use a test-only verifier to exercise lifecycle logic; that is not production evidence.

The registry validates evidence again when loading persisted state and at each lifecycle transition. Persisted JSON alone cannot promote a repository.

## Generate review templates for the 14 specialist repositories

From the Dreamcobots root:

```bash
python tools/generate_specialist_manifests.py --output-dir build/specialist-manifests
```

This writes reviewable `.dreamco/capability.json` templates for the 14 non-media repositories. Templates remain `catalogued`, `not_verified`, and contain no guessed entrypoints or supported operations. Existing owner-edited files are never overwritten.

Validate without writing:

```bash
python tools/generate_specialist_manifests.py --check
```

The generator validates every output against `schemas/specialist-capability-manifest.schema.json` and checks each repository's division owners against the canonical roster. It does not create repositories, push branches, or open pull requests.

## Media Studio dispatch status

The Media Studio manifest is catalogued only. No cross-repository receiver or dispatch secret is active. The receiver is intentionally withheld until the standalone repository exists and concrete, trained render adapters, consent/rights validation, and end-to-end artifact verification are implemented. See `media_studio/docs/CROSS_REPO_DISPATCH_READINESS.md`.

## Task-specific repository recommendation

`CrossRepoMCPDispatcher.recommend_repository` evaluates structured
`TaskRequirements` against an authenticated caller's authorized repository set
and trusted current revision inventory. It considers Python Dreamcobots and the
native C, C++, Rust and Swift repositories when their language is permitted,
and the canonical specialist for an exact registered capability. Candidate
status does not establish implementation or build success.

An independent host evidence verifier must attest exact repository/revision,
task capability, required retained native features, platform and toolchain,
hardware cohort, workload and protocol digests, build/runtime/correctness/security,
independent holdout and measured p95 latency (at least five repetitions).
No verifier or mismatched evidence means abstention, not a guessed winner.
Incomplete comparable evidence may identify a verified candidate, but cannot
label it the best. Ties are explicit. This is a read-only recommendation:
existing registry promotion, user authorization and dispatch controls remain
separate, and the selector never sends a mission. Unit test receipts are
synthetic fixtures; actual native benchmark results must come from the
independently verified host.

When measurements are missing, the ownership hint remains useful but is not a
verified selection: embedded control (C), inference (C++), memory-safe systems
(Rust), Apple UI (Swift), and orchestration (Python Dreamcobots). The aliases
are explicit `dreamco.embedded_control`, `dreamco.inference`,
`dreamco.memory_safe_systems`, `dreamco.apple_ui`, and
`dreamco.orchestration`. The hint is omitted if the repository is unauthorized
or its native language is outside the requested language set.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy_os/assets/digital_asset_registry.py](../buddy_os/assets/digital_asset_registry.py); focused test: [tests/test_digital_asset_registry.py](../tests/test_digital_asset_registry.py).
