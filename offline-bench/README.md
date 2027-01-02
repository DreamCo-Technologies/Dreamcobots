# Local offline repository benchmark harness

This is an additive trusted-local repository readiness/performance tool. It does **not** replace the existing DreamCo Four-Language Arena (shared challenge correctness, sandbox evidence and Elo), system speed/accuracy release gates, or production certification. It neither installs dependencies nor clones repositories nor publishes/merges/deploys anything.

## Setup and commands

Install the required toolchains and dependencies once through the existing approved workflow. Place the five DreamCo checkouts next to each other, or edit the reviewed `targets.json` paths and argv arrays. Existing target commands are drawn from the repository's current Makefiles and native project manifests. The Python target uses its native Makefile; C/C++ use Release CMake and CTest; Rust uses locked offline Cargo and its native healthcheck; Swift runs its package tests. The focused workloads are contract/test measurements, not comprehensive microbenchmarks or directly comparable tasks across languages. Add your own local trusted test/tool commands and synthetic fixture inputs to the config.

From `offline-bench/`:

```bash
python3 -m unittest discover -p 'test_harness.py' -v
python3 harness.py --trusted-local --environment-id my-host-profile --save-baseline
python3 harness.py --trusted-local --environment-id my-host-profile
python3 harness.py --trusted-local --environment-id my-host-profile --repo dreamco-rust-runtime
python3 dashboard.py
```

Open `reports/dashboard.html` in a browser, without a server or external resources. All reports and baseline are local and ignored by Git. Do not auto-publish raw local test evidence; a future Command Center integration should consume an owner-approved sanitized report with explicit scope and freshness, not equate it to Arena challenge wins.

**Security and evidence:** only run reviewed, trusted local checkout commands. The harness defaults to an OS network-denial guard (Linux rootless network namespace verified against the parent; macOS sandbox-exec deny-network profile when supported). If the guard is unavailable, it refuses to run repository commands. `--allow-unisolated` is a diagnostic-only explicit opt-in and never creates an offline-pass or baseline; it does not guarantee external side effects are absent. OS network denial is not a filesystem sandbox or safe execution of untrusted model/PR code. Use the existing hardened Arena sandbox for those cases. The runner passes a minimal env and offline flags; it does not capture or publish raw command output. Build/test commands may write within trusted checkouts. Workload tests assert expected exit status, and their corresponding native correctness tests must also pass; benchmark timings alone do not prove correctness.

The baseline binds the environment ID and runtime profile, workload argv and input digest, readiness output digests, and sample/warmup counts. Source revisions and clean/dirty states are recorded; only a complete, clean, full-target, network-guarded passing run can save a baseline. Comparing intentionally changed inputs/toolchain/environment is marked INCOMPARABLE; archive the old baseline and explicitly create another rather than suppressing a regression. Skipped checks, missing paths/tools, failed/timeout workloads and incompatible baselines are non-success exit states. CPU and RSS use per-command wait4 accounting on POSIX where available; RSS is an OS-reported peak for the launched command, not aggregate concurrent process-tree memory, and unsupported measurements remain null. Wall time includes guard/launch overhead and is not service-only latency. P95 uses nearest rank. Five samples are an initial diagnostic, not a statistical confidence claim.

## Continuous incoming test evidence

The existing Repository Test Matrix captures an exact incoming Git file inventory (PR head/base/merge-base; main push predecessor; full tracked snapshot on schedule/manual invocation), including dependency manifests, tools, workflows, tests, and other paths requiring review. It records real named step outcomes for the offline harness contract, locked dependency installation, Actions health and Universal Verification. Every PR/main push receives a lightweight exact-source admission receipt inside the existing detection job. Docs-only or empty diffs run the local contract tests and mark expensive governed/DB/training lanes not applicable; non-doc changes enter the existing governed matrix. The governed job rebinds source coverage to the admission digest, not a second independent inventory claim. Scheduled or explicitly dispatched matrix runs request the existing full verification mode; applicable PR/main push use its governed default. The machine-readable artifact is `tmp/dreamco-verification/incoming-test-coverage.json`. Missing, skipped, cancelled, failed, or unavailable checks remain non-passes and do not imply execution of each changed path or native parity. The native tool availability fields are observations, not test results. No new workflow or automatic release/deployment is introduced.


### Static component lab

For an exact, clean, reviewed checkout, run from the repository root:

```bash
python3 tools/incoming_test_coverage_receipt.py capture --expected-head "$(git rev-parse HEAD)" --event local
python3 -m unittest tests.test_incoming_test_coverage_receipt tests.test_offline_bench_contract -v
```

The existing receipt's `component_lab` section classifies tracked tools, workflows, skills,
bot artifacts, source, tests, native source and dependencies. Each row reports only its
observed static check and result. Python AST, JSON, TOML and UTF-8 checks never run
discovered code. YAML event syntax checking uses an already-installed PyYAML parser;
without it the row is UNAVAILABLE and the existing matrix remains the authoritative
workflow lane. Withheld paths, non-regular files and budget limits are BLOCKED; removed
or unsupported files are UNTESTED. Static PASS is not functional success. All per-row
execution states remain UNTESTED until an exact test-to-component result is independently
established. The existing trusted-local harness above executes only reviewed commands,
under a verified network-denial guard by default. Do not use this trusted harness to run
unknown cloned projects, workflow commands or skill instructions. No network fetch,
installation, publication or training is performed by the static component lab.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/scan_repository_benchmark_artifacts.py](tools/scan_repository_benchmark_artifacts.py)
- [tools/buddy_local_repository.py](tools/buddy_local_repository.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
