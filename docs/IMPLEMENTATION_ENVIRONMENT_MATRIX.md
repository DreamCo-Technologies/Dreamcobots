# DreamCo implementation environment matrix

**Inventory checked:** 2026-12-15  
**Source:** authenticated GitHub organization repository listing for `DreamCo-Technologies`  
**Result:** 19 repositories returned. This is a discovery snapshot, not a claim that every repository has been audited or is production-ready.

## Operating rule

Treat every repository as an independent implementation environment in the DreamCo ecosystem. Python is the central reference/orchestration implementation where appropriate, not the only implementation language or the only place where features may be implemented.

A feature is implemented in a runtime only when native source, tests, exact-commit CI, integration contracts, and sandbox evidence exist in that runtime. A wrapper that shells out to another language does not count as a native implementation. Cross-repository reuse must preserve artifact lineage, dataset identity, licenses, and private-holdout isolation.

## Repositories returned by the current organization inventory

| Repository | Environment indicated by repository identity | Current audit status |
|---|---|---|
| `Dreamcobots` | Central orchestration, Python reference, training and Command Center integration | Discovered; central audit in progress |
| `Ai-bots` | AI/bot implementation environment | Discovered; audit pending |
| `Dreamco` | General DreamCo application/platform environment | Discovered; audit pending |
| `demo-repository` | Demonstration/reference environment | Discovered; audit pending |
| `DreamCo-Command-Center` | Operational dashboard and command-center environment | Discovered; audit pending |
| `dreamco-game-simulation` | Simulation and agent-environment testing | Discovered; audit pending |
| `dreamco-rust-runtime` | Native Rust runtime | Native n-gram baseline PR #16 open; exact-head CI pending |
| `dreamco-cpp-inference` | Native C++ inference environment | Discovered; audit pending |
| `dreamco-c-embedded` | Native C / embedded environment | Native n-gram baseline PR #15 open; exact-head CI pending |
| `dreamco-swift-platform` | Native Swift / Apple-platform environment | Discovered; Swift training-strategy PR CI passed; PR not merged |
| `dreamco-kotlin-android` | Native Kotlin / Android environment | Discovered; audit pending |
| `dreamco-go-cloud` | Native Go / cloud-service environment | Discovered; audit pending |
| `dreamco-data-science` | Data engineering and scientific-computing environment | Profiling/statistics and split-integrity core on main; signed bounded Buddy adapter PR #9 exact-head CI passed; runtime/sandbox integration pending |
| `dreamco-robotics` | Robotics and hardware integration environment | Discovered; audit pending |
| `dreamco-gpu-compute` | GPU / accelerator-compute environment | Discovered; audit pending |
| `dreamco-devops-infrastructure` | CI/CD and infrastructure automation environment | Discovered; audit pending |
| `dreamco-security-engineering` | Security engineering and verification environment | Discovered; audit pending |
| `dreamco-industrial-automation` | Industrial-control and automation environment | Discovered; audit pending |
| `dreamco-language-labs` | Cross-language benchmark and conformance environment | Discovered; CI observed; audit in progress |

Repository identity provides an initial environment classification only. It does not establish the actual contents, capability, health, or production readiness of a repository.

## Requested specialist repositories not returned by this listing

The following names were included in the requested specialist fleet, but were not returned by the current `DreamCo-Technologies` organization listing:

- `buddy-core`
- `onet-classifier`
- `curriculum-forge`
- `fcc-delta-sync`
- `reverse-architect`
- `data-foundry`
- `model-foundry`
- `division-evaluator`
- `edge-runner`
- `repo-sentinel`
- `ci-autofixer`
- `pr-auditor`
- `sandbox-executor`
- `portal-gateway`

This is an access/inventory discrepancy, not proof that the repositories were deleted. Resolve owner, visibility, installation, and permissions before treating these repositories as absent or claiming their lifecycle state.

## Native training-strategy status

| Runtime | Current evidence | Status |
|---|---|---|
| Python | Central higher-order n-gram Markov reference exists; certification hardening is in central PR review | Implemented, exact-head verification pending |
| Swift | Native `TrainingStrategy` contract and n-gram Markov baseline; Swift Platform CI passed on exact PR commit `9e24be960b315eaa865511ff52e42231f87c41e3` | Verified on unmerged PR |
| C | Native function-table training strategy and n-gram baseline in PR #15; CMake/CTest passed on exact head `e010c5aba8d4375f47c29bc45f4c57518e638060` | Verified on unmerged PR |
| Rust | Native trait-based training strategy and n-gram baseline in PR #16; formatting and cargo tests passed on exact head `d0398082c0b77ad038e888b189132709c10da4fb` | Verified on unmerged PR |
| C++ | Separate inference repository exists; no Training Strategy College adapter verified yet | Planned |
| Kotlin | Android repository exists; no Training Strategy College adapter verified yet | Planned |
| Go | Cloud repository exists; no Training Strategy College adapter verified yet | Planned |
| GPU / robotics / industrial runtimes | Supporting environments discovered; strategy-specific hardware adapters and measurements not yet verified | Planned |

## VC-LOG-001 cross-language Arena implementation

The four native submissions now use the same equal-timestamp rule: select the lexicographically greatest canonical JSON record, independent of input order. Their PR commits are pinned in the central sandbox workflow branch, not merged to main.

| Runtime | VC-LOG PR | Exact-head repository CI | Central sandbox |
|---|---|---|---|
| Python | [dreamco-language-labs #12](https://github.com/DreamCo-Technologies/dreamco-language-labs/pull/12) | Passed, run [49490756123](https://github.com/DreamCo-Technologies/dreamco-language-labs/actions/runs/49490756123) | Pending |
| C | [dreamco-c-embedded #16](https://github.com/DreamCo-Technologies/dreamco-c-embedded/pull/16) | Passed, run [49490761077](https://github.com/DreamCo-Technologies/dreamco-c-embedded/actions/runs/49490761077) | Pending |
| Rust | [dreamco-rust-runtime #17](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/pull/17) | Passed, run [49490766728](https://github.com/DreamCo-Technologies/dreamco-rust-runtime/actions/runs/49490766728) | Pending |
| Swift | [dreamco-swift-platform #19](https://github.com/DreamCo-Technologies/dreamco-swift-platform/pull/19) | Passed, run [49490775249](https://github.com/DreamCo-Technologies/dreamco-swift-platform/actions/runs/49490775249) | Pending |

Central runner: [Dreamcobots PR #19499](https://github.com/DreamCo-Technologies/Dreamcobots/pull/19499). It runs the full VC-LOG fixture plus forward and reversed duplicate-tie probes inside the network-disabled Docker sandbox. VC-LOG-001 remains catalogued as spec-only until that exact-head sandbox workflow passes.

## Required per-repository lifecycle

Every repository must independently progress through:

`DISCOVERED → CONFIGURED → CONNECTED → AUTHORIZED → HEALTHY → REPOSITORY-TESTED → SANDBOX-VERIFIED → INTEGRATION-TESTED → PRODUCTION-VERIFIED`

Keep separate evidence for code correctness, benchmark performance, training readiness, and production deployment. Production deployment remains subject to explicit human authorization.

## Four-language competition contract

Python, C, Rust, and Swift must use identical versioned datasets, tokenizer or text-normalization rules, train/holdout manifests, challenge definitions, hardware disclosure, warm-up policy, repetition count, and metric definitions. Report at least:

- correctness and contract compliance;
- training and evaluation wall-clock time;
- throughput and latency distributions (not only a single best run);
- peak resident memory with an explicit unavailable state;
- checkpoint bytes and reproducibility hash;
- CPU architecture, compiler/runtime versions, optimization flags, and thread count;
- hardware acceleration used, including GPU/ANE/Metal/CUDA paths where applicable;
- energy only when measured with a declared device and method.

Do not convert missing RSS or energy into zero. Do not compare a CPU-only run against an accelerated run without labeling the execution path. Do not rank a language using one successful run or different data splits. A winner is a measured result for a specific workload and hardware profile, not a permanent claim that one language is universally fastest.
